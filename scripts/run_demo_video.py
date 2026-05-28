"""One-shot demo: gen a Buddhism short video (Vô thường) end-to-end.

Run from the repo root with `.venv/bin/python scripts/run_demo_video.py`.
Reads settings from config.toml; only the pipeline params live here.
"""
import sys
import time
import uuid
from pathlib import Path

# Allow running this from the repo root without installing the package.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.models.schema import VideoParams, VideoAspect  # noqa: E402
from app.services import task as task_service  # noqa: E402


def main() -> int:
    task_id = uuid.uuid4().hex[:12]
    params = VideoParams(
        video_subject="Vô thường - Bài học lớn nhất của Đức Phật",
        video_language="vi",
        paragraph_number=12,
        voice_name="omnivoice:Phap_Van_podcast_TTS",
        voice_rate=1.0,
        voice_volume=1.0,
        video_source="pexels",
        video_aspect=VideoAspect.landscape.value,
        video_clip_duration=6,
        video_count=1,
        subtitle_enabled=True,
        # Subtitle styling locked in after iterating from final-1 → final-4:
        # UTM Kabel KT has full Vietnamese diacritics; no stroke and no
        # background box for a clean, modern look on landscape video.
        font_name="UTM Kabel KT.ttf",
        font_size=30,
        text_fore_color="#FFFFFF",
        stroke_width=0,
        stroke_color=None,
        text_background_color=False,
        n_threads=4,
    )

    print(f"=== task {task_id} starting ===", flush=True)
    print(f"    subject: {params.video_subject}", flush=True)
    print(f"    voice: {params.voice_name}", flush=True)
    print(f"    aspect: {params.video_aspect}, paragraphs: {params.paragraph_number}", flush=True)
    started = time.monotonic()
    result = task_service.start(task_id, params, stop_at="video")
    elapsed = time.monotonic() - started

    print(f"\n=== done in {elapsed:.1f}s ===", flush=True)
    if not result:
        print("task failed (see logs above)", flush=True)
        return 1

    for vid in result.get("videos", []):
        print(f"video: {vid}", flush=True)
    print(f"audio duration: {result.get('audio_duration')}s", flush=True)
    print(f"script chars: {len(result.get('script') or '')}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
