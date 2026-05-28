"""Long-form music-video assembler (ffmpeg, not moviepy).

Builds 1-2 hour ambient music videos: many stitched tracks over a small set of
looping b-roll scenes. moviepy is unusable at this length (loads frames into
RAM, hours of CPU encode), so everything here is ffmpeg — and the long video
loop is stream-copied, not re-encoded, so a 2h render stays in the minutes.

Pipeline:
  stitch_audio()        — acrossfade N tracks, repeat to target, fade out
  build_looping_video() — xfade a few clips into one cycle, stream-loop to target
  mux()                 — copy-mux looped video + stitched audio
  build_music_video()   — orchestrate the three
"""
import subprocess
from pathlib import Path
from typing import Optional

from loguru import logger


def _ffprobe_duration(path: str) -> float:
    try:
        out = subprocess.run(
            [
                "ffprobe", "-v", "quiet", "-show_entries", "format=duration",
                "-of", "csv=p=0", path,
            ],
            capture_output=True, text=True, timeout=60,
        )
        return float(out.stdout.strip())
    except Exception as e:
        logger.warning(f"ffprobe failed for {path}: {e}")
        return 0.0


def video_dimensions(path: str) -> tuple[int, int]:
    """Return (width, height) of a video, or (0, 0) on failure."""
    try:
        out = subprocess.run(
            [
                "ffprobe", "-v", "quiet", "-select_streams", "v:0",
                "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", path,
            ],
            capture_output=True, text=True, timeout=60,
        )
        w, h = out.stdout.strip().split("x")
        return int(w), int(h)
    except Exception as e:
        logger.warning(f"ffprobe dimensions failed for {path}: {e}")
        return 0, 0


def _run_ffmpeg(args: list[str], desc: str, timeout: int = 3600) -> bool:
    logger.info(f"ffmpeg: {desc}")
    proc = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args],
        capture_output=True, text=True, timeout=timeout,
    )
    if proc.returncode != 0:
        logger.error(f"ffmpeg {desc} failed: {proc.stderr[-800:]}")
        return False
    return True


def stitch_audio(
    track_paths: list[str],
    target_sec: float,
    out_path: str,
    crossfade: float = 3.0,
    fade_out: float = 6.0,
) -> Optional[str]:
    """Crossfade-stitch tracks, repeating the list until >= target, then trim.

    acrossfade overlaps each pair by `crossfade`s for seamless mood flow.
    The final clip is trimmed to exactly target_sec with an `fade_out` tail.
    """
    usable = [t for t in track_paths if _ffprobe_duration(t) > 1.0]
    if not usable:
        logger.error("stitch_audio: no usable tracks")
        return None

    durations = {t: _ffprobe_duration(t) for t in usable}

    # Repeat the playlist until the crossfaded total covers the target.
    playlist: list[str] = []
    total = 0.0
    i = 0
    while total < target_sec + crossfade:
        t = usable[i % len(usable)]
        playlist.append(t)
        # each added track contributes (dur - crossfade) after the first
        total += durations[t] - (crossfade if len(playlist) > 1 else 0)
        i += 1
        if len(playlist) > 2000:  # safety
            break

    inputs: list[str] = []
    for t in playlist:
        inputs += ["-i", t]

    # Chain acrossfades: [0][1]→[a1], [a1][2]→[a2], …
    parts = []
    prev = "[0:a]"
    for idx in range(1, len(playlist)):
        out_lbl = f"[a{idx}]"
        parts.append(
            f"{prev}[{idx}:a]acrossfade=d={crossfade}:c1=tri:c2=tri{out_lbl}"
        )
        prev = out_lbl
    # Final: trim to target + fade out tail.
    fade_start = max(target_sec - fade_out, 0)
    parts.append(
        f"{prev}atrim=0:{target_sec:.3f},afade=t=out:st={fade_start:.3f}:d={fade_out}[aout]"
    )
    filtergraph = ";".join(parts) if len(playlist) > 1 else (
        f"[0:a]atrim=0:{target_sec:.3f},afade=t=out:st={fade_start:.3f}:d={fade_out}[aout]"
    )

    args = [
        *inputs,
        "-filter_complex", filtergraph,
        "-map", "[aout]",
        "-c:a", "libmp3lame", "-b:a", "192k",
        out_path,
    ]
    ok = _run_ffmpeg(args, f"stitch {len(playlist)} segments → {target_sec:.0f}s audio")
    return out_path if ok else None


