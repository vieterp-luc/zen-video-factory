---
name: fk-video-nhac
description: "Sinh video nhạc không lời dài 1-2h (thiền/ngủ/đọc sách) cho YouTube: nhạc Pixabay qua Playwright (stitch nhiều track + crossfade) trên b-roll cảnh tĩnh loop. Dùng ffmpeg, KHÔNG moviepy — 2h render trong vài phút."
argument-hint: "<mood nhạc> <cảnh b-roll> [--duration-hours N] [--track-count N] [--scene-count N]"
---

# fk-video-nhac — Video nhạc ambient 1-2h

Sinh video nhạc không lời dài (meditation / sleep / study / reading music) cho YouTube. Pipeline **riêng biệt** với pipeline narration (`fk-video-phatgiao`) — không LLM, không TTS, không subtitle. Chỉ: nhạc + b-roll loop.

## Khi nào dùng

User nói:
- "Tạo video nhạc thiền / nhạc ngủ / nhạc đọc sách 1-2 tiếng"
- "Làm video nhạc không lời dài để đăng YouTube"
- Gõ `/fk-video-nhac`

KHÔNG dùng cho video có narration (→ dùng `fk-video-phatgiao` hoặc `fk-video-<genre>`).

## Kiến trúc (đã build + test)

```
1. Music — Pixabay qua Playwright (KHÔNG có API):
   app/services/pixabay_music.py
   - Persistent Chrome profile login sẵn (bootstrap: scripts/pixabay_bootstrap.py)
   - Search mood → click play từng track → intercept CDN .mp3 URL → tải bằng requests
   - Lọc "no attribution" (Pixabay Content License) — verify qua detail page
   - Cache: storage/music_cache/<mood>/
2. B-roll — Pixabay video API (đã có key trong config):
   - Search cảnh tĩnh → lọc landscape (bỏ clip dọc) → lấy clip dài nhất
3. Assembly — ffmpeg (app/services/music_video.py):
   - stitch_audio: acrossfade N track, lặp playlist tới đủ giờ, fade out cuối
   - build_looping_video: xfade 3-5 clip thành 1 cycle, stream-loop (COPY) tới target
   - mux: copy video + aac audio
   → 2h video assemble trong ~5-10 phút (loop copy, không re-encode)
```

## Preset đã chốt

| Tham số | Giá trị | Ghi chú |
|---|---|---|
| Music stitch | 15-25 track cùng mood + crossfade 3s | đa dạng, đỡ nhàm cho 1-2h |
| B-roll | 3-5 cảnh landscape, xfade 2s, xoay vòng | lọc bỏ clip dọc tự động |
| License | no-attribution only (Pixabay Content License) | verify per-track |
| Aspect | 16:9 (1920×1080) | YouTube |
| Audio | crossfade 3s + fade out 6s cuối | seamless |

## Tiền điều kiện

**Login Pixabay 1 lần** (nếu chưa):
```
! .venv/bin/python scripts/pixabay_bootstrap.py
```
Mở Chrome thật → login Pixabay → Enter. Session lưu ở `storage/pixabay_profile/`.
(Pixabay dùng Cloudflare Turnstile chặn bot → phải dùng Chrome thật `channel=chrome` + stealth, đã handle trong code.)

## Workflow

1. **Hỏi mood + cảnh b-roll** nếu user chưa cho:
   - Mood nhạc (search term tiếng Anh): `meditation`, `sleep`, `study`, `relaxing`, `ambient`, `piano`, `lofi`...
   - Cảnh b-roll (search term): `calm nature forest river`, `rain window night`, `ocean waves sunset`, `fireplace cozy`, `snow falling forest`...

2. **Xác nhận độ dài**: 1h hay 2h? (`--duration-hours`)

3. **Cảnh báo thời gian**:
   - Music fetch: ~2-3 phút (browser click từng track)
   - B-roll: ~30s-1 phút
   - Assembly ffmpeg: cycle render ~30s-1 phút + loop copy ~vài phút
   - **Tổng ~5-10 phút cho 1-2h video** (KHÔNG phải hàng giờ như moviepy)

4. **Chạy** (background + Monitor `[1/3]`, `[2/3]`, `[3/3]`, `ffmpeg:`, `done in`):
   ```bash
   .venv/bin/python scripts/render_music_video.py \
       --mood "meditation" \
       --video-query "calm nature forest river" \
       --duration-hours 1 \
       --track-count 20 \
       --scene-count 4
   ```

