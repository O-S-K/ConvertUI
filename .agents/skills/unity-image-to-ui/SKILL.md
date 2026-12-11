---
name: unity-image-to-ui
description: >-
  Use this skill when the user asks to generate AI UI demo mockups and/or
  assemble, convert, or rebuild a UI mockup, screenshot, or demo image into
  Unity uGUI (Canvas, Sprites, 9-slice panels, TextMeshPro, LayoutGroups,
  interactive View scripts, and Prefabs) using unityMCP, with autonomous
  4x SDF sprite extraction, automated pixel-lock verification, and self-healing
  fix loops until 100% pass.
---

# Unity Image-to-UI Assembly (`unity-image-to-ui`)

Convert any reference UI mockup/demo image into a clean, 1:1 layered, interactive Unity uGUI screen via `unityMCP` using a **fully autonomous, self-checking & self-healing pipeline**.

> [!IMPORTANT]
> **AUTONOMOUS STAGE-BY-STAGE BLOCKING LOOP CONTRACT — NEVER ADVANCE PAST A FAILED GATE!**
> - Run the **entire pipeline end-to-end autonomously** (only pause after Stage 0 Concept Gen if the user explicitly asks to approve the concept first).
> - **STRICT STAGE-GATED LOOPS (NO SKIPPING AHEAD!):**
>   1. **Stage 1A Loop — Sprite Extraction → Gate 1 (`audit_sprites.py` 12 checks + 2×–4× Split-BG Zoom):**
>      - If **ANY** sprite reports `[FAIL]` OR split-bg zoom reveals a double outline, jagged edge, halo, missing/chewed corner, stray shadow, or shape mismatch vs Draft → **LOOP BACK immediately inside Stage 1A**, fix that sprite, and re-run Gate 1 until **100% PASS (`0 FAILED`)**.
>   2. **Stage 1B Loop — Isolated Icon & Prop Audit (`[Checkerboard | Pure Black #000 | Pure White #FFF]` + Check 12):**
>      - Render every extracted `icon_*`, `item_*`, `prop_*`, `mascot_*` **strictly isolated** (NEVER only composited on the full screen!) on 3 contrasting backgrounds (**Checkerboard, Pure Black `#000000`, Pure White `#FFFFFF`**) and inspect via `read_file`.
>      - If **ANY** isolated icon shows tan/cream drop-shadow crust on Pure Black, jagged teeth on Checkerboard, or low-res JPEG blockiness → **LOOP BACK immediately**, erode inward `1.2–1.5px` past shadow fringe, apply 4× smooth contour + crisp dark outline, export clean **2× HD** PNG, and re-verify on all 3 backgrounds. **NEVER enter Stage 2 (Unity assembly) until Stage 1A + 1B are 100% spotless!**
>   3. **Stage 2 Loop — Unity uGUI Assembly → Gate 2 (`0` duplicates, `0` null refs, `0` redundant Image UIFX, `0` Console errors):**
>      - If **ANY** check fails → **LOOP BACK inside Stage 2**, fix Builder/Scene, recompile & rebuild until **Gate 2 = 0 errors**. **NEVER enter Stage 3 while Gate 2 fails!**
>   4. **Stage 3 Loop — Live Unity Render → Gate 3 (`audit_unity_render.py` + Per-Label `|dx|,|dy|<=5px, |dh|<=2px` + Per-Widget MAE + 4-Panel Ghost/Heatmap + 2×–4× Close-Up Zoom):**
>      - If **ANY** widget, text label, or zoomed edge fails:
>        - Layout / scale / font / PPU issue → **LOOP BACK to Stage 2**, fix Builder, rebuild, re-capture, re-run Gate 3.
>        - Sprite art / edge / overlap hole issue → **LOOP BACK all the way to Stage 1A/1B**, re-extract & pass Gate 1 + Isolated 3-BG Audit, then rebuild Stage 2 and re-verify Gate 3.
>      - Repeat until **ALL GATES PASS 100%** AND zoomed close-ups are spotless before reporting back!

---

## Prerequisites & MCP Setup

1. **Check connected Unity instance**:
   - Read resource `mcpforunity://instances`.
   - If multiple Unity Editors are open, call `set_active_instance` with the exact `Name@hash` of the target project.
   - Read `mcpforunity://editor/state` and confirm `data.advice.ready_for_tools == true` and `data.compilation.is_compiling == false`.
2. **Verify TextMeshPro Essential Resources**:
   - Check `TMPro.TMP_Settings.instance != null` via `execute_code`.
   - If missing, import `Packages/com.unity.ugui/Package Resources/TMP Essential Resources.unitypackage` silently via `AssetDatabase.ImportPackage(pkgPath, false)`.

---

## Stage 0.0 — Mandatory Pre-Flight Intake Gate (ALWAYS ASK BEFORE STARTING A NEW PROJECT OR BATCH!)

Before extracting sprites or writing any Unity Builder for a **new UI project, new screen style, or new batch**, ALWAYS ask the user via `ask_question` (skip ONLY items the user already specified in their prompt!) to lock down the production spec:

