# ChocDino UIFX Integration Recipes (`ChocDino.UIFX`)

When `Assets/ChocDino/UIFX` (and `Assets/ChocDino/UIFX-TMP`) is present in the Unity project, prefer ChocDino UIFX filters over legacy uGUI `Shadow`/`Outline` or overly thick TMP SDF outlines for studio-grade glossy UI polish.

## 1. Detection & Unity 6 Readiness
- Verify `Assets/ChocDino/UIFX/Runtime/ChocDino.UIFX.asmdef` exists (`autoReferenced: true`).
- Verify `Assets/ChocDino/UIFX-TMP/Runtime/ChocDino.UIFX.TMP.asmdef` defines `UIFX_TMPRO` for `com.unity.ugui >= 2.0.0` (Unity 6) and `com.unity.textmeshpro >= 2.1.1`.
- Namespace: `using ChocDino.UIFX;`.

## 2. Crisp Cartoon Text Outlines + Shadows (`FilterStackTextMeshPro`)
TMP SDF materials clip or deform when outline thickness exceeds ~0.35. For bold display labels (`PLAY`, side action labels, level badges), leave the `TextMeshProUGUI` on its clean base font material (no TMP SDF outline) and stack `OutlineFilter` + `DropShadowFilter` via `FilterStackTextMeshPro`:

```csharp
var outline = go.AddComponent<OutlineFilter>();
outline.Method = OutlineMethod.DistanceMap;
outline.Direction = OutlineDirection.Outside;
outline.FillMode = OutlineFillMode.Color; // or Gradient
outline.Color = outlineColor;
outline.Size = 6.0f;       // 3.5-4.5px for small labels, 5.5-7px for big CTAs
outline.Softness = 1.4f;
outline.Strength = 1.0f;

var shadow = go.AddComponent<DropShadowFilter>();
shadow.Mode = DropShadowMode.Default;
shadow.Color = shadowColor;
shadow.Blur = 4f;
shadow.Distance = 5f;
shadow.Angle = 180f;
shadow.Hardness = 1.1f;

var stack = go.AddComponent<FilterStackTextMeshPro>();
stack.Filters = new List<FilterBase> { outline, shadow };
```

## 3. Hero Outer Glow (`DropShadowFilter` in `Glow` Mode)
Use on central medallions, featured rewards, rare badges, or active emblems:

```csharp
var glow = go.AddComponent<DropShadowFilter>();
glow.Mode = DropShadowMode.Glow;
glow.Color = new Color(1f, 0.92f, 0.58f, 0.55f); // warm golden aura
glow.Blur = 24f;
glow.Distance = 0f;
glow.Hardness = 1.1f;
```

## 4. Floating Button / Panel Depth (`DropShadowFilter` in `Default` Mode)
Add subtle floating shadows on primary CTAs, logos, pills, and floating circular buttons so they separate cleanly from busy cloud/sky backdrops:
- `Mode = DropShadowMode.Default`, `Angle = 180f` (cast downward), `Distance = 5–10f`, `Blur = 8–14f`, `Color` tinted to match the backdrop shadow hue at `0.32–0.42` alpha (avoid harsh pure black).

## 5. Interactive Hover / Press Highlight (`FillColorFilter` + `FilterHoverStrength`)
Give glossy buttons instant pointer/selection highlight feedback without swapping sprites or writing custom shaders:

```csharp
var fill = go.AddComponent<FillColorFilter>();
fill.Mode = FillColorMode.Solid;
fill.Color = new Color(1f, 1f, 0.85f, 1f);
fill.BlendMode = FillBlendMode.Screen;
fill.Strength = 0f; // 0 at rest

var hover = go.AddComponent<FilterHoverStrength>();
var hSo = new SerializedObject(hover);
hSo.FindProperty("_filter").objectReferenceValue = fill;
hSo.FindProperty("_minValue").floatValue = 0f;
hSo.FindProperty("_maxValue").floatValue = 0.25f;
hSo.FindProperty("_upSpeed").floatValue = 12f;
hSo.FindProperty("_downSpeed").floatValue = 8f;
hSo.ApplyModifiedPropertiesWithoutUndo();
```

## 6. Reveal / Transition Effects (`DissolveFilter` & `TrailEffect`)
- Use `DissolveFilter` (`Direction = Circle / Diagonal / Vertical`, `EdgeColorMode = Color`, `EdgeEmissive`) for reward claims, locked-to-unlocked state reveals, or popup transitions.
- Use `TrailEffect` / `TrailEffectTMP` on animated flying currency icons (coins/hearts flying to HUD pills) or fast-sliding banners.

## 7. Performance Notes
- Each UIFX filter allocates an offscreen `RenderTexture` when active; keep `Strength = 0` at rest for hover-only filters (`FillColorFilter` returns `FilterOutputResult.Skip` at zero cost when `Strength == 0`).
- Prefer UIFX stacks on focal/hero elements (`PLAY`, medallions, side buttons, logos) and keep simple lightweight TMP SDF materials on high-count repeating list items.
