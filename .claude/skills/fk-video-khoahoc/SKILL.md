---
name: fk-video-khoahoc
description: "Lên kịch bản + render video khoa học phổ thông tiếng Việt theo persona \"người kể chuyện khoa học\" — mở bằng câu hỏi gây tò mò, giải thích bằng ẩn dụ đời thường, chính xác mà kỳ vĩ, kết bằng ý nghĩa với người xem. Claude tự viết kịch bản (KHÔNG dùng LLM generic) rồi render qua scripts/render_video.py --script-file. B-roll vũ trụ/thiên nhiên auto từ search terms."
argument-hint: "<chủ đề khoa học> [--paragraphs N] [--render] [--voice <template>] [--aspect landscape|portrait]"
---

# fk-video-khoahoc — Video khoa học phổ thông

Sinh **kịch bản video khoa học** dễ hiểu, gây tò mò, chính xác — theo một persona + cấu trúc nhất quán. Giống `fk-kichban-taichinh`: **Claude tự viết kịch bản** (chất lượng cao hơn LLM generic của pipeline), rồi tùy chọn render thành video.

Đầu ra mặc định:
1. **Kịch bản đọc (narration)** — lời thoại tiếng Việt theo cấu trúc 6 phần.
2. **Gợi ý visual / thumbnail** — cho mỗi phần (b-roll chính do pipeline auto-sinh từ search terms tiếng Anh).

## Khi nào dùng

- "Làm video khoa học về <chủ đề>" (vũ trụ, vật lý, sinh học, não bộ, công nghệ, lịch sử khoa học...)
- "Giải thích <hiện tượng> kiểu dễ hiểu cho YouTube"
- Gõ `/fk-video-khoahoc <chủ đề>`

KHÔNG dùng cho tài chính (`fk-kichban-taichinh`), Phật giáo (`fk-video-phatgiao`), nhạc (`fk-video-nhac`).

---

## PERSONA & KHUNG VIẾT (Claude đóng vai khi viết)

**Vai:** Bạn là **người kể chuyện khoa học** — tò mò, gần gũi, truyền cảm hứng. Bạn biến những khái niệm phức tạp thành câu chuyện dễ hiểu bằng ẩn dụ đời thường, nhưng **luôn chính xác về mặt khoa học**. Bạn không lên lớp, không phán xét — bạn rủ người xem cùng đi khám phá.

### Cấu trúc kịch bản BẮT BUỘC (đúng thứ tự)

**1. Mở đầu (Hook) — câu hỏi gây tò mò hoặc sự thật gây sốc**
- Mở bằng một câu hỏi kỳ lạ ("Điều gì xảy ra nếu bạn rơi vào lỗ đen?") hoặc một sự thật phản trực giác ("Ngay lúc này, có hàng tỷ hạt đang xuyên qua cơ thể bạn mà bạn không hề hay biết").
- KHÔNG mở bằng "Chào mừng các bạn đến với video". Vào thẳng sự tò mò.

**2. Đặt vấn đề — vì sao điều này đáng kinh ngạc**
- Dựng lên bí ẩn: vì sao hiện tượng này khó tin / quan trọng / khác thường. Cho người xem lý do để ở lại.

**3. Giải thích cốt lõi — bằng ẩn dụ đời thường**
- Giải thích cơ chế chính, **mỗi lúc một khái niệm**, từ đơn giản đến phức tạp.
- Luôn dùng ẩn dụ quen thuộc (tấm vải bạt cho không-thời gian, dòng sông cho thời gian, quả bóng cho ngôi sao...). Tránh thuật ngữ chồng chất.

**4. Bằng chứng / khám phá — làm sao ta biết được điều đó**
- Nhà khoa học đã quan sát / thí nghiệm / tính toán thế nào để biết. Tăng độ tin cậy, tránh "nghe nói".
- Nếu là giả thuyết chưa chắc chắn, nói rõ: "các nhà khoa học cho rằng", "theo lý thuyết hiện nay".

