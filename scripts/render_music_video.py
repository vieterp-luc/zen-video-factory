"""Render a long-form ambient music video (meditation / sleep / study, 1-2h).

Pipeline (separate from the narrated-video pipeline):
  1. Music — Pixabay via Playwright (no API): fetch N no-attribution tracks.
  2. B-roll — Pixabay video API: a few long calm clips.
  3. Assembly — ffmpeg: crossfade-stitch music + xfade-loop clips → final.

Run from repo root, e.g.:
    .venv/bin/python scripts/render_music_video.py \
        --mood "meditation" \
        --video-query "calm nature forest river" \
        --duration-hours 1 \
        --title-slug deep-meditation

Music fetch opens a (headed) Chrome using the bootstrapped Pixabay login.
"""
import argparse
import re
import sys
import time
import uuid
from pathlib import Path


def parse_duration(s: str) -> float:
    """Parse a duration string to seconds.

    Accepts: '1h23m', '1h23', '2h', '83m', '90', '1.5h'. Plain numbers are
    treated as hours (back-compat with --duration-hours). Odd values like
    '1h23m' read more organic than round '1h' — less "mass-produced" looking.
    """
    s = s.strip().lower()
    # Decimal hours: '1.5h'
    dec = re.fullmatch(r"([\d.]+)\s*h", s)
    if dec:
        return float(dec.group(1)) * 3600
    # Hours + minutes: '1h23m', '1h23', '2h', '83m'
    m = re.fullmatch(r"(?:(\d+)\s*h)?\s*(?:(\d+)\s*m?)?", s)
    if m and (m.group(1) or m.group(2)):
        return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60
    # Fallback: a bare float = hours.
    try:
        return float(s) * 3600
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid duration {s!r}; use e.g. '1h23m', '83m', '1.5h'"
        )

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.models.schema import VideoAspect  # noqa: E402
from app.services import material  # noqa: E402
from app.services import music_video  # noqa: E402
from app.services import pixabay_music  # noqa: E402


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--mood", required=True, help="music search term, e.g. 'meditation', 'sleep', 'study'")
    p.add_argument("--video-query", required=True, help="b-roll search term, e.g. 'calm nature night rain'")
    p.add_argument("--duration-hours", type=float, default=1.0, help="duration in hours (round; prefer --duration for organic values)")
    p.add_argument("--duration", type=str, default=None, help="flexible duration, e.g. '1h23m', '83m', '2h34m' — overrides --duration-hours")
    p.add_argument("--track-count", type=int, default=20, help="distinct music tracks to stitch (15-25)")
    p.add_argument("--scene-count", type=int, default=4, help="distinct b-roll clips to cycle (3-5)")
    p.add_argument("--min-clip-sec", type=int, default=15, help="ignore b-roll shorter than this")
    p.add_argument("--crossfade", type=float, default=3.0, help="audio crossfade seconds")
    p.add_argument("--xfade", type=float, default=2.0, help="video crossfade seconds")
    p.add_argument("--headless", action="store_true", help="run the music browser headless (risk: Cloudflare)")
    p.add_argument("--no-verify-license", action="store_true", help="skip per-track no-attribution check")
    p.add_argument("--output", default=None, help="output mp4 path (default: storage/music_videos/<id>.mp4)")
    # Spoken intro is opt-in: pass --intro-text "..." to add a guided-meditation
    # voice-over over the opening (music ducks beneath it). Off by default.
    p.add_argument(
        "--intro-text",
        default="",
        help="optional English narration over the opening; empty = no intro",
    )
    p.add_argument("--intro-voice", default="omnivoice:Andrew_TTS", help="voice for the intro narration")
    # Phase 5 — transformation layers (default ON; the editorial value that
    # keeps the channel monetizable under YouTube's reused-content rules).
    p.add_argument("--no-reverse-loop", action="store_true", help="disable boomerang b-roll (hard-loop instead)")
    p.add_argument("--ambient-file", default=None, help="ambient SFX bed (rain/fire/ocean .mp3) layered under music")
    p.add_argument("--ambient-mood", default=None, help="auto-fetch an ambient bed from Pixabay (e.g. 'rain', 'ocean waves', 'fireplace')")
    p.add_argument("--ambient-level", type=float, default=0.30, help="ambient bed volume (sleep: try 0.5)")
    p.add_argument("--noise-level", type=float, default=0.08, help="brown-noise floor level (0 to disable)")
    p.add_argument("--no-warmth", action="store_true", help="disable analog warmth EQ")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    target_sec = parse_duration(args.duration) if args.duration else args.duration_hours * 3600.0

    out_path = args.output or str(
        ROOT / "storage" / "music_videos" / f"{uuid.uuid4().hex[:12]}.mp4"
    )
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)

    h, rem = divmod(int(target_sec), 3600)
    print(f"=== music video: {args.mood} / {args.video_query} ===", flush=True)
    print(f"    target: {h}h{rem // 60:02d}m ({target_sec:.0f}s)", flush=True)
    print(f"    tracks: {args.track_count}, scenes: {args.scene_count}", flush=True)
    started = time.monotonic()

    # 1) Music ----------------------------------------------------------------
    print("\n[1/3] fetching music…", flush=True)
    tracks = pixabay_music.fetch_music(
        args.mood,
        count=args.track_count,
        headless=args.headless,
        verify_no_attribution=not args.no_verify_license,
    )
    track_paths = [t["path"] for t in tracks if t.get("path")]
    if not track_paths:
        print("no music fetched — aborting", file=sys.stderr)
        return 1
    print(f"    got {len(track_paths)} tracks", flush=True)

    # 2) B-roll (Pixabay video API) ------------------------------------------
    print("\n[2/3] fetching b-roll…", flush=True)
    items = material.search_videos_pixabay(
        search_term=args.video_query,
        minimum_duration=args.min_clip_sec,
        video_aspect=VideoAspect.landscape,
    )
    # Prefer the longest clips → fewer visible loops.
    items.sort(key=lambda m: m.duration, reverse=True)

    # Pixabay's API returns portrait clips too; keep only landscape so they
    # fill 16:9 without pillarboxing. Download candidates, probe, keep wide.
    clip_paths: list[str] = []
    for it in items:
        if len(clip_paths) >= args.scene_count:
            break
        path = material.save_video(it.url)
        if not path:
            continue
        w, h = music_video.video_dimensions(path)
        if w and h and w >= h:
            clip_paths.append(path)
        else:
            print(f"    skip portrait clip {w}x{h}", flush=True)
    if not clip_paths:
        print("no landscape b-roll downloaded — aborting", file=sys.stderr)
        return 1
    print(f"    got {len(clip_paths)} landscape clips", flush=True)

    # 2.4) Ambient bed (rain/fire/ocean) — auto-fetch via the music fetcher ----
    ambient_file = args.ambient_file
    if not ambient_file and args.ambient_mood:
        print(f"\n[ambient] fetching '{args.ambient_mood}' bed…", flush=True)
        amb = pixabay_music.fetch_music(
            args.ambient_mood,
            count=2,
            headless=args.headless,
            verify_no_attribution=not args.no_verify_license,
            section="sound-effects",  # real rain/fire/ocean, not rain-themed music
        )
        # Use the longest fetched clip as the looping bed.
        amb_paths = [a["path"] for a in amb if a.get("path")]
        if amb_paths:
            ambient_file = max(amb_paths, key=lambda p: music_video._ffprobe_duration(p))
            print(f"    ambient bed: {ambient_file}", flush=True)
        else:
            print("    ambient fetch failed — continuing without ambient bed", flush=True)

    # 2.5) Intro narration (English, OmniVoice) — opt-in via --intro-text ------
    intro_path = None
    if args.intro_text.strip():
        print("\n[intro] generating narration…", flush=True)
        from app.services import voice  # local import: pulls in TTS stack

        intro_path = str(Path(out_path).with_suffix(".intro.mp3"))
        sub = voice.tts(
            text=args.intro_text,
            voice_name=args.intro_voice,
            voice_rate=1.0,
            voice_file=intro_path,
        )
        if not sub:
            print("    intro generation failed — continuing without intro", flush=True)
            intro_path = None
        else:
            print(f"    intro ready: {intro_path}", flush=True)

    # 3) Assemble -------------------------------------------------------------
    print("\n[3/3] assembling (ffmpeg)…", flush=True)
    result = music_video.build_music_video(
        track_paths=track_paths,
        clip_paths=clip_paths,
        target_sec=target_sec,
        out_path=out_path,
        crossfade=args.crossfade,
        xfade=args.xfade,
        intro_audio_path=intro_path,
        reverse_loop=not args.no_reverse_loop,
        ambient_file=ambient_file,
        ambient_level=args.ambient_level,
        noise_level=args.noise_level,
        warmth=not args.no_warmth,
    )
    if intro_path:
        try:
            Path(intro_path).unlink()
        except OSError:
            pass

    elapsed = time.monotonic() - started
    print(f"\n=== done in {elapsed:.1f}s ===", flush=True)
    if not result:
        print("assembly failed (see logs)", file=sys.stderr)
        return 1
    print(f"output: {result}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
