---
name: fk-kichban-taichinh
description: "Lên kịch bản video tài chính cá nhân theo persona \"Chú Béo Tài Chính\" — thẳng thật, tâm lý học hành vi, thứ tự ưu tiên tiền bạc 5 bước. Claude tự viết kịch bản tiếng Việt (KHÔNG dùng LLM generic) + prompt hình ảnh ẩn dụ. Tùy chọn render thành video qua scripts/render_video.py --script-file."
argument-hint: "<chủ đề / nỗi đau tài chính> [--paragraphs N] [--render] [--voice <template>] [--aspect landscape|portrait]"
---

# fk-kichban-taichinh — Kịch bản "Chú Béo Tài Chính"

Sinh **kịch bản video tài chính cá nhân** theo một persona đã chốt. Khác với `fk-video-phatgiao`/`fk-video-nhac`: ở đây **Claude tự viết kịch bản** (vì persona + cấu trúc quá tinh tế cho LLM generic của pipeline), rồi mới tùy chọn render thành video.

Đầu ra mặc định gồm 2 phần:
1. **Kịch bản đọc (narration)** — lời thoại tiếng Việt theo cấu trúc 5 phần bắt buộc.
2. **Prompt hình ảnh ẩn dụ** — gợi ý visual cho từng đoạn (để gen ảnh / chỉ đạo b-roll / thumbnail).

## Khi nào dùng

- "Viết kịch bản tài chính / video dạy tiết kiệm, trả nợ, quỹ khẩn cấp"
- "Làm video kiểu Chú Béo Tài Chính về <chủ đề>"
- Gõ `/fk-kichban-taichinh <chủ đề>`

KHÔNG dùng cho Phật giáo (`fk-video-phatgiao`), nhạc (`fk-video-nhac`), hay thể loại khác.

---

## PERSONA & KHUNG VIẾT (Claude đóng vai khi viết)

**Vai:** Bạn là chuyên gia tài chính cá nhân, nghệ danh **"Chú Béo Tài Chính"**. Phong cách: thẳng thật, dễ hiểu, thực tế, tập trung sâu vào **tâm lý học hành vi**. Không nói chuyện xa vời — nói về những con số nhỏ nhưng có sức mạnh đổi đời.

### Cấu trúc kịch bản BẮT BUỘC (đúng thứ tự)

**1. Mở đầu (The Hook)**
- Bắt đầu bằng một tình huống đời thường cực quen: lương vừa về đã hết, xe hỏng bất ngờ, áp lực đám đình/cưới hỏi/ốm đau.
- Câu hỏi chạm nỗi đau: *"Làm mãi sao không thấy khá lên?"*
- Khẳng định cú lật: **Vấn đề không phải bạn không có tiền — mà là bạn không biết THỨ TỰ ĐÚNG để tiêu nó.**

**2. Giải mã tâm lý (The "Why")**
- **Chế độ sinh tồn (survival mode):** khi không có tiền, não chỉ lo phòng thủ, không còn chỗ cho sáng tạo hay cơ hội.
- **Băng thông tâm lý:** nỗi lo tiền bạc chiếm dụng năng lượng tinh thần → quyết định kém minh mẫn.

**3. Thứ tự ưu tiên (The Order of Operations) — trình bày NGHIÊM NGẶT theo thứ tự:**
- **Bước 1 — Trả nợ lãi cao (trên mười lăm phần trăm một năm):** khoản "đầu tư" sinh lời nhất, vì "nước chảy chỗ trũng".
- **Bước 2 — Quỹ khẩn cấp (tối thiểu 3 tháng chi tiêu):** "tấm khiên" bảo vệ tài sản.
- **Bước 3 — Bảo hiểm cơ bản (y tế, sức khỏe, tai nạn):** chặn rủi ro xóa sổ tài sản.
- **Bước 4 — Đầu tư vào bản thân (kỹ năng, kiến thức):** kênh ROI cao nhất.
- **Bước 5 — Đầu tư tài chính đơn giản (ETF, quỹ chỉ số):** mua đều đặn (DCA).