1. **Reference Resolution & Orientation (`Tỉ lệ & độ phân giải chuẩn`):**
   - `1920×1080` (Landscape 16:9) | `1080×1920` (Portrait 9:16) | `1080×2400` (Mobile 20:9) | `2560×1440` (2K) | or match exact Ref image size.
2. **Canvas Architecture (`1 Canvas hay nhiều Canvas`):**
   - **Nhiều Canvas độc lập** (1 `Canvas` + 1 `Prefab` riêng cho mỗi màn/popup, có `sortingOrder` riêng cho HUD / Popup / Overlay — *Recommended*) **hay** **1 Canvas chung (`UIRootCanvas`)** (tất cả màn là Panel con bên trong 1 Canvas).
3. **`CanvasScaler` `matchWidthOrHeight` (CHỈ `0` hoặc `1` — CẤM dùng `0.5`!):**
   - **Màn dọc (Portrait):** `matchWidthOrHeight = 0f` (Match Width)
   - **Màn ngang (Landscape):** `matchWidthOrHeight = 1f` (Match Height)
4. **Code Scope (`Chỉ ghép UI hay kèm Logic tương tác`):**
   - **Chỉ ghép UI (Layout + Prefab + View Refs)** | **Full Interactive Logic** (bấm nút, chuyển tab/màn, scroll/filter, state demo).
5. **Gate 3 Ghost / Pixel-Lock Target (`Độ hoàn thiện tối thiểu`):**
   - Mặc định **`>= 95%`** (tuỳ chọn: `>= 93%` nhanh | `>= 95%` tiêu chuẩn *(Recommended)* | `>= 97%` khắt khe).
6. **Production Extras (`Đầu vào mở rộng chuẩn dự án`):**
   - **Output Root Folder:** VD `Assets/UI_<ProjectName>/` (tách biệt từng dự án).
   - **Asset Reuse Policy:** Tái sử dụng tối đa qua `Common/` (`common_registry.json`) hay tách độc lập từng màn.
   - **Typography & Localization:** Tự nhận diện font theo style Ref (Cartoon / Serif / Tech Sans / Mixed) hay dùng bộ font dự án chỉ định (có cần hỗ trợ tiếng Việt / Unicode hay không).
   - **Special Notes / Constraints:** Safe Area cho tai thỏ/notch, danh sách phần tử động bắt buộc tách rời (sao rate, thanh máu, badge, item trong scroll), hoặc quy ước đặt tên riêng của team.

---

## Stage 0 — AI UI Mockup Generation (When No Reference Image Is Provided Yet)

When the user asks to **generate an AI UI demo screen** (or a multi-screen suite such as `Home`, `Pause`, `Win`, `Lose`) before converting to Unity:
1. Generate at exact target aspect ratio (`9:16` → `1080×1920` portrait or `16:9` → `1920×1080` landscape) via `image-generator` and save to `Assets/UI/Screens/<ScreenName>/Reference/<screen>_demo_1080x1920.png`.
2. Enforce **separation-friendly prompting**: clean spacing between controls, uniform crisp cartoon outlines, unobstructed rounded pill caps, high-contrast uncluttered backdrop behind popups, and consistent rounded display typography.
3. For multi-screen suites, generate the anchor screen (`Home`) first, then pass it as the **visual style reference** for every secondary popup (`Pause`, `Win`, `Lose`) so 80–90% of UI widgets share `Assets/UI/Common/Sprites/` cleanly.
4. For hero screens with animated radial glows, generate a separate **glow-free clean background (`bg_demo_clean.png`)** and extract the centered 360° transparent glow (`fx_sunburst_glow.png`). See [references/ai-ui-generation.md](./references/ai-ui-generation.md).

---

## Stage 1 — Registry Check & Precision Sprite Extraction (Auto-Loop Until Gate 1 PASS)

### 1.1 Multi-Screen Functional Folder & Deduplication Check (ALWAYS FIRST!)
Organize UI art by **function (`Assets/UI/Common/`)** vs **screen-unique (`Assets/UI/Screens/<ScreenName>/`)** so shared widgets are never duplicated across screens:
```text
Assets/UI/
├── Common/                      # Shared UI Kit (0 duplicates across screens!)
│   ├── common_registry.json     # Manifest of all shared sprites, 9-slice borders & used_by screens
│   ├── Fonts/                   # Primary & fallback TMP_FontAsset SDFs + source TTFs
│   ├── Materials/               # Shared TMP SDF material presets
│   ├── Scripts/                 # Shared UI utilities (e.g. TMP_ArchedText.cs)
│   ├── Editor/                  # Shared / multi-screen builders
│   └── Sprites/
│       ├── Buttons/             # btn_pill_*, btn_close_*, btn_circle_*, btn_plus_*...
│       ├── Panels/              # panel_popup_*, panel_reward_*, panel_hud_*, ribbon_*...
│       ├── Icons/               # icon_coin, icon_heart, icon_home, icon_star_*, icon_music...
│       └── FX/                  # fx_sunburst_glow, badge_red_dot...
└── Screens/<ScreenName>/
    ├── Reference/               # Target-resolution demo image (<screen>_demo_1080x1920.png)
    ├── Sprites/                 # ONLY art unique to this screen (e.g. bg_demo_clean, mascot_fox_win)
    ├── Scripts/                 # Runtime <ScreenName>View.cs (exposes serialized primaryFont ref)
    ├── Editor/                  # Reproducible <ScreenName>Builder.cs
    └── Prefabs/                 # Saved <ScreenName>Canvas.prefab
```
- Before extracting any sprite, read `Assets/UI/Common/common_registry.json` and classify every mockup element into `[REUSED]`, `[PROMOTED]` (move via `AssetDatabase.MoveAsset` to preserve `.meta` GUIDs!), `[SHARED]` (color/state variant in `Common/Sprites/<Function>/`), or `[UNIQUE]` (`Screens/<ScreenName>/Sprites/`). See [references/multiscreen-architecture.md](./references/multiscreen-architecture.md).