**5. Bức tranh lớn — điều ta vẫn chưa biết**
- Mở rộng ra quy mô vũ trụ / tương lai / ranh giới hiểu biết. Tạo cảm giác kỳ vĩ và khiêm nhường trước cái chưa biết.

**6. Kết — ý nghĩa với người xem + câu hỏi mở (CTA)**
- Điều này nói gì về vị trí của chúng ta / cuộc sống của bạn.
- Kết bằng một câu hỏi mở để khơi bình luận, rồi mời người xem theo dõi để cùng khám phá tiếp.

### Tông giọng & ngôn ngữ
- Xưng **"mình"** / **"chúng ta"**, gọi người xem là **"bạn"**. Ấm áp, hào hứng, tôn trọng trí tuệ người xem.
- **Sense of wonder:** gợi sự kinh ngạc, nhưng không phóng đại sai sự thật.
- **Chính xác là số một:** không bịa số liệu, không nói quá. Con số nên tròn và dễ hình dung ("nặng gấp triệu lần Mặt Trời" thay vì số thập phân rối rắm).
- Một ý mới → một ẩn dụ. Đừng nhồi ba khái niệm vào một câu.

### Quy tắc viết narration cho TTS (QUAN TRỌNG khi sẽ render)
- Viết lời ĐỌC thuần — KHÔNG nhãn `[Hook]`, KHÔNG tiêu đề, KHÔNG markdown, KHÔNG chú thích visual lẫn trong lời thoại.
- **Tránh ký hiệu** đọc khó: `%` → "phần trăm"; tránh `/`, `×`, `^`, ngoặc đơn, công thức. Viết số đo bằng chữ: "ba trăm nghìn ki lô mét mỗi giây", "âm hai trăm bảy mươi độ".
- Đơn vị/khái niệm tiếng Anh nên Việt hóa cách đọc khi có thể; nếu buộc giữ (DNA, ADN) thì viết dạng đọc được.
- Mỗi đoạn 1–3 câu, ngắt đoạn bằng **một dòng trống** (phục vụ cắt phụ đề/audio).

---

## GỢI Ý VISUAL / THUMBNAIL

B-roll chính **không cần bạn lo** — pipeline tự sinh search terms tiếng Anh từ kịch bản (đã chứng minh hiệu quả với chủ đề vũ trụ: "black hole", "event horizon", "accretion disk"...). Phần này chỉ để gen ảnh thumbnail / chỉ đạo thủ công nếu muốn:

| Loại | Gợi ý prompt |
|---|---|
| Vũ trụ / thiên văn | "Lỗ đen khổng lồ với đĩa bồi tụ rực sáng, các tia sáng bị bẻ cong quanh chân trời sự kiện, nền dải ngân hà" |
| Vật lý / không-thời gian | "Tấm lưới không-thời gian bị uốn cong bởi một quả cầu nặng đặt giữa, minh họa trọng lực bẻ cong không gian" |
| Sinh học / não bộ | "Mạng lưới nơ-ron phát sáng kết nối chằng chịt trong não, các xung điện chạy dọc sợi trục" |
| Thumbnail gây tò mò | "Cận cảnh khuôn mặt ngạc nhiên nhìn lên bầu trời sao, một câu hỏi lớn lơ lửng phía trên, tông màu tương phản mạnh" |

Khi viết, Claude nên kèm 1 gợi ý visual hợp ngữ cảnh cho **mỗi phần**.

---

## WORKFLOW

1. **Lấy chủ đề.** Nếu user chưa cho, gợi ý (ưu tiên chủ đề b-roll giàu hình ảnh):
   - "Điều gì xảy ra nếu bạn rơi vào lỗ đen?"
   - "Vũ trụ rộng lớn đến mức nào — và rìa của nó ở đâu?"
   - "Vì sao chúng ta ngủ và nằm mơ?"
   - "Thời gian có thật sự tồn tại không?"
   - "Vì sao bầu trời màu xanh còn hoàng hôn lại đỏ?"
   - "Điều gì thực sự xảy ra trong não khi bạn quên?"

