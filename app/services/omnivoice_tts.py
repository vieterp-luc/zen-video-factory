"""OmniVoice (k2-fsa/OmniVoice) TTS service.

OmniVoice runs in a separate Python environment (the one with torch + omnivoice
installed), spawned by us as a subprocess. The interpreter path comes from
`[omnivoice].python_bin` in config.toml (or env `OMNIVOICE_PYTHON_BIN`), and
defaults to `python3.10`.

Two execution modes, selected by `[omnivoice].persistent_worker`:

  * `true` (default) — One long-running subprocess (`_omnivoice_worker.py`)
    loads the model once at first request and then serves subsequent requests
    over newline-delimited JSON on stdin/stdout. Saves ~17s of model load on
    every call after the first.

  * `false` — Each TTS call spawns a fresh `python3.10 -c "..."` subprocess
    that loads the model, generates one clip, and exits. Slower but simpler
    to debug; useful as a fallback if the persistent worker misbehaves.

Two ways to drive a voice (both modes):
  - ref_audio + ref_text  → voice cloning from a short reference recording.
  - instruct              → text description ("male, low pitch, american accent").
"""
import atexit
import json
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from loguru import logger

from app.config import config

_DEFAULT_PYTHON_BIN = "python3.10"
_DEFAULT_MODEL = "k2-fsa/OmniVoice"
_DEFAULT_SAMPLE_RATE = 24000
_DEFAULT_TIMEOUT_SECONDS = 1200
# `mps` runs OmniVoice on Apple Silicon GPU and is ~4x faster than `cpu` per
# the upstream optimization report. Keep `dtype=torch.float32`: float16 on
# ARM/MPS reliably produces gibberish audio. Set device to `cpu` in config if
# MPS still misbehaves on your machine.
_DEFAULT_DEVICE = "mps"
_DEFAULT_PERSISTENT_WORKER = True

# Fallback per-call subprocess script (used when persistent_worker = false).
# Runs in the OmniVoice python env, not ours, so the imports here (torch,
# soundfile, omnivoice) are resolved against TTS_PYTHON_BIN.
_TTS_SCRIPT = """
import sys, json, torch, numpy as np, random
import soundfile as sf

args = json.loads(sys.argv[1])
seed = args.get("seed", 42)
torch.manual_seed(seed)
np.random.seed(seed)
random.seed(seed)

from omnivoice import OmniVoice

model = OmniVoice.from_pretrained(args["model"], device_map=args["device"], dtype=torch.float32)

kwargs = {"text": args["text"]}
if args.get("ref_audio") and args.get("ref_text"):
    kwargs["ref_audio"] = args["ref_audio"]
    kwargs["ref_text"] = args["ref_text"]
elif args.get("instruct"):
    kwargs["instruct"] = args["instruct"]
if args.get("speed") and args["speed"] != 1.0:
    kwargs["speed"] = args["speed"]

audio = model.generate(**kwargs)
wav = audio[0]
if isinstance(wav, torch.Tensor):
    wav = wav.cpu().numpy()
if wav.ndim > 1:
    wav = wav[0]
wav = wav.astype(np.float32)
sf.write(args["output"], wav, args["sample_rate"])
print(json.dumps({"ok": True, "path": args["output"]}))
"""


# ─── Config accessors ────────────────────────────────────────────────────────


def _get_python_bin() -> str:
    return (
        os.environ.get("OMNIVOICE_PYTHON_BIN")
        or config.omnivoice.get("python_bin", "")
        or _DEFAULT_PYTHON_BIN
    )


def _get_model() -> str:
    return config.omnivoice.get("model", "") or _DEFAULT_MODEL


def _get_sample_rate() -> int:
    return int(config.omnivoice.get("sample_rate", 0) or _DEFAULT_SAMPLE_RATE)


def _get_device() -> str:
    """Compute device: `mps` (Apple Silicon GPU), `cuda`, or `cpu`."""
    return (config.omnivoice.get("device", "") or _DEFAULT_DEVICE).strip().lower()


def _use_persistent_worker() -> bool:
    raw = config.omnivoice.get("persistent_worker", _DEFAULT_PERSISTENT_WORKER)
    if isinstance(raw, bool):
        return raw
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


# ─── Templates ───────────────────────────────────────────────────────────────


