---
name: ai-image-gen
description: >-
  Use this skill when the user wants to generate AI images, game art, UI mockups,
  icons, characters, backgrounds, or marketing banners using the image-generator
  subagent, with a mandatory Pre-Flight Intake Gate (reference check, brief,
  aspect ratio, HD/Full HD/2K/4K exact pixel resolution, and special constraints),
  studio-grade prompt engineering, exact-size post-processing, and visual QA.
---

# AI Image Generation Studio (`ai-image-gen`)

Generate production-ready AI images (Game UI mockups, isolated icons/props, characters, environments, promotional banners) with **strict input alignment**, **exact HD / Full HD / 2K / 4K pixel delivery**, and **autonomous visual QA**.

---

## Stage 0 — Mandatory Pre-Flight Intake Gate (ALWAYS ASK BEFORE GENERATING!)

Before calling `image-generator`, ALWAYS ask the user via `ask_question` (skip ONLY items the user already explicitly stated in their prompt!) to lock down the generation brief:

1. **Có ảnh Reference không (`Reference Mode`)?**
   - **Không có Ref:** Gen mới hoàn toàn từ mô tả.
   - **Có 1 ảnh Ref:** Khóa phong cách / bố cục / bảng màu theo ảnh Ref (yêu cầu user gửi ảnh hoặc đường dẫn file gốc).
   - **Có nhiều ảnh Ref:** Kết hợp (VD: nhân vật từ Ref A + phong cách/UI từ Ref B, hoặc đồng bộ nhiều màn hình cùng 1 bộ game).
2. **Mô tả sơ qua (`Creative Brief`):**
   - Chủ thể chính, bối cảnh, loại ảnh (`UI Game Screen` / `Icon & Prop tách nền` / `Character` / `Background` / `Banner`), tâm trạng & ánh sáng, và **có chữ trên ảnh không** (nếu có: ghi nguyên văn chính xác từng từ; nếu không: khóa `NO TEXT`).
3. **Tỉ lệ & Kích thước chuẩn (`Aspect Ratio & Resolution`):**
   - **Tỉ lệ khung hình:** `16:9` (Ngang) | `9:16` (Dọc) | `1:1` (Vuông / Icon) | `4:3` / `3:4` | `20:9` (Mobile dài) | hoặc tỉ lệ tùy chỉnh.
   - **Độ phân giải đầu ra đích (tự động hậu kỳ chuẩn pixel, 0% méo hình):**
     - **HD:** `1280×720` (Ngang) / `720×1280` (Dọc)
     - **Full HD:** `1920×1080` (Ngang) / `1080×1920` (Dọc) *(Recommended)*
     - **2K (QHD):** `2560×1440` / `1440×2560`
     - **4K (UHD):** `3840×2160` / `2160×3840`
     - **Icon / Asset vuông:** `512×512`, `1024×1024`, `2048×2048`
     - **Custom:** Kích thước `W×H` tùy chỉnh theo yêu cầu dự án.
4. **Lưu ý & Ràng buộc đặc biệt (`Style, Constraints & Delivery`):**
   - **Phong cách Art:** Casual 2D / Cartoon / Anime / Dark Fantasy / MMORPG / Sci-Fi Tactical / Realistic 3D / Pixel Art / Flat Vector.
   - **Mục đích tách lớp Unity UI (`Separation-Friendly`):** Có cần chừa khoảng thoáng giữa nút/icon, viền đồng đều, nền sạch hoặc nền chroma `#FF00FF` (cho icon lẻ) để dễ tách vào Unity không?
   - **Số phương án (`Variations`):** Gen `1` ảnh chốt hay `2–3` phương án concept để chọn?
   - **Định dạng & Nơi lưu:** `PNG` (lossless) hay `JPG`, có cần tách nền trong suốt (`RGBA`) không, lưu vào thư mục nào?
   - **Điều cấm (`Negative Constraints`):** Không chữ thừa/sai chính tả, không watermark, không cắt cụt chủ thể/góc bo, không vật thể thừa.

