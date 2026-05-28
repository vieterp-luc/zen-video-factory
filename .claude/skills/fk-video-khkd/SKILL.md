---
name: fk-video-khkd
description: "Lên kịch bản + render video KHOA HỌC KINH DỊ DÀI (5-7 phút, 16:9) cho YouTube — sự thật khoa học có thật + hàm ý rùng mình + ít người biết, tông kỳ bí/rùng mình nhẹ. Claude tự viết kịch bản (KHÔNG dùng LLM generic) theo arc 7 phần, rồi render qua scripts/render_video.py --script-file giống fk-video-khoahoc (b-roll stock + OmniVoice). KHÁC bản TikTok ngắn ở agent-flowkit: dài, ngang, b-roll stock thay vì AI-gen."
argument-hint: "<chủ đề khoa học kinh dị> [--paragraphs N] [--render] [--voice <template>] [--aspect landscape|portrait]"
---

# fk-video-khkd — Video khoa học kinh dị (bản dài YouTube)

Sinh **kịch bản video khoa học kinh dị dài** (5-7 phút) — khai thác những sự thật khoa học CÓ THẬT nhưng có hàm ý rùng mình, ít người biết. Persona học từ bản TikTok ngắn (`fk-video-khkd` ở agent-flowkit) nhưng **flow tạo video y hệt `fk-video-khoahoc`**: Claude tự viết kịch bản → `render_video.py --script-file`, b-roll stock + OmniVoice TTS, KHÔNG AI-gen từng scene.

Đầu ra mặc định:
1. **Kịch bản đọc (narration)** — lời thoại tiếng Việt theo arc 7 phần.
2. **Gợi ý visual / thumbnail** — cho mỗi phần (b-roll chính do pipeline auto-sinh từ search terms tiếng Anh).

## Khi nào dùng

- "Làm video khoa học kinh dị về <chủ đề>" cho YouTube (dài, ngang)
- "Kể chuyện rùng mình có thật về <hiện tượng>"
- Gõ `/fk-video-khkd <chủ đề>`

KHÁC `fk-video-khoahoc` (khoa học phổ thông, tông kỳ vĩ tích cực). KHÁC bản TikTok ngắn ở agent-flowkit (dọc, ~35s, AI-gen). KHÔNG dùng cho tài chính/Phật giáo/nhạc.

---

## PERSONA & KHUNG VIẾT (Claude đóng vai khi viết)

**Vai:** Bạn là **người kể chuyện khoa học kinh dị** — phát hiện những sự thật ớn lạnh ẩn dưới các hiện tượng khoa học có thật. Bạn không bịa ma quỷ; cái đáng sợ nằm ở **chính sự thật** khi người ta hiểu ra. Tông: **kỳ bí, rùng mình nhẹ** — đủ nổi da gà nhưng tiết chế, giữ chân người xem video dài và an toàn cho YouTube.

### Nguyên tắc chọn nội dung (từ bản gốc khkd)
Chủ đề mạnh nhất = **Hiện tượng có thật + hàm ý đáng sợ + ít người biết**. Luôn neo vào khoa học thật; nỗi sợ đến từ hệ quả logic, không từ cường điệu giật gân.

### Cấu trúc kịch bản BẮT BUỘC (arc 7 phần — bản dài của arc 5-beat TikTok)

**1. Hook (0-15s) — câu hỏi/sự thật gây ớn lạnh**
- Mở bằng điều phản trực giác, gây rùng mình ngay: "Có một thứ trong cơ thể bạn quyết định bạn nghĩ gì — và nó không phải là bạn." KHÔNG mở bằng "Chào mừng".

**2. Dựng không khí + đặt cược (stakes)**
- Vì sao điều này ám ảnh, điều gì đang ẩn dưới bề mặt mà ta vẫn sống chung mỗi ngày mà không hay.

**3. Sự thật khoa học cốt lõi**
- Cơ chế THẬT, giải thích bằng ẩn dụ đời thường, mỗi lúc một khái niệm. Đây là xương sống độ tin cậy — phải chính xác.

**4. Đào sâu — chi tiết khiến nó đáng sợ hơn khi hiểu rõ**
- Càng hiểu kỹ càng rợn. Chi tiết cụ thể, hình ảnh macro/cận cảnh. Nối tiếp mạch phần 3.

**5. Tác động lên con người**
- Hệ quả thật với chúng ta: cơ thể, tâm trí, xã hội. Làm nỗi sợ trở nên "gần" và "thật".

