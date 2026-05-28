"""Generic CLI driver for the MoneyPrinterTurbo pipeline.

Designed to be reused across video genres — each genre (Buddhism, science,
history, etc.) is just a different argument preset. The Claude Code skills in
`.claude/skills/fk-video-*/` are thin wrappers around this script.

Run from the repo root, e.g.:

    .venv/bin/python scripts/render_video.py \
        --subject "Vô thường - Bài học lớn nhất của Đức Phật" \
        --voice omnivoice:Phap_Van_podcast_TTS \
        --paragraphs 12 \
        --aspect landscape

All settings have sensible defaults so you can also just pass `--subject`.
"""
import argparse
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.models.schema import VideoAspect, VideoParams  # noqa: E402
from app.services import task as task_service  # noqa: E402


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--subject", required=True, help="video topic in the target language")
    p.add_argument(
        "--script-file",
        default=None,
        help="path to a pre-written narration .txt (paragraphs separated by blank "
        "lines). When set, the LLM script step is skipped and this text is used "
        "verbatim — for hand-authored / persona scripts (e.g. fk-kichban-taichinh).",
    )
    p.add_argument("--language", default="vi", help="LLM output language (default: vi)")
    p.add_argument(
        "--paragraphs",
        type=int,
        default=5,
        help="number of script paragraphs (≈17s audio each); 12 ≈ 3.5 min",
    )
    p.add_argument(
        "--voice",
        default="omnivoice:Hai_KC_TTS",
        help="voice_name passed to TTS dispatcher",
    )
    p.add_argument("--voice-rate", type=float, default=1.0)
    p.add_argument("--voice-volume", type=float, default=1.0)
    p.add_argument(
        "--aspect",
        choices=["landscape", "portrait"],
        default="landscape",
        help="landscape=16:9 (YouTube/FB), portrait=9:16 (Shorts/Reels/TikTok)",
    )
    p.add_argument("--clip-duration", type=int, default=6, help="per-clip seconds in the b-roll cut")
    p.add_argument("--video-count", type=int, default=1, help="number of final variants")
    p.add_argument("--video-source", default="pexels", choices=["pexels", "pixabay", "local"])
    p.add_argument("--no-subtitle", action="store_true", help="disable subtitles")
    # Subtitle styling — defaults match the Vô thường final-4 settings.
    p.add_argument("--font", default="UTM Kabel KT.ttf", help="font file under resource/fonts/")
    p.add_argument("--font-size", type=int, default=30)
    p.add_argument("--text-color", default="#FFFFFF")
    p.add_argument("--stroke-width", type=float, default=0.0)
    p.add_argument("--stroke-color", default=None)
    p.add_argument(
        "--text-bg",
        choices=["none", "black"],
        default="none",
        help="subtitle background — 'none' = transparent, 'black' = solid box",
    )
    p.add_argument("--n-threads", type=int, default=4, help="moviepy thread count for encode")
    p.add_argument("--task-id", default=None, help="override task id (default: random hex)")
    p.add_argument(
        "--stop-at",
        default="video",
        choices=["script", "terms", "audio", "subtitle", "materials", "video"],
        help="early-exit the pipeline before a given step (debug)",
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()
    task_id = args.task_id or uuid.uuid4().hex[:12]

    video_script = ""
    if args.script_file:
        script_path = Path(args.script_file)
        if not script_path.is_file():
            print(f"script file not found: {script_path}", flush=True)
            return 1
        video_script = script_path.read_text(encoding="utf-8").strip()
        if not video_script:
            print(f"script file is empty: {script_path}", flush=True)
            return 1

    params = VideoParams(
        video_subject=args.subject,
        video_script=video_script,
        video_language=args.language,
        paragraph_number=args.paragraphs,
        voice_name=args.voice,
        voice_rate=args.voice_rate,
        voice_volume=args.voice_volume,
        video_source=args.video_source,
        video_aspect=(
            VideoAspect.landscape.value
            if args.aspect == "landscape"
            else VideoAspect.portrait.value
        ),
        video_clip_duration=args.clip_duration,
        video_count=args.video_count,
        subtitle_enabled=not args.no_subtitle,
        font_name=args.font,
        font_size=args.font_size,
        text_fore_color=args.text_color,
        stroke_width=args.stroke_width,
        stroke_color=args.stroke_color,
        text_background_color=args.text_bg == "black",
        n_threads=args.n_threads,
    )

    print(f"=== task {task_id} ===", flush=True)
    print(f"    subject : {args.subject}", flush=True)
    if video_script:
        print(f"    script  : pre-written ({len(video_script)} chars, LLM step skipped)", flush=True)
    print(f"    voice   : {args.voice}", flush=True)
    print(f"    aspect  : {args.aspect}, paragraphs: {args.paragraphs}", flush=True)
    print(f"    font    : {args.font} @ {args.font_size}px", flush=True)
    started = time.monotonic()
    result = task_service.start(task_id, params, stop_at=args.stop_at)
    elapsed = time.monotonic() - started

    print(f"\n=== done in {elapsed:.1f}s ===", flush=True)
    if not result:
        print("task failed (see logs above)", flush=True)
        return 1

    for vid in result.get("videos", []) or []:
        print(f"video: {vid}", flush=True)
    if result.get("audio_duration"):
        print(f"audio duration: {result['audio_duration']}s", flush=True)
    if result.get("script"):
        print(f"script chars: {len(result['script'])}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