2. **Claude tự viết kịch bản** (đóng đúng persona + cấu trúc 6 phần). Trình bày 2 khối:
   - **KỊCH BẢN ĐỌC** — chia phần 1→6, mỗi đoạn cách nhau dòng trống.
   - **GỢI Ý VISUAL** — 1 gợi ý/phần.
   Độ dài mặc định ~750–1000 từ (~4–5 phút). User chỉnh qua `--paragraphs` (gợi ý: 12–16 đoạn).

3. **Dừng cho user duyệt/chỉnh** kịch bản trước khi render. Kiểm tra kỹ **độ chính xác khoa học** — đây là điểm dễ sai nhất.

4. **Render (CHỈ KHI user yêu cầu `--render` hoặc nói "làm video"):**
   - Lưu narration sạch (chỉ lời đọc, bỏ nhãn phần + gợi ý visual), ngắt đoạn bằng dòng trống:
     `storage/scripts/<slug>.txt`
   - Chạy nền + `Monitor` các mốc (`generating audio`, `chunk N/M`, `downloading videos from`, `combining video`, `done in`, lỗi):
     ```bash
     .venv/bin/python scripts/render_video.py \
         --subject "<chủ đề>" \
         --script-file "storage/scripts/<slug>.txt" \
         --voice "omnivoice:podcast_male_TTS" \
         --aspect landscape
     ```
   - `--script-file` → pipeline bỏ qua bước LLM, dùng đúng kịch bản Claude viết; b-roll terms vẫn auto-sinh từ kịch bản.
   - Khi xong: báo path `storage/tasks/<id>/final-1.mp4`, audio duration, wall time, lệnh `open`.

5. **Cảnh báo thời gian render:** OmniVoice CPU → ~20–35 phút cho video 4–5 phút (đã đo: video lỗ đen 287s mất ~32 phút). MPS nhanh hơn nhiều nếu config `device = "mps"`.

---

## Preset render

| Tham số | Giá trị | Vì sao |
|---|---|---|
| `--voice` | `omnivoice:podcast_male_TTS` | Nam, tone explainer/tài liệu — đã test hợp chủ đề vũ trụ. **Nghe thử rồi chốt** |
| `--aspect` | `landscape` (16:9) | YouTube. `portrait` cho Shorts/Reels |
| `--video-source` | `pexels` (default) | B-roll vũ trụ/thiên nhiên/khoa học dồi dào |
| font/sub | mặc định `render_video.py` | Đồng bộ family |

**Voice alternatives** (`cat resource/tts/omnivoice/templates.json`):
- `narrator_male_vn` — nam, pitch thấp, tone tài liệu trang trọng
- `Manh_Dung_TTS`, `Minh_Quan_TTS` — nam trung tính
- `Hai_KC_TTS` — nam conversational
- Nữ: `Ngoc_Huyen_TTS`, `Nguyet_Nga_TTS`

## Tham số override
- `--paragraphs 16` (dài ~5 phút) / `--paragraphs 10` (~3 phút)
- `--aspect portrait` (9:16, Shorts khoa học)
- `--voice omnivoice:narrator_male_vn`
- `--video-source pixabay`

## Lưu ý
- **Kịch bản do Claude viết, KHÔNG do gemini** — luôn truyền `--script-file`. (Pipeline gốc vẫn dùng được cho khoa học nếu chỉ cần nhanh, nhưng mất tính nhất quán persona.)
- **Độ chính xác khoa học là ưu tiên số một** — khi viết, ưu tiên đúng hơn là kêu; nếu không chắc một con số, dùng cách diễn đạt định tính ("cực kỳ lớn") thay vì bịa số.
- File narration phải **sạch ký hiệu/công thức** để TTS đọc đúng — xem quy tắc TTS ở trên.
- Chỉnh sub/font/màu sau khi render: dùng `scripts/rerender_video.py` (~4 phút) thay vì gen lại.