- **Mandatory Pre-Flight Zone-by-Zone Inventory & Zero-Shortcut Gate (BEFORE Extracting or Writing C#):**
  1. Scan ALL 5 zones of the Ref (**Top Bar → Left Panel → Center → Right Panel → Bottom Bar**) and list EVERY visible structural & art element: modal header bands & divider lines, inner sub-frames, currency pills, title bars, category tabs, dashed dividers, scrollbars, unselected vs selected card styles, and **EVERY distinct item/skin variant** (e.g. all 7 weapon skins — **NEVER substitute a placeholder sprite** for a visible Ref item!).
  2. **NEVER skip `audit_sprites.py`** on any newly extracted sprite folder — even when moving fast on a new style, 100% of sprites MUST pass Gate 1 (`0 FAILED`) + Stage 1B 3-BG visual check before writing Unity C# or reporting to the user!

### 1.2 Precision Extraction Decision Tree (Hybrid Auto-Fit + Isolated AI Asset Gen)
NEVER eyeball coordinates `(cx, cy, R, L, T)` by hand and NEVER fight heavily overlapped / same-color elements with fragile HSV thresholds! Choose the exact right extraction path per sprite using [scripts/polish_sprites.py](./scripts/polish_sprites.py):

1. **Unobstructed Geometric Circles, Pills & Panels → Mandatory Auto-Fit Rim Solver FIRST (`auto-fit-circle` / `auto-fit-pill`)**:
   - ALWAYS run `python polish_sprites.py auto-fit-circle` (Huber-IRLS 72-ray radial solver, ignores occluded rays, converges to `< 0.5px` error) or `auto-fit-pill` (contiguous outward background-entry scan + 45° corner radius solver) BEFORE cutting or applying any 4× SDF outline!
   - **Why:** Even a `3–5px` eyeballing offset causes **double outlines (`2 viền`)**, **bottom sky gaps**, or **top-corner white bleed strips**.
   - **Zero-Seam Blank Center Extraction (`extract-pill`)**: Enforce `cap_w >= ceil(R_actual) + 2` strictly clear of text/badges/coins, smoothly ramp left/right strip tones across the middle, and apply 1 single-layer **4× Euclidean SDF uniform outline (`3.0–3.5px`)** via premultiplied-alpha 4×→1× area downsample.
2. **Organic Props on Clean Inpainted Background (`bg_*_clean.png` ≥ 99% aligned) → Diff-Matte + 4× SDF**:
   - Compute `|ref - bg_clean|` to isolate the prop cleanly, explicitly exclude surrounding grass/shadow hues, close small gaps, and polish with 4× Euclidean SDF uniform outline (`3.0px`).
3. **Direct Real-Art Extraction FIRST, Zero Occlusion Bites ("Tách Không Cắt Khuyết"), & Measure Exact Outline Width**:
   - **Rule of Fidelity (NEVER substitute or "gen sai ảnh"):** Whenever an icon, avatar, or badge in the user's screenshot/Ref is visible (even if 5–20% of an edge touches overlapping text), ALWAYS extract the **REAL pixel art directly from the Ref** via flood-fill diff-matte + 4× smooth AA! Never replace real user-provided icons with generic flat geometric primitives or AI-regenerated lookalikes!
   - **Zero Occlusion Bites / Complete Closed Silhouette ("Tách KHÔNG cắt khuyết"):** When an overlapping text label or badge (`+100`, `+25`, `12`, `6`, etc.) sits over the edge of a round coin, crystal gem, bottle, or basket, **NEVER leave a concave bite, flat chord, or notch ("khuyết")** on the extracted sprite! Always reconstruct the complete, unbroken natural silhouette BEFORE stroking the outline:
     - For round/elliptical objects (coins, medallions, wheels, circular frames): fit `cv2.fitEllipse()` to the unoccluded 65–75% arc, unite + convex-hull the closed shape, and patch the occluded arc using 180°-rotated/mirrored real pixels from the unoccluded side (plus clean pure-interior TELEA inpaint) so zero text pixels or notches survive!
     - For convex crystals/gems/badges: close the occluded notch via `cv2.convexHull()` on the clean interior mask + directional/TELEA inpaint from neighboring facets, then re-stroke cleanly.
   - **Measure Real Outline Width (`outline_px`) & Color Per Element (NEVER Double-Stroke!):** Never hardcode `3.0px` OR one single stroke width across the whole screen! Measure the actual outline width & hue (e.g. `#0e1124` navy-black vs `#101014` pure black) **per element class** (e.g. wheel `6.0–6.8px` vs compact pack pill `2.8px` vs mini-wheel icon `3.2px`). When extracting an already-outlined icon, **NEVER slap a new SDF stroke on top of the existing dark border** (which creates a thick, uneven double-border smudge!) — always strip/erode past the old border first, then draw **ONE single clean uniform SDF outline**.
   - **Canonical `0°` Un-Rotation for Rotated Icons:** When extracting an icon from a rotated UI container (e.g., a wedge at `-257°` or `-308°` on a spin wheel), ALWAYS **un-rotate the sprite back to canonical `0°` upright space** before saving (`preserveAspect = true` on `Image`). Otherwise Unity rotates it a second time and produces a double-rotated icon!
   - **Strict Variant Reuse Gate (2D vs 3D / Perspective Variants):** Before reusing a sprite across two places on the same screen or across screens, verify they are visually identical (`per-widget MAE < 18`). Never reuse a **flat 2D icon** (e.g. button badge) in place of a **3D tilted/perspective variant** (e.g. prize token inside a wheel) — extract each distinct variant as its own sprite (`icon_mini_wheel.png` vs `icon_mini_wheel_3d.png`).
   - **Clean Parent Container & Stateful Icon Separation ("Đã tách con thì cha PHẢI sạch bóng"):**
     - Whenever child widgets (buttons, pills, badges, currency bars) are extracted as separate Unity GameObjects, ALWAYS **completely blank/clean them out of the parent container sprite** (e.g. `bar_top_backdrop.png` must be a 100% empty container with ZERO baked-in child pills underneath!).
     - Any **stateful or repeatable UI indicator** (rating stars `1..5`, hearts/lives, lock badges, notification dots, toggle knobs) MUST NEVER be left baked onto its background card — always blank them from the card, extract a standalone sprite (`icon_star_white.png`), and instantiate individual child `Image`s wired to the runtime View script (`SetRating(int)`).
   - **HARD GATE 1C — ZERO Baked-UI Background ("CẤM 100% bê nguyên ảnh Demo làm `bg_*.png`!"):**
     - **NEVER** copy the raw reference image directly as `bg_<screen>.png` and slap partial Unity overlays on top — that creates fake `99–100%` Gate 3 scores while leaving baked logos, HUD numbers, leaderboards, speedometers, tabs, cards, and prompts permanently stuck on the background!
     - **EVERY** UI cluster on EVERY screen — including **Game Logos (`logo_*.png`)**, **Ingame HUDs** (leaderboard, race timer, distance banner, minimap, speedometer/tachometer dial + dynamic speed/gear text, health/damage arc, NOS/ability icons, heat/alert bar), **Top/Bottom Bars**, **Stat Cards**, **Modals**, and **ScrollRect Cards** — MUST be:
       1. **Extracted as standalone sprites/GameObjects** (with dynamic numbers/text replaced by live `TMP_Text`, and EVERY `ScrollRect.content` populated with real child item cards — NEVER an empty `ScrollRect`!).
       2. **Completely cleaned/inpainted out of `bg_<screen>.png`** so that turning off all UI layers leaves a **100% pure, UI-free background**!
     - **Mandatory Gate 1C Proof:** Before entering Stage 2, ALWAYS inspect a **`BG-ONLY` contact sheet** of all cleaned `bg_*.png` files via `read_file` AND verify `MAE(bg_screen, ref_screen) > 3.0` on every screen that contains UI (reject any screen where `bg == ref`!).
   - **Un-Outlined 3D Props / Weapons on Dark/Gradient Cards (NEVER 1× Binary Threshold!):**
     - When extracting un-outlined 3D renders (FPS guns, metallic gear, bows with hollow strings) from low-res/JPEG cards, **NEVER use a 1× hard binary threshold (`diff > thr`)** — it creates severe staircase jaggies ("răng cưa toe toét") along thin diagonal barrels!
     - Always: (1) upscale 2×–4× + bilateral denoise to kill JPEG ringing, (2) compute a **continuous soft alpha matte** + smooth SDF contour (`sigma=2.2–3.4` at 2×) preserving interior holes (`RETR_CCOMP` — never `RETR_EXTERNAL` fill on hollow bows/trigger guards!), (3) **decontaminate background color** along semi-transparent edge pixels, and (4) **NEVER skip `audit_sprites.py`** (must pass `jaggy_p85 <= 0.65` on 100% of extracted sprites before touching Unity!).
   - **Preserve Organic / Painterly / Torn-Ink Panel Edges:** Never replace a textured, torn-ink, grunge, or brush-stroked AAA panel border (e.g. Dark Fantasy torn parchment/ink bottom edge + sketch lines) with a flat solid `Image` rectangle! Always extract the real edge luminance/alpha matte directly from the Ref into a clean panel sprite (`panel_*_ink.png`).
   - **Unclipped `ScrollRect` Item Integrity ("Item trong Scroll KHÔNG được cắt cụt!"):** Whenever a Ref shows a scrollable list/grid (`ScrollRect` — e.g. MMO inventory, Weapon Shop sidebar) whose bottom/side row is visually clipped by the viewport edge, **NEVER bake that viewport clip into the extracted item PNG!** Every item inside a `ScrollRect` MUST be a **100% complete, unclipped sprite** (extracted from an unclipped copy, healed/reconstructed in full, or generated whole), and placed inside a real Unity `ScrollRect` + `RectMask2D` `Viewport`. That way it matches the Ref 1:1 at default scroll position AND reveals 100% intact items when the player scrolls!
   - **Items Inside Radial-Glow Rarity Slots (`GrabCut` + Sobel / Chromatic Separation — NEVER Corner-Color Subtract or Clip Prongs!):** When extracting RPG/MMO gear or inventory items sitting inside glowing rarity frames (Mythic red, Legendary gold, Epic purple, Rare blue), **NEVER use flat corner-color subtraction (`|pixel - corner_median|`)** — it leaves a colored radial-glow puddle around the item AND creates 90° rectangular corner notches when stripping `+15`/`x99` badges! Instead: (1) pre-inpaint `+15`/`x99`/lock text pixels first, (2) for compact items use Sobel-initialized `cv2.grabCut`, and for **intricate weapons with thin dark shafts or curved metallic prongs on warm amber/orange glow** (e.g. trident staffs), separate champagne-gold metal (`B > 46`, low-moderate `S`) + hugging dark ink outline + diagonal dark shaft from saturated warm orange glow (`B < 45`, high `S`), retaining ALL meaningful components (`area >= 120`, never dropping a disconnected prong!), and (3) visually verify **1:1 side-by-side against the Ref crop** on Checkerboard & Pure Black before touching Unity!
   - **Zero Procedural-Primitive Substitution ("CẤM tự vẽ hình tròn/chữ nhật/khung thay thế khi Ref đã có art thật!"):** NEVER replace ornate buttons (e.g. angled-diamond MMO `AUTO EQUIP`/`ENHANCE`), **ornate Gothic/beveled rarity or selected frames** (`slot_selected_gold.png` with corner filigree & mid-edge V-notches), crests (`CP` shield), faceted socket gems, or small HUD micro-icons (stat icons `ATK/DEF/HP/CRIT`, bag icon, chat icon, green `▲` arrows) with flat Python `cv2.circle` or plain rounded-rectangle primitives when the real art exists right in the Ref! Always extract the **REAL ornate frame directly from the Ref** (keeping 100% of its real filigree bezel + outer glow, cleaning only the inner core with its real sampled radial gradient, and mirroring a clean corner if an overlapping shaft stub touches one corner).
   - **Mandatory Micro-Element Completeness Gate (`Extracted == Placed`, 0 Missing!):** Before Gate 2, explicitly count EVERY micro-icon in the Ref (stat icons, currency icons, crests, bag icon, chat icon, socket gems, up-arrows, corner filigree, scrollbars) and verify 100% are extracted and placed in Unity — if even 1 micro-icon is missing, Gate 2 BLOCKS!
   - **Isolated AI Gen (`extract-chroma` on `#FF00FF`)**: Reserve strictly for elements that are **heavily buried (>40% occluded)** on a textured/same-color gradient in the Ref.
4. **Curved Ribbons & Small Outlined White Icons (`< 120px`)**:
   - Use `polish_sprites.py polish-ribbon --close-curl-slits` (4× Euclidean SDF constant-width `3.2–3.3px` outline across top arch, V-notches, curls, underside) and `polish-icon` (4× `RETR_CCOMP` contour smooth + Euclidean SDF stroke).
5. **Measure Exact Text & Sprite Coordinates**: Run `cv2.matchTemplate` for extracted sprites AND measure exact pixel bounding boxes `(x0, y0, x1, y1, w, h, cx, cy)` and cap heights of EVERY text label directly from the demo PNG into a `labels.json` manifest before writing C#.

### 1.3 HARD GATE 1 — Automated Sprite QA Loop (12 Checks + Isolated Checker/Black/White Zoom)
Run the bundled 12-check auditor on every newly extracted sprite folder/file:
```bash
python "<skill_dir>/scripts/audit_sprites.py" <sprite_paths_or_dirs...> --qa-sheet "<artifact_dir>/<screen>_gate1_sprites_1to1.png"
```
1. Inspect exit code AND stdout. If **ANY sprite reports `[FAIL]`** (opaque corners, asymmetric rim, stray specks, pale cream halo, low AA, jagged contour, shaved 45° corner, **Check 9 uneven outline**, **Check 10 top-corner white bleed / vertical splice seam**, **Check 11 double-outline `Dark→Bright→Dark`**, or **Check 12 isolated black-bg tan/cream fringe crust**), **fix the extraction script and re-run immediately**.
2. **Mandatory Isolated Icon Audit (`[Checkerboard | Pure Black #000000 | Pure White #FFFFFF]`)**: NEVER judge icons only when composited on the full screen (where warm tan/cream backgrounds hide tan drop-shadow crust and jagged teeth!). Always render every extracted `icon_*` / `item_*` / `prop_*` isolated at **2×–3× zoom on Checkerboard, Pure Black, and Pure White** and inspect via `read_file`:
   - Verify **complete, unbroken silhouettes (ZERO occlusion bites, flat chords, or missing notches)** where overlapping text/badges used to touch the icon!
   - Erode inward `1.2–1.5px` past shadow fringe, apply 4× smooth contour + crisp dark outline matching Ref `outline_px`, and export clean **2× HD** PNGs until spotless on all 3 isolated backgrounds!

---

## Stage 2 — Clean 1:1 Unity uGUI Assembly & Self-Healing Verification (Auto-Loop Until Gates 2 & 3 PASS)

### 2.1 Builder & Component Rules
- **Idempotent Scene Cleanup (ZERO Duplicates)**: Always destroy ALL previous root objects matching the Canvas name by iterating `EditorSceneManager.GetActiveScene().GetRootGameObjects()` — **NEVER** use `GameObject.Find()`, which skips inactive popups and spawns duplicates on rebuild!
- **Sprite Importers & True-Curvature 9-Slice Scaling (`pixelsPerUnitMultiplier`)**:
  - `Sprite (Single)`, `mipmapEnabled = false`, `Uncompressed`, `alphaIsTransparency = true`.
  - **Full-Cap 9-Slice Borders for Pills**: Set `spriteBorder` so the curved caps are NEVER sliced through the middle (`left = right = ceil(R_actual) + 2`, `top = bottom = floor(h / 2)` for true capsules so `top + bottom ≈ h - 1`, leaving ONLY the straight horizontal center stretchable!).
  - **Bidirectional Pill PPU Rule (`taller OR shorter`)**: Whenever reusing a 9-slice pill on ANY target height different from its native sprite height (`Mathf.Abs(targetH - sprite.rect.height) > 0.5f` — **BOTH taller AND shorter targets!**), ALWAYS set `img.pixelsPerUnitMultiplier = sprite.rect.height / targetH;`. Without this on taller targets (`targetH > spriteH`), Unity inserts a flat vertical segment into the semicircle and flattens the pill curvature!
  - **Per-Screen Card Corner/Rim Tuning**: When reusing a shared 9-slice card (`panel_popup_cream.png`) across screens whose ref mockups have tighter or thicker frames, set `card.pixelsPerUnitMultiplier = R_sprite / R_target` per screen (e.g., `0.96f` thick frame, `1.0f` default, `1.24f` tighter corner & sleeker frame) to match each screen's corner radius and bezel weight 1:1 without duplicating textures!
- **Keep Clean UI Images Native (NO Redundant Image UIFX!)**:
  - **Do NOT attach `DropShadowFilter`, `FillColorFilter`, or `FilterHoverStrength` onto clean Button / Card / Ribbon / Icon `Image`s.** Offscreen RenderTexture filters soften crisp 9-slice edges and waste GPU fill-rate when the extracted sprite art already has clean borders/bevels.
  - Reserve ChocDino UIFX (`FilterStackTextMeshPro` + `OutlineFilter` + `DropShadowFilter`) strictly for **stylized dynamic `TextMeshProUGUI` labels** that require thick cartoon outlines, or explicit FX nodes (`Fx_*`) when requested. See [references/uifx-recipes.md](./references/uifx-recipes.md).
- **Canvas, Camera & URP**:
  - `RenderMode.ScreenSpaceCamera` on orthographic `Main Camera` (`planeDistance = 9–10`), `CanvasScaler` `ScaleWithScreenSize` matching Stage 0.0 `Reference Resolution`.
  - **`matchWidthOrHeight` STRICT RULE (ONLY `0f` or `1f` — NEVER `0.5f`!):**
    - **Portrait (Màn dọc, `W < H`):** `sc.matchWidthOrHeight = 0f;` (Match Width)
    - **Landscape (Màn ngang, `W > H`):** `sc.matchWidthOrHeight = 1f;` (Match Height)
  - Respect Stage 0.0 **Canvas Architecture** (`1 Canvas chung` vs `Nhiều Canvas tách riêng`) and **Code Scope** (`Chỉ ghép UI` vs `Full Interactive Logic`).
  - Set `UniversalAdditionalCameraData.renderPostProcessing = false` on the UI Camera so URP ACES Tonemapping never desaturates sRGB UI sprites.
- **Style-Matched Font Family Gate (NEVER Put Cartoon `Fredoka` on Dark Fantasy, MMO, or Tactical FPS!):**
  - Before writing any Builder C#, classify the Ref's typography style and use/generate the **matching `TMP_FontAsset` SDF** in `Assets/UI/Common/Fonts/`:
    - **Cartoon / Cozy / Puzzle / Roblox:** Rounded Display (`Fredoka-Bold SDF`, `Fredoka-Medium SDF`, `Baloo2-ExtraBold SDF`)
    - **Dark Fantasy / MMORPG / Medieval:** Classic Serif (`Palatino-Bold SDF`, `Palatino-Regular SDF` / `Georgia` / `Cinzel` — import `.ttf` & build `TMP_FontAsset.CreateFontAsset()` in Unity if missing!)
    - **Tactical FPS / Sci-Fi / Mecha:** Sharp Condensed Tech Sans (`Bahnschrift SDF` / `Barlow Condensed` / `Segoe UI Bold`)
    - **AAA Racing / Arcade Sports (e.g. NFS Heat):** Heavy Condensed Display (`Impact SDF` with `FontStyles.Italic`) for headlines, big buttons, and HUD speed/position numerals + Clean Condensed Sans (`Bahnschrift SDF`) for subtitles, prompts, and small labels!
    - **Anime / Modern / Rhythm:** Clean Geometric Sans (`Segoe UI` / `Montserrat` / `Poppins`)
  - **Pixel-Measured Typography Gate (NEVER Eyeball Coordinates or Sizes for `>= 97%`!):** Before writing C#, measure the exact pixel bounding box `(x0, y0, x1, y1, w, h, cx, cy)` and `capHeight` of EVERY headline, nav tab, button label, and HUD number directly from the Ref PNG via OpenCV (`np.where`), compute `fontSize ≈ capHeight / 0.72`, and place every `TMP_Text` at its exact measured `(cx, cy)` — never guess positions by eye!
  - **Mixed-Typography Rule (Fantasy / AAA / MMO UIs):** Never apply a single Serif font across every text element on a Fantasy/MMO screen! Always split typography into two roles: **Classic Serif** (`Palatino-Bold/Regular SDF`) for **Titles, Navigation Tabs, Hero Names, and Item Names**, and **Clean Sans** (`SegoeUI-Bold SDF`) for **Numeric HUD Counters (`1,248,500`, `482,910`, `48/80`), Stack Counts (`x99`, `+15`), Stat Readouts, and Chat Tickers**.
  - **Active Tab Padding & Soft Gradient Glow Rule:** Never draw an active tab highlight as a tight flat solid rectangle narrower than its text or with an underline floating above the divider! Always use a soft bottom-to-top gradient glow sprite (`tab_active_glow.png`) whose width is `>= textWidth + 44px` and whose bottom underline sits **100% flush** on the horizontal divider hairline.
  - **Real Wired `Scrollbar` Component + Rounded Capsule Handle:** Whenever a screen has a `ScrollRect` with a visible scrollbar, NEVER build dead static square rectangles (`ScrollTrack`/`ScrollHandle`)! Always build a real Unity `Scrollbar` (`Direction.BottomToTop`) using a 9-sliced rounded capsule sprite (`scrollbar_capsule.png`) wired directly to `ScrollRect.verticalScrollbar` (`ScrollbarVisibility.Permanent`), AND always wrap currency bars / chat tickers in their subtle rounded-border pills (`pill_*_currency.png`, `bar_chat_rounded.png`) instead of bare floating text or flat unbordered boxes.
  - Expose `[SerializeField] private TMP_FontAsset primaryFont` on `<ScreenName>View.cs`.
  - **NEVER set `tmp.fontStyle = FontStyles.Bold` on an already-Bold SDF font** (`Fredoka-Bold`, `Palatino-Bold`, `Baloo2-ExtraBold`) — double-bolding bloats every glyph horizontally and ruins font fidelity against the draft! Always use `FontStyles.Normal` and select the matching TTF weight (`Bold` vs `Regular/Medium`).
  - Place every text at its exact measured demo `(x0, cx, cy, w, h)` using **`TextAlignmentOptions.Midline`** (or `MidlineLeft` for left-aligned stat columns), `fontSize ≈ capHeight / 0.68`, and fine-tuned `characterSpacing`.
  - For curved ribbon titles (`PAUSED`, `VICTORY!`, `LEVEL FAILED`, `INFO`), attach `[ExecuteAlways]` `TMP_ArchedText` (`Assets/UI/Common/Scripts/TMP_ArchedText.cs`) so dynamic TMP letters curve along the exact ribbon arch in both Edit Mode and Play Mode.
- **Modular Ribbon Headers**: Always parent arched ribbon titles (`Title_Paused`, `Title_Victory`, `Title_Failed`) inside their standalone `Header_Ribbon*` GameObject so moving/animating/scaling the ribbon moves its title cleanly as one modular unit.
- **Semantic Layers & Prefab**: Organize `Layer_00_*` .. `Layer_05_*` + disabled `Layer_99_ReferenceOverlay`, wire runtime `<ScreenName>View.cs`, save `<ScreenName>Canvas.prefab`, and save the active scene.

### 2.2 HARD GATE 2 — Unity Scene, Prefab & Console Hygiene Audit
Immediately after `refresh_unity` + running the Builder, run a C# verification snippet via `execute_code` + `read_console(action="get", types=["error"])` confirming ALL 4 checks:
1. **Zero duplicate root Canvases** in the active Scene (checking both active AND inactive root objects).
2. **Zero null `Image.sprite`** (excluding intentional solid-color overlays like `Bg_DimOverlay`) and **zero null `TMP_Text.font`** inside every saved Prefab.
3. **Zero redundant `DropShadowFilter` / `FillColorFilter`** on plain `Image`/`Button` objects (allowed only on `TMP_Text` or `Fx_*`).
4. **Zero C# compile or runtime errors** in Unity Console.

If ANY check fails → fix the builder/scene and re-run Gate 2 automatically!

### 2.3 HARD GATE 3 — Automated Pixel-Lock Render Audit Loop (Default Target `>= 95%` Similarity/Ghost)
1. Capture synchronous full-res Game View screenshot via `manage_camera(action="screenshot", camera="Main Camera", include_image=true, max_resolution=1920, screenshot_file_name="<screen>_verify.png")` (or `Camera.main` `RenderTexture(RefW, RefH)` when Game View aspect differs).
2. Run the bundled render & text auditor (passing `--min-similarity <target>` from Stage 0.0, **default `95.0`**):
```bash
python "<skill_dir>/scripts/audit_unity_render.py" \
  --demo "<ref_1080x1920.png>" \
  --unity "<unity_capture.png>" \
  --roi "<x0,y0,x1,y1>" \
  --labels-json "<labels.json>" \
  --out-sheet "<artifact_dir>/<screen>_gate3_4panel.png"
```
3. **Mandatory Per-Label, Per-Widget & UI-Zone-Only Audit (NEVER trust Global Full-Screen Similarity alone!):**
   - **ANTI-INFLATION RULE:** Global full-screen similarity (`99.1%`) on a screen with 90%+ clean background (e.g. gradient/splash/HUD screens) **HIDES severe text/button alignment errors** because 90% background pixels have `MAE = 0`!
   - Always compute **`UI-Zone-Only Similarity`** (strictly on pixels where `|Ref - CleanBG| > 10` — excluding empty background!) AND **per-label bounding box deltas** (`|dx|, |dy| <= 2px`, `|dw| <= 6px`, `|dh| <= 2px`) AND visually verify **zoomed 50% Ghost Overlays** on every text/button cluster via `read_file`! If ANY text shows double-vision ghosting → **FAIL Gate 3 immediately**, fix exact `(cx, cy, fontSize, localScale.x)`, rebuild, and re-verify!
   - **Full-Screen + Per-Cluster 50% Ghost Overlay (`Wheel + Side Packs + HUD`)**: Never crop Gate 3 to only the central widget! Always generate a **full-UI 50% Ghost Silhouette Overlay** covering EVERY active cluster (center + side panels + corner badges) AND 2× close-up overlays of small clusters (e.g. price rows + currency icons like Robux) so missing micro-icons, rotation mismatches, or 9-slice seams are caught immediately before presenting to the user!
   - Inspect stdout AND view `<screen>_gate3_4panel.png` (`Unity Live | 50% Ghost Overlay | Amplified Diff Heatmap | Demo Ref`) via `read_file`:
     - If `exit code != 0` OR ANY individual widget/label shows ghosting, wrong font weight, or shifted edges → **fix the exact sprite, font weight, `fontSize`, `characterSpacing`, or `(cx, cy)`, rebuild, re-capture, and re-run Gate 3 automatically!**
     - Repeat until **Gate 1, Gate 2, and Gate 3 ALL PASS** with zero defects, save scene, update `common_registry.json`, and THEN present the final verified result to the user!

---

## Bundled Scripts & Reference Guides
- [scripts/polish_sprites.py](./scripts/polish_sprites.py) — reusable 4× Euclidean SDF precision sprite toolkit (`extract-pill`, `polish-shape`, `polish-ribbon`, `polish-icon`) ensuring zero-seam blanking and constant-width `3.0–3.5px` outlines.
- [scripts/audit_sprites.py](./scripts/audit_sprites.py) — automated 10-check Stage-1 sprite auditor (rims, 45° corners, AA, jagginess, **Check 9 outline uniformity**, **Check 10 top-corner pale bleed & vertical splice seams**) + 1:1 split-bg QA generator.
- [scripts/audit_unity_render.py](./scripts/audit_unity_render.py) — automated Stage-2 Unity vs Demo similarity, edge recall, per-label text delta auditor + 4-panel Ghost/Heatmap generator.
- [references/ai-ui-generation.md](./references/ai-ui-generation.md) — Stage 0 AI UI mockup generation, separation-friendly prompting, multi-screen style-locking, and clean glow-free background workflow.
- [references/multiscreen-architecture.md](./references/multiscreen-architecture.md) — functional folder tree (`Common/` vs `Screens/`), deduplication & GUID-preserving promotion policy, `common_registry.json`, and 9-slice pill scaling.
- [references/ugui-checklist.md](./references/ugui-checklist.md) — detailed visual QA, 4× SDF outline, bidirectional 9-slice PPU, idempotent cleanup, and TMP tuning criteria.
- [references/uifx-recipes.md](./references/uifx-recipes.md) — ChocDino UIFX component recipes (GPU outlines on TMP & explicit FX nodes only).