---

## Stage 1 — Studio Prompt Engineering

Expand the user's short brief into a crisp, unambiguous 6-layer prompt before invoking `image-generator` (see [references/prompt-templates.md](./references/prompt-templates.md)):
1. **Format & Composition:** Exact aspect ratio (`16:9` / `9:16` / `1:1`), camera angle, focal hierarchy, safe margins (`>= 5%` breathing room so nothing clips at edges).
2. **Subject & Details:** Exact characters, UI layout zones, props, exact quoted text strings (if any), or explicit `ZERO text, ZERO letters, ZERO numbers` when no text is wanted.
3. **Art Style & Materiality:** Specific rendering style, linework/outline weight (if 2D cartoon/stylized), surface shaders, texture fidelity.
4. **Lighting & Color Palette:** Key/rim lighting direction, color harmony, contrast between foreground subject and background.
5. **Reference Anchoring (when Ref is provided):** Explicitly state what to **preserve** from each Ref (style, palette, proportions, UI frame language) and what to **change** (new screen layout, new pose, new scene).
6. **Separation & Negative Rules:**
   - For **UI Mockups** destined for Unity (`unity-image-to-ui`): crisp uncluttered spacing between controls, unobstructed pill/card edges, clean readable typography, zero glow bleeding across clickable icons.
   - For **Isolated Icons / Props**: centered single subject with generous padding on a pure solid flat background (high-contrast `#FF00FF` magenta or pure black/white depending on subject hue), zero cast drop-shadow on the background.
   - Always forbid: watermarks, garbled text, extra fingers/limbs, cropped edges, low-res JPEG artifacts.

---

## Stage 2 — Generate & Exact-Resolution Post-Processing

1. Invoke the `image-generator` subagent with a task-specific `Role` (e.g. `Key Art Concept Designer`, `Game Icon Artist`, `UI Mockup Designer`), passing all reference image paths if provided.
2. **Exact Pixel Verification & Resize (NEVER leave mismatched dimensions!):**
   - Check the generated image's actual `(W, H)` via Python (`cv2.imread`).
   - If `(W, H)` differs from the user's target resolution (`1280×720`, `1920×1080`, `1080×1920`, `2560×1440`, `3840×2160`, etc.), aspect-preserving **center-crop + `cv2.INTER_LANCZOS4` resize** to exact `(TargetW, TargetH)` with **0% stretching/distortion**, and save to the requested output path (`PNG` or `JPG`).
   - If the user requested **transparent background (`RGBA`)** for an isolated icon/prop, run clean alpha extraction + edge decontamination and verify on Checkerboard / Pure Black / Pure White.

---

## Stage 3 — Autonomous Visual QA Gate (Inspect Before Presenting!)

ALWAYS inspect every generated image via `read_file` before showing it to the user, checking all 6 criteria:
1. **Brief & Ref Fidelity:** Matches requested subject, mood, and reference art style.
2. **Exact Dimensions & Framing:** Verified `(TargetW × TargetH)`, zero aspect distortion, zero accidental edge cropping.
3. **Text & Detail Cleanliness:** Zero misspelled/garbled text (or zero stray text if `No Text` was requested), clean anatomy/geometry.
4. **Separation Readiness (if UI/Icon):** Clean margins, uniform outlines, no messy background bleed.
5. **Sharpness & Artifacts:** Crisp details, zero muddy blur or watermark.
6. **Auto-Retry on Defect:** If ANY check fails → refine the prompt to fix the exact defect and re-generate (up to 2 automatic retries) before presenting the final verified result (or comparison preview artifact when generating 2–3 options).

---

## Bundled References
- [references/prompt-templates.md](./references/prompt-templates.md) — Ready-to-use prompt blueprints for Game UI Mockups, Isolated Icons/Props, Characters, Environments, and Marketing Banners.