def get_templates_dir() -> Path:
    """Directory containing OmniVoice ref audio files + templates.json."""
    configured = config.omnivoice.get("templates_dir", "")
    if configured:
        return Path(configured).expanduser().resolve()
    # Default lives under the repo at resource/tts/omnivoice/.
    repo_root = Path(__file__).resolve().parents[2]
    return repo_root / "resource" / "tts" / "omnivoice"


def load_templates() -> dict:
    """Read templates.json from the templates dir; return name → template dict.

    Each template's `audio_path` and `ref_audio` are stored as basenames so the
    file is portable across machines; we resolve them against the templates dir
    on load.
    """
    templates_dir = get_templates_dir()
    meta_file = templates_dir / "templates.json"
    if not meta_file.exists():
        logger.warning(f"omnivoice templates file not found: {meta_file}")
        return {}

    try:
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
    except Exception as e:
        logger.error(f"failed to parse omnivoice templates.json: {e}")
        return {}

    for tmpl in meta.values():
        for field in ("audio_path", "ref_audio"):
            value = tmpl.get(field)
            if value:
                tmpl[field] = str(templates_dir / Path(value).name)
    return meta


# ─── Persistent worker ───────────────────────────────────────────────────────


_WORKER_SCRIPT = Path(__file__).parent / "_omnivoice_worker.py"