def _boomerang_clip(
    clip: str, out: str, width: int, height: int, fps: int, max_sec: float
) -> bool:
    """Normalize a clip to WxH/fps (capped at max_sec), then forward+reverse it.

    A boomerang clip starts and ends on the same frame, so when it repeats there
    is no jump-cut — the "seamless infinite loop" the channel needs. Reversing
    buffers frames in RAM, so we normalize to 1080p AND cap the length first to
    keep peak memory bounded (≈3MB/frame × fps × max_sec).
    """
    norm = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps}"
    )
    filtergraph = (
        f"[0:v]{norm},split=2[a][b];[b]reverse[r];[a][r]concat=n=2:v=1[v]"
    )
    return _run_ffmpeg(
        [
            "-t", f"{max_sec:.3f}",
            "-i", clip,
            "-filter_complex", filtergraph,
            "-map", "[v]",
            "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
            "-pix_fmt", "yuv420p",
            out,
        ],
        f"boomerang {Path(clip).name}",
        timeout=900,
    )


def build_looping_video(
    clip_paths: list[str],
    target_sec: float,
    out_path: str,
    xfade: float = 2.0,
    width: int = 1920,
    height: int = 1080,
    fps: int = 30,
    boomerang: bool = False,
    boomerang_max_sec: float = 30.0,
) -> Optional[str]:
    """xfade clips into one cycle, then stream-loop (copy) the cycle to target.

    The cycle is the only thing re-encoded; the long loop is stream-copied so a
    2h video assembles in minutes regardless of length.

    With `boomerang`, each clip is first turned into a forward+reverse loop
    (capped at `boomerang_max_sec` to bound reverse memory) so motion eases
    back on itself instead of hard-cutting when it repeats.
    """
    usable = [c for c in clip_paths if _ffprobe_duration(c) > xfade + 1.0]
    if not usable:
        logger.error("build_looping_video: no usable clips")
        return None

    cycle_path = str(Path(out_path).with_suffix(".cycle.mp4"))
    boomerang_tmps: list[str] = []

    if boomerang:
        out_dir = Path(out_path).parent
        base = Path(out_path).stem
        boomed = []
        for i, c in enumerate(usable):
            bpath = str(out_dir / f"{base}.boom{i:02d}.mp4")
            if _boomerang_clip(c, bpath, width, height, fps, boomerang_max_sec):
                boomed.append(bpath)
                boomerang_tmps.append(bpath)
        if not boomed:
            logger.error("build_looping_video: all boomerangs failed")
            return None
        usable = boomed  # already normalized to WxH/fps

    durations = [_ffprobe_duration(c) for c in usable]

    inputs: list[str] = []
    for c in usable:
        inputs += ["-i", c]

    # Normalize every clip: scale into frame, pad, fixed sar + fps.
    norm = []
    for idx in range(len(usable)):
        norm.append(
            f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps}[v{idx}]"
        )

    if len(usable) == 1:
        filtergraph = norm[0].replace("[v0]", "[vout]")
    else:
        # xfade chain with cumulative offsets.
        chain = []
        prev = "[v0]"
        cumulative = durations[0]
        for idx in range(1, len(usable)):
            out_lbl = "[vout]" if idx == len(usable) - 1 else f"[vx{idx}]"
            offset = cumulative - xfade
            chain.append(
                f"{prev}[v{idx}]xfade=transition=fade:duration={xfade}:"
                f"offset={offset:.3f}{out_lbl}"
            )
            cumulative += durations[idx] - xfade
            prev = out_lbl
        filtergraph = ";".join(norm + chain)

    # 1) Render the cycle once (re-encode, intra-friendly GOP for clean looping).
    ok = _run_ffmpeg(
        [
            *inputs,
            "-filter_complex", filtergraph,
            "-map", "[vout]",
            "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
            "-pix_fmt", "yuv420p",
            "-g", str(fps * 2), "-keyint_min", str(fps * 2), "-sc_threshold", "0",
            cycle_path,
        ],
        f"render {len(usable)}-clip cycle",
    )
    if not ok:
        return None

    cycle_dur = _ffprobe_duration(cycle_path)
    if cycle_dur <= 0:
        return None
    loops = int(target_sec // cycle_dur) + 1

    # 2) Stream-loop the cycle (copy, no re-encode) and trim to target.
    ok = _run_ffmpeg(
        [
            "-stream_loop", str(loops),
            "-i", cycle_path,
            "-t", f"{target_sec:.3f}",
            "-c", "copy",
            out_path,
        ],
        f"loop cycle ×{loops} → {target_sec:.0f}s video",
    )
    for tmp in [cycle_path, *boomerang_tmps]:
        try:
            Path(tmp).unlink()
        except OSError:
            pass
    return out_path if ok else None


def build_layered_audio(
    music_path: str,
    out_path: str,
    target_sec: float,
    ambient_file: Optional[str] = None,
    ambient_level: float = 0.30,
    noise_level: float = 0.08,
    warmth: bool = True,
) -> Optional[str]:
    """Layer the music into an immersive bed instead of a bare track.

    The "3-layer formula": music (primary) + an ambient SFX bed (rain/fire/ocean
    — looped from `ambient_file` if given) + a low brown-noise floor (generated,
    no asset needed). `warmth` gently rolls off the highs so the result feels
    analog rather than digitally sharp. This editorial layer is what separates
    the output from a raw Pixabay compilation.
    """
    inputs = ["-i", music_path]
    # Brown noise floor — generated, so always available.
    inputs += ["-f", "lavfi", "-t", f"{target_sec:.3f}", "-i", "anoisesrc=color=brown:amplitude=0.3"]
    has_ambient = bool(ambient_file)
    if has_ambient:
        inputs += ["-stream_loop", "-1", "-t", f"{target_sec:.3f}", "-i", ambient_file]

    parts = ["[0:a]volume=1.0[m]", f"[1:a]volume={noise_level}[n]"]
    mix_labels = "[m][n]"
    n_inputs = 2
    if has_ambient:
        parts.append(f"[2:a]volume={ambient_level}[amb]")
        mix_labels = "[m][n][amb]"
        n_inputs = 3
    parts.append(
        f"{mix_labels}amix=inputs={n_inputs}:duration=first:normalize=0[mix]"
    )
    # Warmth + a limiter so the summed layers never clip.
    tail = "highshelf=f=8000:g=-4," if warmth else ""
    parts.append(f"[mix]{tail}alimiter=limit=0.95[aout]")
    filtergraph = ";".join(parts)

    ok = _run_ffmpeg(
        [
            *inputs,
            "-filter_complex", filtergraph,
            "-map", "[aout]",
            "-c:a", "libmp3lame", "-b:a", "192k",
            out_path,
        ],
        f"layer audio (noise={noise_level}, ambient={'yes' if has_ambient else 'no'}, warmth={warmth})",
    )
    return out_path if ok else None


def mix_intro_narration(
    music_path: str,
    intro_path: str,
    out_path: str,
    lead_in: float = 2.0,
    duck_to: float = 0.35,
    tail: float = 1.5,
) -> Optional[str]:
    """Overlay a spoken intro onto the music, ducking the music underneath it.

    Turns a bare music compilation into a "guided meditation" — the
    transformative element that keeps the channel on the right side of
    YouTube's reused-content monetization rules. Music ducks to `duck_to`
    during the narration window, then returns to full volume.
    """
    narr_dur = _ffprobe_duration(intro_path)
    if narr_dur <= 0:
        logger.warning("intro narration unreadable; skipping mix")
        return None
    duck_end = lead_in + narr_dur + tail
    delay_ms = int(lead_in * 1000)
    filtergraph = (
        f"[0:a]volume=enable='between(t,{lead_in},{duck_end:.3f})':volume={duck_to}[m];"
        f"[1:a]adelay={delay_ms}|{delay_ms}[n];"
        f"[m][n]amix=inputs=2:duration=first:normalize=0[aout]"
    )
    ok = _run_ffmpeg(
        [
            "-i", music_path,
            "-i", intro_path,
            "-filter_complex", filtergraph,
            "-map", "[aout]",
            "-c:a", "libmp3lame", "-b:a", "192k",
            out_path,
        ],
        f"mix intro narration ({narr_dur:.0f}s, duck→{duck_to})",
    )
    return out_path if ok else None


def mux(video_path: str, audio_path: str, out_path: str, target_sec: float) -> Optional[str]:
    """Copy-mux looped video + stitched audio into the final file."""
    ok = _run_ffmpeg(
        [
            "-i", video_path,
            "-i", audio_path,
            "-map", "0:v", "-map", "1:a",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-t", f"{target_sec:.3f}",
            "-shortest",
            out_path,
        ],
        "mux video + audio",
    )
    return out_path if ok else None


def build_music_video(
    track_paths: list[str],
    clip_paths: list[str],
    target_sec: float,
    out_path: str,
    work_dir: Optional[str] = None,
    crossfade: float = 3.0,
    xfade: float = 2.0,
    intro_audio_path: Optional[str] = None,
    reverse_loop: bool = False,
    ambient_file: Optional[str] = None,
    ambient_level: float = 0.30,
    noise_level: float = 0.08,
    warmth: bool = True,
) -> Optional[str]:
    """Full assembly: stitched audio + looped b-roll → final music video.

    Transformation layers (Phase 5) lift the output above a raw compilation:
      * `reverse_loop`  — boomerang b-roll for seamless motion.
      * `ambient_file` / `noise_level` / `warmth` — layered, warmed audio bed.
      * `intro_audio_path` — spoken intro ducked over the opening.
    """
    work = Path(work_dir) if work_dir else Path(out_path).parent
    work.mkdir(parents=True, exist_ok=True)
    audio_tmp = str(work / "music_stitched.mp3")
    layered_tmp = str(work / "music_layered.mp3")
    video_tmp = str(work / "video_looped.mp4")
    mixed_tmp = str(work / "music_with_intro.mp3")
    temps = [audio_tmp, video_tmp]

    logger.info(
        f"build_music_video: {len(track_paths)} tracks, {len(clip_paths)} clips, "
        f"target {target_sec:.0f}s, reverse_loop={reverse_loop}, "
        f"ambient={'yes' if ambient_file else 'no'}, warmth={warmth}, "
        f"intro={'yes' if intro_audio_path else 'no'}"
    )

    if not stitch_audio(track_paths, target_sec, audio_tmp, crossfade=crossfade):
        return None

    # Layer the audio bed (noise + optional ambient + warmth).
    audio_for_mux = audio_tmp
    if ambient_file or noise_level > 0 or warmth:
        if build_layered_audio(
            audio_tmp, layered_tmp, target_sec,
            ambient_file=ambient_file, ambient_level=ambient_level,
            noise_level=noise_level, warmth=warmth,
        ):
            audio_for_mux = layered_tmp
            temps.append(layered_tmp)
        else:
            logger.warning("audio layering failed; using bare stitched music")

    # Spoken intro ducked over the (layered) audio.
    if intro_audio_path:
        if mix_intro_narration(audio_for_mux, intro_audio_path, mixed_tmp):
            audio_for_mux = mixed_tmp
            temps.append(mixed_tmp)
        else:
            logger.warning("intro mix failed; using audio without intro")

    if not build_looping_video(
        clip_paths, target_sec, video_tmp, xfade=xfade, boomerang=reverse_loop
    ):
        return None
    if not mux(video_tmp, audio_for_mux, out_path, target_sec):
        return None

    for tmp in temps:
        try:
            Path(tmp).unlink()
        except OSError:
            pass
    logger.success(f"music video built: {out_path}")
    return out_path
