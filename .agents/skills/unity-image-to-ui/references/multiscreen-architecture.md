# Multi-Screen UI Folder Architecture & Asset Deduplication Rules

When converting **multiple screens** (e.g., `Home`, `Pause`, `Win`, `Lose`, `Shop`, `Settings`, `DailyReward`) for the same game, never silo every screen into isolated folders with duplicate buttons, panels, coins, or fonts. Use a strict **2-tier functional architecture** (`Assets/UI/Common/` + `Assets/UI/Screens/<ScreenName>/`) backed by a lightweight `common_registry.json`.

---

## 1. Functional Folder Structure

```text
Assets/UI/
├── Common/                              # Shared UI Kit (0 duplicates across all screens!)
│   ├── common_registry.json             # Registry of shared sprites, 9-slice borders & used_by screens
│   ├── Fonts/                           # Primary & fallback TMP_FontAsset SDFs + source TTFs
│   ├── Materials/                       # Reusable TMP SDF material presets
│   ├── Editor/                          # Multi-screen builders & sprite setup utilities
│   └── Sprites/                         # Split strictly by UI FUNCTION (NOT by screen!)
│       ├── Buttons/                     # btn_pill_green/blue/orange/red, btn_close_red, btn_circle_blue, btn_plus_green...
│       ├── Panels/                      # panel_popup_cream, panel_reward_inset, panel_hud_pill, ribbon_blue/gold/red...
│       ├── Icons/                       # icon_coin, icon_heart, icon_heart_broken, icon_home, icon_star_gold, icon_music...
│       └── FX/                          # fx_sunburst_glow, badge_red_dot, fx_sparkle...
│
└── Screens/                             # Screen-specific Prefabs, Scripts & UNIQUE art only
    ├── PuzzleHome/
    │   ├── Reference/                   # 1080x1920 mockup (Editor-only / excluded from build)
    │   ├── Sprites/                     # ONLY sprites unique to Home (bg_demo_clean, hero_medallion, nav_dock, feature badges)
    │   ├── Scripts/                     # PuzzleHomeView.cs
    │   ├── Editor/                      # PuzzleHomeBuilder.cs
    │   └── Prefabs/                     # PuzzleHomeCanvas.prefab
    ├── PopupPause/                      # 0 unique sprites! 100% reused from Assets/UI/Common/
    │   ├── Reference/
    │   ├── Scripts/                     # PopupPauseView.cs
    │   ├── Editor/
    │   └── Prefabs/                     # PopupPauseCanvas.prefab
    ├── PopupWin/                        # Only 1 unique sprite: mascot_fox_win.png
    │   ├── Reference/
    │   ├── Sprites/
    │   ├── Scripts/                     # PopupWinView.cs
    │   └── Prefabs/                     # PopupWinCanvas.prefab
    └── PopupLose/                       # Only 1 unique sprite: mascot_fox_lose.png
        ├── Reference/
        ├── Sprites/
        ├── Scripts/                     # PopupLoseView.cs
        └── Prefabs/                     # PopupLoseCanvas.prefab
```

---

## 2. Deduplication & Promotion Decision Matrix

Before extracting a single pixel from a new screen's mockup, read `Assets/UI/Common/common_registry.json` and classify every element in the mockup into one of 4 buckets:

| Case | Situation in New Mockup | Action | Tag |
|---|---|---|---|
| **1. Exact Match in `Common/`** | Element already exists in `Assets/UI/Common/Sprites/` (e.g., `btn_pill_green`, `icon_coin`, `icon_home`, `fx_sunburst_glow`, `panel_popup_cream`, `btn_close_red`, `Fredoka-Bold SDF`) | **DO NOT re-extract.** Point the new screen directly to the existing `Common/` asset and append `<ScreenName>` to `used_by` in `common_registry.json`. | `[REUSED]` |
| **2. Match Found Inside Another Screen** | Element was originally extracted inside `Screens/<OldScreen>/Sprites/` and is now needed by a 2nd screen | **PROMOTE to `Common/`** using `AssetDatabase.MoveAsset(oldPath, newPath)` (NEVER copy/delete via OS shell!) so Unity keeps the exact `.meta` GUID and `<OldScreen>.prefab` auto-updates with 0 missing references. Register in `common_registry.json`. | `[PROMOTED]` |
| **3. Color / State Variant of a Common Widget** | Same functional family as a common widget but new color or state (e.g., `btn_pill_blue`, `btn_pill_orange`, `btn_pill_red`, `ribbon_gold`, `ribbon_red`, `icon_heart_broken`, `icon_home_white`) | **Extract directly into `Assets/UI/Common/Sprites/<Function>/`** using consistent semantic suffixes (`_<color>`, `_on`/`_off`, `_broken`, `_white`). Never save variants under a single screen folder. | `[SHARED]` |
| **4. Screen-Unique Artwork** | Hero illustration, screen-specific backdrop, or one-off mascot pose (`bg_demo_clean`, `hero_medallion`, `mascot_fox_win`, `mascot_fox_lose`) | **Keep inside `Assets/UI/Screens/<ScreenName>/Sprites/`** so `Common/` stays lean and atlas-friendly. | `[UNIQUE]` |