class _PersistentWorker:
    """Wraps one long-running subprocess that keeps OmniVoice loaded in memory.

    Thread-safe via a single coarse lock — OmniVoice itself isn't parallelizable
    on a single GPU, so per-request serialization is fine. For real parallelism,
    spawn multiple workers (tier 3 of the optimization plan).
    """

    def __init__(self, python_bin: str, model: str, device: str, sample_rate: int):
        self.python_bin = python_bin
        self.model = model
        self.device = device
        self.sample_rate = sample_rate
        self._proc: Optional[subprocess.Popen] = None
        self._stderr_file = None  # captured for debugging when the worker dies
        self._lock = threading.Lock()

    @property
    def signature(self) -> tuple:
        """Identity tuple — when config changes we rebuild the worker."""
        return (self.python_bin, self.model, self.device, self.sample_rate)

    def _is_alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _drain_stderr_tail(self, max_chars: int = 800) -> str:
        if not self._stderr_file:
            return ""
        try:
            self._stderr_file.flush()
            self._stderr_file.seek(0)
            data = self._stderr_file.read()
            return data[-max_chars:] if data else ""
        except Exception:
            return ""

    def start(self) -> None:
        """Spawn the subprocess and wait for its `ready` line."""
        # stderr → temp file so torch warnings don't deadlock the pipe buffer
        # and we can still surface them when the worker dies.
        self._stderr_file = tempfile.NamedTemporaryFile(
            prefix="omnivoice-worker-", suffix=".stderr.log",
            mode="w+", delete=False,
        )
        logger.info(
            f"omnivoice worker spawning: python_bin={self.python_bin}, "
            f"device={self.device}, stderr→{self._stderr_file.name}"
        )

        # PyTorch's default MPS watermark (0.7 × system RAM) is too
        # conservative on Apple Silicon when other apps are running — it
        # rejects allocations long before the GPU is actually saturated.
        # Setting it to 0.0 disables the upper bound and lets the allocator
        # use whatever unified memory is genuinely free; PyTorch warns this
        # "may cause system failure" but in practice macOS handles pressure
        # gracefully and this is the only way to render long OmniVoice
        # batches on a 32GB machine with normal apps open.
        env = os.environ.copy()
        env.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.0")

        try:
            self._proc = subprocess.Popen(
                [self.python_bin, str(_WORKER_SCRIPT)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=self._stderr_file,
                text=True,
                bufsize=1,
                env=env,
            )
        except FileNotFoundError as e:
            raise RuntimeError(
                f"omnivoice python interpreter not found: {self.python_bin}. "
                f"Set [omnivoice].python_bin in config.toml."
            ) from e

        init = {
            "model": self.model,
            "device": self.device,
            "sample_rate": self.sample_rate,
        }
        try:
            self._proc.stdin.write(json.dumps(init) + "\n")
            self._proc.stdin.flush()
        except BrokenPipeError:
            raise RuntimeError(
                f"omnivoice worker died during init: {self._drain_stderr_tail()}"
            )

        # First model load can take ~30s on CPU, ~17s on MPS. Cap generously.
        ready_line = self._readline_with_timeout(timeout_seconds=120.0)
        if not ready_line:
            raise RuntimeError(
                f"omnivoice worker produced no ready line. "
                f"stderr tail: {self._drain_stderr_tail()}"
            )
        try:
            resp = json.loads(ready_line.strip())
        except json.JSONDecodeError:
            raise RuntimeError(
                f"omnivoice worker emitted non-json on startup: {ready_line.strip()[:200]}. "
                f"stderr tail: {self._drain_stderr_tail()}"
            )
        if not resp.get("ready"):
            raise RuntimeError(
                f"omnivoice worker init failed: {resp.get('error')}. "
                f"stderr tail: {self._drain_stderr_tail()}"
            )

        logger.success(
            f"omnivoice worker ready: load_seconds={resp.get('load_seconds')}"
        )
        atexit.register(self.stop)

    def _readline_with_timeout(self, timeout_seconds: float) -> str:
        """Read one stdout line, raising/returning '' if the proc dies first.

        We use a tiny watcher thread instead of select() so this stays portable.
        """
        result: dict = {}

        def _read():
            try:
                result["line"] = self._proc.stdout.readline()
            except Exception as e:
                result["err"] = e

        t = threading.Thread(target=_read, daemon=True)
        t.start()
        t.join(timeout_seconds)
        if t.is_alive():
            # Watcher still blocked → kill the worker so we don't leak it.
            self.stop()
            raise RuntimeError(
                f"omnivoice worker timed out after {timeout_seconds:g}s"
            )
        if "err" in result:
            raise RuntimeError(f"omnivoice worker stdout read failed: {result['err']}")
        return result.get("line", "")

    def generate(self, req: dict, timeout_seconds: float) -> dict:
        """Send one TTS request, block until response arrives."""
        with self._lock:
            if not self._is_alive():
                logger.warning("omnivoice worker not alive, restarting…")
                self.start()

            try:
                self._proc.stdin.write(json.dumps(req) + "\n")
                self._proc.stdin.flush()
            except BrokenPipeError:
                stderr_tail = self._drain_stderr_tail()
                self._proc = None
                raise RuntimeError(
                    f"omnivoice worker stdin closed unexpectedly. "
                    f"stderr tail: {stderr_tail}"
                )

            resp_line = self._readline_with_timeout(timeout_seconds=timeout_seconds)
            if not resp_line:
                stderr_tail = self._drain_stderr_tail()
                self._proc = None
                raise RuntimeError(
                    f"omnivoice worker closed stdout. stderr tail: {stderr_tail}"
                )

            try:
                return json.loads(resp_line.strip())
            except json.JSONDecodeError as e:
                raise RuntimeError(
                    f"omnivoice worker emitted non-json response: "
                    f"{resp_line.strip()[:200]} ({e})"
                )

    def stop(self) -> None:
        """Best-effort shutdown — send `shutdown` then wait, kill on timeout."""
        if not self._is_alive():
            self._proc = None
            return
        try:
            self._proc.stdin.write('{"shutdown": true}\n')
            self._proc.stdin.flush()
        except Exception:
            pass
        try:
            self._proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            try:
                self._proc.wait(timeout=3)
            except Exception:
                pass
        finally:
            self._proc = None
            if self._stderr_file:
                try:
                    self._stderr_file.close()
                except Exception:
                    pass


# Singleton — rebuilt whenever the effective config signature changes.
_worker_instance: Optional[_PersistentWorker] = None
_worker_lock = threading.Lock()


def _get_worker() -> _PersistentWorker:
    global _worker_instance
    desired_sig = (_get_python_bin(), _get_model(), _get_device(), _get_sample_rate())
    with _worker_lock:
        if _worker_instance is None or _worker_instance.signature != desired_sig:
            if _worker_instance is not None:
                logger.info("omnivoice config changed, restarting worker")
                _worker_instance.stop()
            _worker_instance = _PersistentWorker(*desired_sig)
            _worker_instance.start()
        return _worker_instance


# ─── Public API ──────────────────────────────────────────────────────────────


def generate_speech(
    text: str,
    output_wav_path: str,
    instruct: Optional[str] = None,
    ref_audio: Optional[str] = None,
    ref_text: Optional[str] = None,
    speed: float = 1.0,
) -> bool:
    """Synthesize `text` to `output_wav_path` (WAV). Returns True on success."""
    Path(output_wav_path).parent.mkdir(parents=True, exist_ok=True)

    if _use_persistent_worker():
        return _generate_via_worker(
            text=text,
            output_wav_path=output_wav_path,
            instruct=instruct,
            ref_audio=ref_audio,
            ref_text=ref_text,
            speed=speed,
        )

    return _generate_via_oneshot_subprocess(
        text=text,
        output_wav_path=output_wav_path,
        instruct=instruct,
        ref_audio=ref_audio,
        ref_text=ref_text,
        speed=speed,
    )


def _generate_via_worker(
    text: str,
    output_wav_path: str,
    instruct: Optional[str],
    ref_audio: Optional[str],
    ref_text: Optional[str],
    speed: float,
) -> bool:
    req = {
        "text": text,
        "output": output_wav_path,
        "speed": speed,
    }
    if instruct:
        req["instruct"] = instruct
    if ref_audio:
        req["ref_audio"] = ref_audio
    if ref_text:
        req["ref_text"] = ref_text

    logger.info(
        f"omnivoice tts (persistent worker): device={_get_device()}, "
        f"ref_audio={'set' if ref_audio else 'none'}, "
        f"instruct={'set' if instruct else 'none'}, speed={speed}"
    )

    try:
        worker = _get_worker()
        t0 = time.monotonic()
        resp = worker.generate(req, timeout_seconds=_DEFAULT_TIMEOUT_SECONDS)
        wall = time.monotonic() - t0
    except Exception as e:
        logger.error(f"omnivoice worker call failed: {e}")
        return False

    if not resp.get("ok"):
        logger.error(f"omnivoice worker reported failure: {resp}")
        return False

    logger.debug(
        f"omnivoice worker inference={resp.get('elapsed', 0):.2f}s, wall={wall:.2f}s"
    )
    return os.path.exists(output_wav_path) and os.path.getsize(output_wav_path) > 0


def _generate_via_oneshot_subprocess(
    text: str,
    output_wav_path: str,
    instruct: Optional[str],
    ref_audio: Optional[str],
    ref_text: Optional[str],
    speed: float,
) -> bool:
    args = {
        "model": _get_model(),
        "device": _get_device(),
        "text": text,
        "output": output_wav_path,
        "sample_rate": _get_sample_rate(),
        "speed": speed,
    }
    if instruct:
        args["instruct"] = instruct
    if ref_audio:
        args["ref_audio"] = ref_audio
    if ref_text:
        args["ref_text"] = ref_text

    python_bin = _get_python_bin()
    logger.info(
        f"omnivoice tts (one-shot): python_bin={python_bin}, model={args['model']}, "
        f"device={args['device']}, "
        f"ref_audio={'set' if ref_audio else 'none'}, "
        f"instruct={'set' if instruct else 'none'}, speed={speed}"
    )

    try:
        proc = subprocess.run(
            [python_bin, "-c", _TTS_SCRIPT, json.dumps(args)],
            capture_output=True,
            text=True,
            timeout=_DEFAULT_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        logger.error(
            f"omnivoice python interpreter not found: {python_bin}. "
            f"Install python with torch+omnivoice or set [omnivoice].python_bin "
            f"in config.toml."
        )
        return False
    except subprocess.TimeoutExpired:
        logger.error(f"omnivoice tts timed out after {_DEFAULT_TIMEOUT_SECONDS}s")
        return False

    if proc.returncode != 0:
        err = proc.stderr.strip()[-500:] if proc.stderr else "unknown error"
        logger.error(f"omnivoice tts subprocess failed: {err}")
        return False

    last_line = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    try:
        result = json.loads(last_line)
    except (json.JSONDecodeError, IndexError):
        logger.error(
            f"omnivoice tts returned non-json stdout: "
            f"{proc.stdout[-200:]}{proc.stderr[-200:]}"
        )
        return False

    if not result.get("ok"):
        logger.error(f"omnivoice tts reported failure: {result}")
        return False

    return os.path.exists(output_wav_path) and os.path.getsize(output_wav_path) > 0