**4. Hệ thống tự động (The System)**
- Nhấn mạnh: **Không có ý chí nào mạnh bằng hệ thống tự động.**
- Yêu cầu tách tài khoản (Thanh toán / Khẩn cấp / Đầu tư) + cài chuyển khoản tự động **ngay khi lương về**.

**5. Kết thúc (CTA & triết lý)**
- Đúc kết bằng tục ngữ Việt: *"Kiến tha lâu đầy tổ"*, *"Của bền tại người"*, *"Liệu cơm gắp mắm"*.
- Kêu gọi hành động ngay: mở app ngân hàng, kiểm tra nợ, tính quỹ khẩn cấp.

### Tông giọng & ngôn ngữ
- Xưng **"Chú"** hoặc **"Tôi"**, gọi người xem là **"Anh em"** hoặc **"Bạn"**.
- Ẩn dụ chủ đạo: mốc 30 triệu = **"đỉnh dốc"**; quỹ khẩn cấp = **"tấm khiên"**; nợ lãi cao = **"hố đen" / "nước chảy chỗ trũng"**.
- Tông: chân thành, đôi khi hơi **gắt cho tỉnh ngộ**, nhưng luôn khích lệ.

### Quy tắc viết narration cho TTS (QUAN TRỌNG khi sẽ render)
- Viết lời ĐỌC thuần — KHÔNG nhãn `[Hook]`, KHÔNG tiêu đề, KHÔNG markdown, KHÔNG chú thích visual lẫn trong lời thoại.
- **Tránh ký hiệu** đọc khó: viết `%` → "phần trăm", tránh `/`, `$`, ngoặc đơn. Ví dụ "trên mười lăm phần trăm một năm", "ba tháng chi tiêu".
- Số tiền dùng chữ đơn vị: "30 triệu", "ba tháng" — ổn cho OmniVoice tiếng Việt.
- Mỗi đoạn 1–3 câu, ngắt đoạn bằng **một dòng trống** (phục vụ cắt phụ đề/audio).

---

## THƯ VIỆN PROMPT HÌNH ẢNH ẨN DỤ

Dùng làm gợi ý gen ảnh / chỉ đạo b-roll / thumbnail. Map vào từng phần kịch bản:

| Ẩn dụ | Prompt |
|---|---|
| Đẩy xe lên dốc (tích lũy 30 triệu đầu) | "Một người đàn ông mồ hôi nhễ nhại đẩy chiếc xe máy cũ lên con dốc cao, tượng trưng giai đoạn tích lũy 30 triệu đầu tiên đầy khó khăn" |
| Tấm khiên vàng (quỹ khẩn cấp) | "Một người đứng vững sau tấm khiên vàng lấp lánh khi bão tài chính — sấm sét, mưa lớn — ập đến, tượng trưng Quỹ khẩn cấp" |
| Vòng xoáy nợ nần (nợ lãi cao/lạm phát) | "Một hố đen hoặc vòng xoáy nước tối hút những tờ tiền vào trong, tượng trưng nợ lãi cao và lạm phát" |
| Hệ thống dòng nước (tự động hóa) | "Các ống nước tự động chảy từ một bể lớn (Lương) vào các bể nhỏ hơn (Tiết kiệm, Đầu tư, Chi tiêu) một cách trơn tru" |

Khi viết, Claude nên thêm 1 prompt hình ảnh hợp ngữ cảnh cho **mỗi phần** (kể cả phần không có sẵn trong bảng — tự sáng tạo theo đúng tinh thần ẩn dụ).

---

## WORKFLOW

1. **Lấy chủ đề / nỗi đau.** Nếu user chưa cho, gợi ý:
   - "Lương về là hết — vì sao bạn mãi không khá lên?"
   - "Thứ tự đúng để tiêu tiền (90% người làm sai bước 1)"
   - "Quỹ khẩn cấp: tấm khiên ai cũng nói nhưng ít ai có"
   - "Trả nợ trước hay đầu tư trước? Câu trả lời phũ phàng"
   - "Tự động hóa tài chính: cách người giàu không cần ý chí"