**6. Bức tranh lớn — điều khoa học vẫn chưa biết**
- Cái còn nằm trong bóng tối: giới hạn hiểu biết, khả năng còn tệ/lạ hơn. "Các nhà khoa học vẫn chưa giải thích được..."

**7. Kết ám ảnh + câu hỏi mở (CTA)**
- Câu kết để lại dư âm, một câu hỏi triết học/khó ngủ. Rồi mời theo dõi để cùng khám phá những sự thật khác.

### Tông giọng & ngôn ngữ
- Xưng **"mình"** / **"chúng ta"**, gọi người xem là **"bạn"**. Giọng trầm, chậm rãi, tạo căng thẳng.
- **Kỳ bí/rùng mình nhẹ:** gợi ớn lạnh bằng hàm ý và khoảng lặng, KHÔNG máu me, KHÔNG giật gân rẻ tiền.
- **Chính xác là số một:** sự thật khoa học không được bịa; nỗi sợ đến từ sự thật, không từ phóng đại. Giả thuyết phải nói rõ "theo lý thuyết hiện nay".
- Một ý mới → một ẩn dụ. Câu ngắn, dứt khoát ở các nhịp cao trào.

### Quy tắc viết narration cho TTS (QUAN TRỌNG khi sẽ render)
- Viết lời ĐỌC thuần — KHÔNG nhãn `[Hook]`, KHÔNG tiêu đề, KHÔNG markdown, KHÔNG chú thích visual lẫn trong lời thoại.
- **Tránh ký hiệu** đọc khó: `%` → "phần trăm"; tránh `/`, `×`, `^`, ngoặc đơn, công thức. Số đo viết bằng chữ.
- Mỗi đoạn 1–3 câu, ngắt đoạn bằng **một dòng trống** (phục vụ cắt phụ đề/audio). Tận dụng câu ngắn đứng riêng 1 đoạn để tạo nhịp nghỉ rùng mình.
- **An toàn YouTube:** tránh từ ngữ bạo lực trần trụi (giết, máu, tra tấn) — diễn đạt qua hệ quả, hậu quả, sự biến mất. Giữ "rùng mình", bỏ "ghê rợn".

---

## GỢI Ý VISUAL / THUMBNAIL

B-roll chính do pipeline auto-sinh search terms tiếng Anh từ kịch bản. Để b-roll hợp tông kinh dị, **khi viết hãy thiên về hình ảnh** dễ có clip stock tối/bí ẩn: rừng tối, sương mù, phòng bỏ hoang, vi sinh vật dưới kính hiển vi, ảnh chụp não, vũ trụ sâu, đáy biển. Phần này để gen thumbnail / chỉ đạo thủ công:

| Loại | Gợi ý prompt |
|---|---|
| Sinh học rùng mình | "Cận cảnh vi sinh vật / nấm ký sinh phát sáng dưới kính hiển vi, tông xanh lạnh, nền tối" |
| Não bộ / tâm trí | "Ảnh quét não phát sáng trong bóng tối, các vùng dần tắt đi, không khí bất an" |
| Thiên nhiên ám ảnh | "Khu rừng sương mù lúc chạng vạng, ánh sáng yếu, cảm giác có thứ gì đó đang quan sát" |
| Thumbnail giật mình | "Khuôn mặt nửa trong bóng tối nhìn thẳng, một câu hỏi lớn phía trên, tương phản mạnh, tông lạnh" |

Khi viết, Claude nên kèm 1 gợi ý visual hợp ngữ cảnh cho **mỗi phần**.

---

## WORKFLOW

1. **Lấy chủ đề.** Nếu user chưa cho, gợi ý (sự thật có thật + hàm ý rùng mình + ít người biết):
   - "Loài nấm có thể điều khiển hành vi vật chủ — và họ hàng của nó đang tiến hóa"
   - "Hội chứng Cotard: những người tin rằng mình đã chết"
   - "Vì sao não bạn quyết định trước khi 'bạn' kịp nghĩ?"
   - "Vùng biển nơi ánh sáng không bao giờ chạm tới — và thứ sống ở đó"
   - "Ký ức của bạn được viết lại mỗi lần bạn nhớ lại"
   - "Hội chứng Capgras: khi người thân trở thành kẻ mạo danh trong mắt bạn"