---

## 3. Handling "Nearly Identical" Overlapping Assets (Overlap / Conflict Policy)

Mockups generated across different screens often draw slightly different versions of the same icon or button (for example: `icon_coin` on Home vs `icon_coin` on Win/Lose, or a `596×234` green `PLAY` pill on Home vs a `600×168` green `RESUME` pill on Pause):

1. **Canonical Visual Standard (`Single Source of Truth`)**:
   - **Always reuse the canonical `Common/` sprite** (`icon_coin.png`, `btn_pill_green.png`, `btn_close_red.png`) instead of extracting a second slightly-different coin or green button. This guarantees 100% art consistency across the entire game and slashes SpriteAtlas memory & draw calls.
2. **Preventing 9-Slice Pinching When Reusing Tall Pills on Shorter Buttons**:
   - When a tall 9-slice pill (e.g., `btn_pill_green.png` at `596×234`, border `120,60,120,60`) is reused on a shorter button (`600×168` or `700×174`), `Image.pixelsPerUnitMultiplier = 1` causes the 9-slice corner caps to compress into pointed/almond shapes.
   - **Mandatory Fix**: Automatically set `img.pixelsPerUnitMultiplier = sprite.rect.height / targetHeight` whenever `targetHeight < sprite.rect.height` on sliced pill buttons:
     ```csharp
     img.type = Image.Type.Sliced;
     if (sprite != null && h > 0f && h < sprite.rect.height)
         img.pixelsPerUnitMultiplier = sprite.rect.height / h;
     ```
   - This scales the 9-slice border uniformly so the rounded ends stay **perfectly semicircular at any button height** with zero distortion!
3. **Never Tint Multi-Color Glossy Buttons Unless Monochrome**:
   - For glossy mobile UI buttons with golden borders + colored fills, do NOT reuse `btn_pill_green` with `Image.color` tinting (tinting ruins the gold rim). Store distinct color variants (`btn_pill_green`, `btn_pill_blue`, `btn_pill_orange`, `btn_pill_red`) in `Common/Sprites/Buttons/`.
   - White icons (`icon_music`, `icon_sound`, `icon_home_white`) CAN be tinted via `Image.color` for ON/OFF toggle states!

---

## 4. `common_registry.json` Schema

Keep `Assets/UI/Common/common_registry.json` updated after every screen:

```json
{
  "schema_version": 1,
  "description": "Shared UI asset registry. Always check here BEFORE extracting sprites for a new screen!",
  "fonts": {
    "primary": "Assets/UI/Common/Fonts/Fredoka-Bold SDF.asset",
    "fallback": "Assets/UI/Common/Fonts/Baloo2-ExtraBold SDF.asset"
  },
  "sprites": {
    "btn_pill_green": {
      "path": "Assets/UI/Common/Sprites/Buttons/btn_pill_green.png",
      "category": "Buttons",
      "slice_border": [120, 60, 120, 60],
      "used_by": ["PuzzleHome", "PopupPause", "PopupWin", "PopupLose"]
    }
  }
}
```

## 5. SpriteAtlas Packaging Recommendation
With this functional layout, Unity `SpriteAtlas` assignment becomes trivial:
- **`UI_Common.spriteatlasv2`** → points to `Assets/UI/Common/Sprites/` (stays resident in memory across all screens; 1 draw-call batch for all popups & HUD!).
- **`UI_<ScreenName>.spriteatlasv2`** → points to `Assets/UI/Screens/<ScreenName>/Sprites/` (loaded/unloaded on demand per screen).
