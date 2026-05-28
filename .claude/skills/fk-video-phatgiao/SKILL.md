---
name: fk-video-phatgiao
description: "Sinh video Phật giáo (3-7 phút, 16:9) bằng MoneyPrinterTurbo: LLM viết kịch bản tiếng Việt → OmniVoice TTS với giọng tăng/podcast → Pexels b-roll → moviepy ghép. Preset đã chốt qua nhiều lần test trên topic Vô thường."
argument-hint: "<chủ đề> [--voice <template>] [--paragraphs N] [--aspect landscape|portrait]"
---

# fk-video-phatgiao — Video Phật giáo end-to-end

Sinh 1 video Phật giáo hoàn chỉnh từ 1 chủ đề. Pipeline đã được tinh chỉnh cho ngữ điệu trang nghiêm + b-roll thiền/thiên nhiên + sub tiếng Việt đẹp.

## Khi nào dùng

User nói:
- "Tạo video Phật giáo về <chủ đề>"
- "Làm video kinh sách / thiền / Đạo Phật"
- Gõ trực tiếp `/fk-video-phatgiao <chủ đề>`

KHÔNG dùng cho các thể loại khác (khoa học, giải trí, marketing) — sẽ có skill `fk-video-<genre>` riêng.

## Preset đã chốt

| Tham số | Giá trị | Vì sao |
|---|---|---|
| `--voice` | `omnivoice:Phap_Van_podcast_TTS` | Tone trang nghiêm, đọc kinh sách hợp nhất. Alt: `Thien_Tam_TTS` (mềm), `Hong_Hanh_podcast_TTS` (nữ) |
| `--paragraphs` | `12` | ~3.5 phút audio — sweet spot engagement FB/YT |
| `--aspect` | `landscape` (16:9) | Đa số platform Phật giáo dùng landscape. Đổi `portrait` nếu cần Shorts/Reels |
| `--font` + `--font-size` | `UTM Kabel KT.ttf` @ `30` | Font Việt đủ diacritics, size vừa mắt cho 1080p |
| `--stroke-width 0` + `--text-bg none` | sub trắng không viền, không nền | Look gọn, hiện đại |
| `--video-source` | `pexels` | Có sẵn key trong config; alt: `pixabay` nếu muốn nhiều clip hơn |

## Workflow

1. **Hỏi chủ đề** nếu user chưa cho. Gợi ý 3-5 chủ đề Phật giáo phổ biến nếu user còn phân vân:
   - "Vô thường — Bài học lớn nhất của Đức Phật"
   - "Tứ Diệu Đế — Bốn sự thật cao quý"
   - "Buông bỏ — Bí quyết hạnh phúc Phật dạy"
   - "Nhân quả — Luật vũ trụ Phật dạy"
   - "Thiền định — Nghệ thuật quan sát tâm"

2. **Xác nhận voice** nếu user chưa chọn — default `Phap_Van_podcast_TTS`. Cho user biết các option khác (xem bảng template ở dưới).

3. **Cảnh báo thời gian render**:
   - MPS (nếu config `device = "mps"`): ~10-15 phút.
   - CPU (default an toàn): ~50-60 phút cho 12 paragraphs. Khuyên user pause work nặng khác.

4. **Chạy pipeline** ở background:
   ```bash
   .venv/bin/python scripts/render_video.py \
       --subject "<chủ đề user cho>" \
       --voice "omnivoice:Phap_Van_podcast_TTS" \
       --paragraphs 12 \
       --aspect landscape
   ```
   Dùng `Bash` tool với `run_in_background: true`, kèm `Monitor` tail log filter các mốc lớn (`generating script`, `generating audio`, `chunk N/M`, `downloading videos from`, `combining video`, `generating video:`, `done in`).

5. **Khi xong**, báo:
   - Path file `final-1.mp4` trong `storage/tasks/<id>/`
   - Audio duration, total wall time
   - Lệnh `open` để xem nhanh

6. **Nếu user muốn chỉnh sub/font/màu**, dùng `scripts/rerender_video.py` thay vì gen lại (~4 phút thay vì ~60 phút). Edit `TASK_ID` + `OVERRIDES` trong file đó.

## Voice templates có sẵn cho Phật giáo

Bundled trong `resource/tts/omnivoice/`:

| Template | Style | Hợp với |
|---|---|---|
| `Phap_Van_podcast_TTS` *(default)* | Nam, trang nghiêm, tốc độ chậm | Kinh sách, giảng pháp |
| `Thien_Tam_TTS` | Nam, ấm áp, mềm | Bài thiền, tĩnh tâm |
| `Hong_Hanh_podcast_TTS` | Nữ, podcast tone | Storytelling, đời sống |
| `Nguyen_Ngoc_Ngan_TTS` | Nam, kể chuyện kinh điển | Truyện cổ Phật giáo, sự tích |

Format: `omnivoice:<template_name>`. List đầy đủ: `cat resource/tts/omnivoice/templates.json`.

## Tham số có thể override

User có thể bảo "đổi voice X", "video 5 phút", "9:16 cho TikTok"... → pass thêm CLI args tương ứng:

- `--voice omnivoice:Thien_Tam_TTS`
- `--paragraphs 18` (≈ 5 phút) hoặc `--paragraphs 8` (≈ 2.3 phút)
- `--aspect portrait` (9:16)
- `--video-source pixabay`
- `--voice-rate 0.9` (chậm hơn, hợp Phật giáo)

## Lưu ý

- **Gemini multi-key pool** tự handle quota. Nếu thấy log `daily quota exhausted` cho vài key — bình thường, sẽ rotate sang key tiếp theo.
- **MPS OOM** trên video dài → đổi `device = "cpu"` trong `config.toml` `[omnivoice]`. Chậm 3-4x nhưng không OOM, máy không lag.
- **Search terms LLM trả** đôi khi đơn điệu (5 variation cùng từ) → b-roll có thể trùng concept. Nếu thấy không ưng, có thể edit `script.json` rồi rerender bằng `scripts/rerender_video.py` (KHÔNG support edit terms — phải gen lại từ đầu).

## Thêm preset cho thể loại khác

Pattern: clone skill này, đổi:
1. Tên thư mục → `.claude/skills/fk-video-{genre}/`
2. Frontmatter `name` + `description`
3. Voice template trong preset
4. Workflow gợi ý topic theo genre

Generic renderer `scripts/render_video.py` không cần thay đổi — chỉ là CLI args khác nhau.