5. **Khi xong**: báo path `storage/music_videos/<id>.mp4`, size, duration, lệnh `open`.

## Tham số override

- `--duration "1h23m"` — thời lượng LẺ (1h23m, 2h34m, 83m, 1.5h). Ưu tiên dùng cái này thay `--duration-hours` tròn → nhìn organic, đỡ "máy đẻ hàng loạt"
- `--duration-hours 2` (tròn, fallback)
- `--track-count 25` (nhiều nhạc hơn)
- `--scene-count 5` (nhiều cảnh hơn)
- `--min-clip-sec 30` (chỉ clip dài ≥30s → ít loop visible hơn)
- `--crossfade 4` / `--xfade 3` (transition mượt hơn)
- `--no-verify-license` (skip license check — nhanh hơn ~30s, dùng khi chắc mood toàn track free)
- `--headless` (chạy browser ẩn — RỦI RO Cloudflare có thể chặn; default headed an toàn hơn)
- `--intro-text "..."` (TẮT mặc định) — đọc English narration (Andrew_TTS) over opening, nhạc duck 35% lúc đọc. Biến music compilation → guided session, chống "reused content" khi xét YPP. Bật nếu định monetize.

## Transformation layers (Phase 5 — mặc định BẬT)

Để chống YouTube reject "reused/inauthentic content" (chính sách 2026), pipeline tự thêm editorial layers thay vì ghép thô Pixabay:

| Layer | Mặc định | Tắt bằng | Tác dụng |
|---|---|---|---|
| **Reverse-loop (boomerang)** | ON | `--no-reverse-loop` | b-roll chạy xuôi→ngược → loop seamless không cắt cảnh, motion "designed" |
| **Brown-noise floor** | ON (0.08) | `--noise-level 0` | nền noise sinh bằng ffmpeg → immersive, không cần asset |
| **Warmth EQ** | ON | `--no-warmth` | highshelf -4dB → cảm giác analog, bớt sắc digital |
| **Ambient SFX bed** | OFF | `--ambient-file rain.mp3` | layer mưa/lửa/biển dưới nhạc (công thức 3 tầng). Cần file SFX tự cung cấp |
| **Intro narration** | OFF | `--intro-text "..."` | guided meditation voice-over |

**Lưu ý YPP**: kể cả full layers, monetize KHÔNG chắc 100% — YouTube đánh giá tổng thể. Differentiation mạnh nhất vẫn là narration gốc (kết hợp với kênh `fk-video-phatgiao`). Khi upload: tick "Altered/synthetic content" nếu dùng intro narration (giọng TTS tổng hợp); nhạc/video Pixabay là human-made nên phần đó không cần.

**Boomerang memory**: `reverse` filter buffer frames trong RAM → code đã normalize xuống 1080p + cap clip ở `boomerang_max_sec=30s` để bound memory (~2.7GB/clip, render tuần tự).

## Lưu ý

- **Size**: ~35-50 MB/phút @ crf 26 → 2h ≈ 4-6GB. YouTube OK. Giảm bằng cách sửa `crf` trong `music_video.py:build_looping_video` (26→28 giảm ~30%).
- **Cloudflare Turnstile**: nếu login hết hạn → chạy lại bootstrap. Music fetch headed (mở window) để qua bot-check; đừng `--headless` trừ khi test.
- **Track timeout**: thỉnh thoảng 1 track play/capture timeout (15s) → tự skip, lấy track kế. Bình thường.
- **License**: Pixabay Content License = no attribution. Filter verify per-track qua detail page. Nếu muốn chắc 100% cho monetize, giữ verify on (default).
- **B-roll loop visible**: cảnh lặp lại sau mỗi cycle (= tổng độ dài 3-5 clip). Muốn ít lặp → tăng `--scene-count` hoặc `--min-clip-sec`.

## Thêm mood preset khác

Chỉ là CLI args khác — không cần đụng code:
- Nhạc ngủ: `--mood "sleep" --video-query "rain window night dark"`
- Nhạc đọc sách: `--mood "study lofi" --video-query "cozy library autumn"`
- Nhạc piano thư giãn: `--mood "relaxing piano" --video-query "misty mountain sunrise"`
