"""Re-encode only the final video step for an existing task.

Reuses `audio.mp3`, `subtitle.srt`, and `combined-1.mp4` from a finished task
directory so you can tweak font/size/colors/aspect without paying the TTS or
Pexels cost again.

Usage: edit TASK_ID + the VideoParams overrides below, then:
    .venv/bin/python scripts/rerender_video.py
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.models.schema import VideoParams  # noqa: E402
from app.services import video as video_service  # noqa: E402

TASK_ID = "c0c74609f78e"

# ── overrides for this re-render ──────────────────────────────────────────────
# Everything else (font/size/colors/aspect) is inherited from the original run's
# saved params, so the look stays identical to final-1.
OVERRIDES = {
    "bgm_volume": 0.1,            # half of the 0.2 default — quieter background music
    "bgm_file": "output000.mp3",  # pin a track (original was "random", unrecoverable)
}


def main() -> int:
    task_dir = ROOT / "storage" / "tasks" / TASK_ID
    if not task_dir.exists():
        print(f"task dir missing: {task_dir}", file=sys.stderr)
        return 1

    script_json = task_dir / "script.json"
    if not script_json.exists():
        print(f"script.json missing: {script_json}", file=sys.stderr)
        return 1

    saved = json.loads(script_json.read_text(encoding="utf-8"))
    original_params = saved.get("params") or {}
    # `params` came from `VideoParams.model_dump()` so it round-trips cleanly.
    merged = {**original_params, **OVERRIDES}
    params = VideoParams(**merged)

    audio_path = task_dir / "audio.mp3"
    subtitle_path = task_dir / "subtitle.srt"
    combined_path = task_dir / "combined-1.mp4"
    for p in (audio_path, subtitle_path, combined_path):
        if not p.exists():
            print(f"required artifact missing: {p}", file=sys.stderr)
            return 1

    # Don't overwrite the original final-1.mp4 — emit as final-2.mp4 etc.
    idx = 2
    while (task_dir / f"final-{idx}.mp4").exists():
        idx += 1
    output_file = task_dir / f"final-{idx}.mp4"

    print(f"=== re-rendering {TASK_ID} → {output_file.name} ===", flush=True)
    print(f"    font_name: {params.font_name}", flush=True)
    print(f"    font_size: {params.font_size}", flush=True)
    print(f"    aspect:    {params.video_aspect}", flush=True)
    started = time.monotonic()
    video_service.generate_video(
        video_path=str(combined_path),
        audio_path=str(audio_path),
        subtitle_path=str(subtitle_path),
        output_file=str(output_file),
        params=params,
    )
    print(f"\n=== done in {time.monotonic() - started:.1f}s ===", flush=True)
    print(f"output: {output_file}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
