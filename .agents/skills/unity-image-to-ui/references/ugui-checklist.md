# Unity uGUI Visual & Technical Checklist

Use this checklist when converting a reference image to Unity uGUI and reviewing the captured Game View screenshot.

## 1. Canvas & Responsive Layout
- `CanvasScaler`: `ScaleWithScreenSize`, `referenceResolution` matching mockup (`1080x1920` portrait / `1920x1080` landscape), `matchWidthOrHeight = 0.5`.
- `Canvas`: `ScreenSpaceCamera` linked to orthographic `Main Camera` (`planeDistance = 10`).
- `Background` stretched full-bleed (`anchorMin=(0,0)`, `anchorMax=(1,1)`).
- Top HUD anchored to top edge; Bottom Navigation anchored to bottom edge; Side action rails anchored to left/right edges; Hero & CTA anchored to center / bottom-center.
- Set `raycastTarget = false` on decorative images, frames, glows, and labels so only real interactive controls intercept clicks.

## 2. Sprites & 9-Slice
- All UI textures imported as `Sprite (2D and UI)`, `mipmapEnabled = false`, `Uncompressed`, `alphaIsTransparency = true`.
- Measure exact true outer bounds `(L, T, R, B)` and 45° radius `R_actual` directly from Ref before cropping (zero sky/cream padding, zero top-corner white bleed, zero vertical splice seams or leftover icon slivers).
- Reconstruct outer outlines with 4× Euclidean SDF constant-width stroke (`3.0–3.5px` uniform across top, bottom, left, right, 45° corners, V-notches, and curls) + premultiplied-alpha 4×→1× area downsample.
- Capsule pills use `Image.Type.Sliced` with full-cap `spriteBorder` (`left/right >= R_actual + 2`, `top/bottom ≈ h/2` for true capsules) AND `img.pixelsPerUnitMultiplier = sprite.rect.height / targetH` whenever `|targetH - sprite.rect.height| > 0.5px` (BOTH taller AND shorter targets!) so semicircular caps never flatten into vertical straight segments.
- Shared 9-slice popup cards use per-screen `pixelsPerUnitMultiplier = R_sprite / R_target` to match tighter or thicker card frames across screens without duplicating PNGs.
- Never attach ChocDino `DropShadowFilter` / `FillColorFilter` / `FilterHoverStrength` onto clean native `Image`/`Button` sprites (reserve UIFX strictly for stylized `TextMeshProUGUI` labels or explicit `Fx_*` nodes).
- Circular avatars and hero medallions use a soft antialiased `ui_circle_mask.png` + `Mask (showMaskGraphic = false)` nested inside a metallic/styled ring frame so edges are crisp with zero background fringe.

## 3. TextMeshPro (TMP) Readability
- Every text over bright/busy backgrounds (clouds, gradients, glossy buttons) must have a saved SDF material preset with `OUTLINE_ON` enabled.
- Typical outline tuning for `LiberationSans SDF` / bold display fonts:
  - Hero logos / primary CTA: `FaceDilate = 0.12–0.15`, `OutlineWidth = 0.30–0.36`, `UNDERLAY_ON` (`OffsetY = -0.55`).
  - HUD counters & side button labels: `FaceDilate = 0.06`, `OutlineWidth = 0.20–0.28`.
  - Subtle dark-on-cream labels: `FaceDilate = 0.04`, `OutlineWidth = 0.05–0.12`.
- Save each unique style to `Assets/UI/<ScreenName>/Materials/*.mat` and assign `fontSharedMaterial` so Prefabs persist materials cleanly.

## 4. Visual Diff Inspection Criteria
When comparing the Unity Game View screenshot against the reference mockup:
- [ ] Overall vertical/horizontal rhythm & hierarchy match the mockup.
- [ ] No text truncation, overflow, or unreadable text over bright regions.
- [ ] No unintended gaps between circular masks and outer frames.
- [ ] No overlapping HUD pills or clipped side icons.
- [ ] Prefab saved cleanly and `read_console` shows zero script/UI errors.
- [ ] **Idempotent Builder Cleanup**: Always remove previous Canvas instances by iterating `EditorSceneManager.GetActiveScene().GetRootGameObjects()` (NEVER `GameObject.Find()`, which skips inactive popups and spawns duplicates on rebuild!).