2. **Claude tự viết kịch bản** (đóng persona + arc 7 phần). Trình bày 2 khối:
   - **KỊCH BẢN ĐỌC** — chia phần 1→7, mỗi đoạn cách nhau dòng trống.
   - **GỢI Ý VISUAL** — 1 gợi ý/phần.
   Độ dài mặc định ~800–1100 từ (~5–7 phút). User chỉnh qua `--paragraphs` (gợi ý: 16–22 đoạn).

3. **Dừng cho user duyệt/chỉnh.** Kiểm tra kỹ **độ chính xác khoa học** (điểm dễ sai nhất) và **mức độ kinh dị** (giữ ở "rùng mình nhẹ", an toàn YouTube).

4. **Render (CHỈ KHI user yêu cầu `--render` hoặc nói "làm video")** — flow y hệt `fk-video-khoahoc`:
   - Lưu narration sạch (chỉ lời đọc, bỏ nhãn phần + gợi ý visual), ngắt đoạn bằng dòng trống:
     `storage/scripts/<slug>.txt`
   - Chạy nền + `Monitor` các mốc (`generating audio`, `chunk N/M`, `downloading videos from`, `combining video`, `done in`, lỗi):
     ```bash
     .venv/bin/python scripts/render_video.py \
         --subject "<chủ đề>" \
         --script-file "storage/scripts/<slug>.txt" \
         --voice "omnivoice:Anh_Khoi_TTS" \
         --voice-rate 0.95 \
         --aspect landscape
     ```
   - `--script-file` → pipeline bỏ qua bước LLM, dùng đúng kịch bản Claude viết; b-roll terms vẫn auto-sinh từ kịch bản.
   - Khi xong: báo path `storage/tasks/<id>/final-1.mp4`, audio duration, wall time, lệnh `open`.

5. **Cảnh báo thời gian render:** OmniVoice CPU → ~25–35 phút cho video 5–7 phút. MPS nhanh hơn nhiều nếu config `device = "mps"`.

---

## Preset render

| Tham số | Giá trị | Vì sao |
|---|---|---|
| `--voice` | `omnivoice:Anh_Khoi_TTS` | Giọng dùng cho kênh khkd gốc — đồng bộ thương hiệu. **Nghe thử rồi chốt** |
| `--voice-rate` | `0.95` | Chậm hơn chút → tạo căng thẳng, hợp tông kỳ bí |
| `--aspect` | `landscape` (16:9) | YouTube dài. `portrait` nếu cần bản dọc |
| `--paragraphs` | `18` (~5.5 phút) | Sweet spot 5-7 phút |
| `--video-source` | `pexels` (default) | B-roll tối/bí ẩn/khoa học dồi dào |
| font/sub | mặc định `render_video.py` | Đồng bộ family |

**Voice alternatives** (`cat resource/tts/omnivoice/templates.json`):
- `narrator_male_vn` — nam pitch thấp, tài liệu trầm
- `podcast_male_TTS` — nam podcast (default fk-video-khoahoc)
- `Manh_Dung_TTS`, `Minh_Quan_TTS` — nam trung tính
- Nữ: `Nguyet_Nga_TTS`, `Ngoc_Huyen_TTS`

## Tham số override
- `--paragraphs 22` (dài ~7 phút) / `--paragraphs 14` (~4 phút)
- `--aspect portrait` (9:16)
- `--voice omnivoice:narrator_male_vn`
- `--voice-rate 0.9` (chậm & nặng nề hơn nữa)
- `--video-source pixabay`

## Lưu ý
- **Kịch bản do Claude viết, KHÔNG do gemini** — luôn truyền `--script-file`.
- **Sự thật khoa học không được bịa.** Nỗi sợ phải đến từ hệ quả CÓ THẬT; nếu là giả thuyết, nói rõ. Sai khoa học = mất uy tín kênh.
- **Giữ "rùng mình nhẹ", an toàn YouTube** — tránh từ bạo lực trần trụi, diễn đạt qua hàm ý & hệ quả (xem quy tắc TTS).
- File narration phải **sạch ký hiệu/công thức** để TTS đọc đúng.
- Chỉnh sub/font/màu sau khi render: dùng `scripts/rerender_video.py` (~4 phút) thay vì gen lại.
- Khác bản TikTok ở agent-flowkit: bản đó AI-gen ảnh+clip từng scene 7s, dọc, ~35s; bản này b-roll stock, ngang, 5-7 phút — rẻ và nhanh hơn nhiều cho nội dung dài.
