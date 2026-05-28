"""Long-running OmniVoice subprocess driver.

This file is launched as `python3.10 _omnivoice_worker.py` from the parent
MoneyPrinterTurbo process. It is intentionally standalone — it must NOT import
anything from the `app.*` namespace, because it runs inside the OmniVoice
Python environment (with torch + omnivoice installed), not the MPT env.

Protocol — newline-delimited JSON over stdin/stdout:

  ↓  init line (first):
     {"model": "k2-fsa/OmniVoice", "device": "mps", "sample_rate": 24000, "seed": 42}
  ↑  ready line:
     {"ready": true, "load_seconds": 17.2}

  ↓  request line:
     {"text": "...", "output": "/abs/path.wav",
      "ref_audio": "...", "ref_text": "...",     # OR
      "instruct": "...",
      "speed": 1.0}
  ↑  response line:
     {"ok": true, "path": "...", "elapsed": 5.3}
     OR
     {"ok": false, "error": "..."}

  ↓  shutdown:
     {"shutdown": true}   (or stdin EOF)

stderr is left raw — the parent captures it to a log file for debugging when
the worker dies unexpectedly.
"""
import json
import random
import sys
import time
import traceback

import numpy as np
import soundfile as sf
import torch

from omnivoice import OmniVoice


def _emit(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def _read_request() -> dict | None:
    line = sys.stdin.readline()
    if not line:
        return None
    line = line.strip()
    if not line:
        return {}
    return json.loads(line)


def _generate(model, sample_rate: int, req: dict) -> dict:
    kwargs = {"text": req["text"]}
    if req.get("ref_audio") and req.get("ref_text"):
        kwargs["ref_audio"] = req["ref_audio"]
        kwargs["ref_text"] = req["ref_text"]
    elif req.get("instruct"):
        kwargs["instruct"] = req["instruct"]
    if req.get("speed") and req["speed"] != 1.0:
        kwargs["speed"] = req["speed"]

    t0 = time.monotonic()
    audio = model.generate(**kwargs)
    wav = audio[0]
    if isinstance(wav, torch.Tensor):
        wav = wav.cpu().numpy()
    if wav.ndim > 1:
        wav = wav[0]
    wav = wav.astype(np.float32)
    sf.write(req["output"], wav, sample_rate)
    # Release MPS cache so long sessions don't accumulate per-generation
    # tensors and blow the watermark. Cheap (no model reload), big payoff on
    # chunked workloads.
    if hasattr(torch, "mps") and torch.backends.mps.is_available():
        torch.mps.empty_cache()
    return {"ok": True, "path": req["output"], "elapsed": time.monotonic() - t0}


def main() -> int:
    # ─── init ──────────────────────────────────────────────────────────────
    init_line = sys.stdin.readline()
    if not init_line:
        return 0
    try:
        init = json.loads(init_line.strip())
    except Exception as e:
        _emit({"ready": False, "error": f"bad init json: {e}"})
        return 1

    seed = int(init.get("seed", 42))
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)

    model_id = init["model"]
    device = init["device"]
    sample_rate = int(init["sample_rate"])

    t0 = time.monotonic()
    try:
        model = OmniVoice.from_pretrained(
            model_id, device_map=device, dtype=torch.float32
        )
    except Exception as e:
        _emit(
            {
                "ready": False,
                "error": f"model load failed: {e}",
                "trace": traceback.format_exc()[-1000:],
            }
        )
        return 1

    _emit({"ready": True, "load_seconds": round(time.monotonic() - t0, 2)})

    # ─── serve ─────────────────────────────────────────────────────────────
    while True:
        try:
            req = _read_request()
        except json.JSONDecodeError as e:
            _emit({"ok": False, "error": f"bad request json: {e}"})
            continue
        if req is None:  # stdin EOF
            break
        if not req:  # blank line — skip
            continue
        if req.get("shutdown"):
            break
        try:
            _emit(_generate(model, sample_rate, req))
        except Exception as e:
            _emit(
                {
                    "ok": False,
                    "error": str(e),
                    "trace": traceback.format_exc()[-500:],
                }
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
