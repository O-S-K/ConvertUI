# Stage 0 — AI UI Mockup Generation & Multi-Screen Style-Lock Guide

When the user asks to **generate AI UI demo/mockup screens first** (e.g., Home, Pause, Win, Lose, Shop) and then convert them into Unity uGUI, follow these rules so the generated art is **cleanly separable, pixel-consistent across screens, and effortless to turn into crisp 9-slice Unity prefabs**.

---

## 1. Target Resolution & Aspect Ratio Lock
- **Always specify exact canvas orientation & target resolution** upfront:
  - Mobile Portrait: `9:16` aspect ratio → resize/save to exact `1080×1920` (`Assets/UI/Screens/<ScreenName>/Reference/<screen>_demo_1080x1920.png`).
  - Landscape / PC: `16:9` aspect ratio → resize/save to exact `1920×1080`.
- **Never generate square 1:1 mockups** for a mobile portrait UI and stretch/crop later — aspect-ratio mismatches distort circular badges, button pill radii, and text spacing.

## 2. Separation-Friendly Prompting Rules (Critical for Clean Sprite Extraction!)
Include these concrete layout constraints in every `image-generator` brief so Stage 1 extraction produces zero overlapping mess:
1. **Clean breathing room around every widget**: Explicitly request crisp gaps between HUD pills, side buttons, modal cards, and bottom nav tabs so no two buttons merge edges.
2. **Uniform warm dark-brown (or dark theme-matched) cartoon outlines**: Request clean, consistent `3px` outer outlines on every gold-framed button, panel, ribbon, and icon — avoid sketchy, broken, or painterly faded outlines.
3. **Unobstructed flat zones for 9-slice pills & inset strips**:
   - Keep dynamic text centered inside pills with generous horizontal padding from the rounded caps (`>= cap_w`) so left/right caps are 100% text-free for zero-seam blanking.
   - Avoid floating sparkles, confetti, or mascot paws overlapping the **edges** of reward inset panels or button rims.
4. **High-contrast background behind popups**: Render modal popups (`Pause`, `Win`, `Lose`) over a softly dimmed, uncluttered sky/gameplay backdrop so popup card outer rims, ribbons, and close buttons separate cleanly.
5. **Bold rounded display typography**: Specify a consistent rounded cartoon display font style (e.g. bold Fredoka / Baloo 2 style, warm cream-to-gold gradient on arched ribbon titles, crisp white with thick dark outline on green/blue/red/orange buttons) so Unity TextMeshPro + ChocDino UIFX matches 1:1.

## 3. Multi-Screen Style-Lock Workflow (`Home` → `Pause` / `Win` / `Lose`)
1. **Generate the anchor screen (`Home`) first** and get user approval (or verify style quality) before generating secondary screens.
2. **Pass the approved `Home` mockup as a visual style reference** to every subsequent `image-generator` call (`Pause`, `Win`, `Lose`, `Shop`, etc.) with explicit reuse instructions:
   - *"Match the EXACT art style, gold bevel frame thickness, warm cream card fill, green/blue/orange/red glossy pill button design, circular blue icon buttons, red X close button, and mascot character design of the reference Home screen."*
   - This maximizes sprite reuse under `Assets/UI/Common/Sprites/` (often 80–90% shared sprites, only 1–2 unique sprites per popup!).

## 4. Clean Background, Separate Glow & Isolated Asset Generation (Hybrid Extraction!)
- **Glow-Free Clean Backgrounds (`bg_<screen>_clean.png`)**:
  - Whenever a hero/map mockup has radial glows, level nodes, or props over a rich illustrated background, generate a **100% clean, UI-free background** using the mockup as reference (*"remove ALL HUD, buttons, level nodes, props, text, and glows while preserving the exact sky, terrain, path, trees, and layout 1:1"*).
  - A `≥ 99%` pixel-aligned clean background unlocks instant **difference-matting (`|ref - bg_clean|`)** for organic props!
- **Isolated Clean Assets on Solid Contrasting Backdrops (`extract-chroma`)**:
  - Whenever a specific widget is **heavily overlapped or shares the exact same color as its background** (e.g., a gold trophy on an orange-gold button, a blank ribbon behind huge arched letters, a mascot overlapping a card, or a complex chest sitting in tall grass):
  - **DO NOT fight fragile color-threshold extraction!** Instead, generate that single asset (or a spaced 2×2 sprite sheet of clean blank elements) via `image-generator` using the approved mockup as style reference on a **flat solid contrasting backdrop** (pure magenta `#FF00FF` for gold/green/blue/brown UI, or solid dark navy `#0A1628` for bright warm/white icons), with *"NO drop shadow on the background, uniform 3px dark-brown cartoon outline, centered with generous padding"*.
  - Extract immediately via `python scripts/polish_sprites.py extract-chroma --src <raw> --out <clean.png>` (auto corner-sampled flood-fill + edge despill + optional 4× SDF outline) for 100% spotless alpha on the very first pass!