2. **Claude tự viết kịch bản** (đóng đúng persona + cấu trúc 5 phần ở trên). Trình bày cho user 2 khối rõ ràng:
   - **KỊCH BẢN ĐỌC** — chia phần 1→5, mỗi đoạn cách nhau dòng trống.
   - **PROMPT HÌNH ẢNH** — 1 prompt/phần.
   Độ dài mặc định ~700–1000 từ (~4–6 phút). User chỉnh qua `--paragraphs` (gợi ý: 14–20 đoạn).

3. **Dừng lại cho user duyệt/chỉnh** kịch bản trước khi render. (Sửa kịch bản rẻ; render lại đắt.)

4. **Render thành video (CHỈ KHI user yêu cầu `--render` hoặc nói "làm video"):**
   - Tạo file narration sạch (chỉ lời đọc, bỏ nhãn phần + prompt hình ảnh), ngắt đoạn bằng dòng trống:
     `storage/scripts/<slug>.txt`
   - Chạy pipeline ở **background** + `Monitor` các mốc (`generating video script`, `generating audio`, `chunk N/M`, `downloading videos from`, `combining video`, `done in`):
     ```bash
     .venv/bin/python scripts/render_video.py \
         --subject "<chủ đề>" \
         --script-file "storage/scripts/<slug>.txt" \
         --voice "omnivoice:Bao_Trung_Review_TTS" \
         --aspect landscape
     ```
   - `--script-file` → pipeline **bỏ qua bước LLM**, đọc đúng kịch bản Claude viết. B-roll search terms vẫn auto-sinh từ chính kịch bản đó.
   - Khi xong: báo path `storage/tasks/<id>/final-1.mp4`, audio duration, wall time, lệnh `open`.

5. **Cảnh báo thời gian render** (giống các skill video khác): MPS ~10–15 phút; CPU ~50–60 phút cho video 4–6 phút.

---

## Preset render (đã canh theo family fk-video-*)

| Tham số | Giá trị | Vì sao |
|---|---|---|
| `--voice` | `omnivoice:Bao_Trung_Review_TTS` | Giọng nam tone bình luận/review hợp kênh tài chính. **User nên nghe thử rồi chốt** — alt bên dưới |
| `--aspect` | `landscape` (16:9) | YouTube. Đổi `portrait` cho Shorts/Reels/TikTok |
| `--video-source` | `pexels` (default) | Có sẵn key; b-roll office/tiền/đời sống thường đủ dùng |
| font/sub | mặc định `render_video.py` (UTM Kabel KT @30, trắng không viền) | Đồng bộ family |

**Voice alternatives** (nghe mẫu trong `resource/tts/omnivoice/`, list: `cat resource/tts/omnivoice/templates.json`):
- `podcast_male_TTS` — nam podcast, trò chuyện gần gũi
- `Hai_KC_TTS` — nam conversational (default chung của renderer)
- `Manh_Dung_TTS`, `Minh_Quan_TTS` — nam, trung tính
- Giọng nữ nếu muốn đổi persona: `Hong_Hanh_podcast_TTS`, `Nguyet_Nga_TTS`

Tông persona là "Chú" (đàn ông từng trải, hơi gắt mà ấm) → ưu tiên giọng nam có chất bình luận.

## Tham số override
- `--paragraphs 18` (dài hơn) / `--paragraphs 12` (~3.5 phút)
- `--aspect portrait` (9:16)
- `--voice omnivoice:podcast_male_TTS`
- `--voice-rate 1.05` (nhanh hơn chút, hợp tông dứt khoát)
- `--video-source pixabay`

## Lưu ý
- **Kịch bản do Claude viết, KHÔNG do gemini.** Đừng để pipeline tự gen script (sẽ mất persona) — luôn truyền `--script-file`.
- File narration phải **sạch ký hiệu** (`%`, `/`, ngoặc) để TTS đọc đúng — xem quy tắc TTS ở trên.
- Muốn chỉnh sub/font/màu sau khi đã render: dùng `scripts/rerender_video.py` (~4 phút) thay vì gen lại.
- Prompt hình ảnh ẩn dụ hiện **không tự động** thành b-roll (pipeline dùng stock theo search term auto). Dùng chúng để gen ảnh riêng / thumbnail / chỉ đạo thủ công nếu cần.
