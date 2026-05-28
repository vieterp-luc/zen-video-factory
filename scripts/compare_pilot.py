"""Render two 12-min Tibetan pilots from IDENTICAL sources for A/B comparison:
  - raw_*.mp4        : hard-loop, bare stitched music (no transformation layers)
  - layers_*.mp4     : reverse-loop b-roll + brown-noise + warmth

Same music + same clips → the only difference is Phase 5.
"""
import glob
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.models.schema import VideoAspect  # noqa: E402
from app.services import material, music_video  # noqa: E402

TARGET = 720  # 12 min


def main() -> int:
    tracks = sorted(glob.glob(str(ROOT / "storage/music_cache/tibetan*/*.mp3")))
    if not tracks:
        print("no cached tibetan tracks", file=sys.stderr)
        return 1

    # Fetch b-roll once via API, keep landscape, share between both builds.
    items = material.search_videos_pixabay(
        "misty mountain temple snow himalaya", minimum_duration=15,
        video_aspect=VideoAspect.landscape,
    )
    items.sort(key=lambda m: m.duration, reverse=True)
    clips = []
    for it in items:
        if len(clips) >= 4:
            break
        p = material.save_video(it.url)
        if p:
            w, h = music_video.video_dimensions(p)
            if w and h and w >= h:
                clips.append(p)
    if not clips:
        print("no landscape clips", file=sys.stderr)
        return 1
    print(f"shared sources: {len(tracks)} tracks, {len(clips)} clips", flush=True)

    out_dir = ROOT / "storage" / "music_videos"
    out_dir.mkdir(parents=True, exist_ok=True)

    print("\n=== A) RAW (no layers) ===", flush=True)
    t0 = time.monotonic()
    music_video.build_music_video(
        tracks, clips, TARGET, str(out_dir / "raw_tibetan.mp4"),
        reverse_loop=False, noise_level=0.0, warmth=False,
    )
    print(f"raw done in {time.monotonic()-t0:.1f}s", flush=True)

    print("\n=== B) FULL LAYERS ===", flush=True)
    t0 = time.monotonic()
    music_video.build_music_video(
        tracks, clips, TARGET, str(out_dir / "layers_tibetan.mp4"),
        reverse_loop=True, noise_level=0.08, warmth=True,
    )
    print(f"layers done in {time.monotonic()-t0:.1f}s", flush=True)

    print("\noutputs:", flush=True)
    print(f"  {out_dir/'raw_tibetan.mp4'}", flush=True)
    print(f"  {out_dir/'layers_tibetan.mp4'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
