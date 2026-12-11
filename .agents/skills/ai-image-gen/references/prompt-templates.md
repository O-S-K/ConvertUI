# AI Image Generation — Studio Prompt Templates

Use these structured blueprints in Stage 1 to turn a short user brief into a high-precision prompt for `image-generator`.

## 1. Game UI Mockup (Separation-Friendly for Unity)
```text
[ASPECT: 16:9 Landscape / 9:16 Portrait], polished AAA [GENRE] game UI mockup for a [SCREEN_NAME] screen.
Style: [ART_STYLE, e.g. Cozy 2D Cartoon / Gothic Dark Fantasy MMORPG / Sleek Sci-Fi Tactical FPS].
Layout: [EXACT ZONES — Top bar, Left/Center/Right panels, Bottom action buttons] with generous, clean spacing between every interactive control so layers can be cleanly separated into Unity uGUI.
Typography: Crisp, legible, accurately spelled English UI labels: "[EXACT_TEXT_1]", "[EXACT_TEXT_2]".
Visual discipline: Uniform crisp outlines/bevels, unobstructed rounded corners and buttons, no glowing particles overlapping clickable icons, high contrast between foreground UI panels and the backdrop.
No watermarks, no garbled text, no cropped edges.
```

## 2. Isolated Game Icon / Prop (Ready for Transparent Extraction)
```text
Single isolated [SUBJECT, e.g. golden treasure chest / glowing mana potion / legendary trident staff] game icon, centered with 15% empty margin on all sides.
Style: [ART_STYLE], crisp silhouette, rich hand-painted material specular highlights, clean uniform contour.
Background: 100% flat, uniform solid [CHROMA #FF00FF magenta / pure #000000 black] background with ZERO gradient, ZERO floor shadow, ZERO sparkles or particles floating outside the object.
No text, no borders, no frame, no cropped tips.
```

## 3. Character / Mascot Concept
```text
[ASPECT], [FULL-BODY / HALF-BODY / PORTRAIT] character illustration of [CHARACTER_DESCRIPTION], dynamic readable silhouette, expressive pose and facial expression.
Style: [ART_STYLE], cohesive color palette ([PRIMARY_COLORS]), clean rim lighting separating character from background.
Environment/BG: [CLEAN STUDIO / ATMOSPHERIC SCENE].
No extra limbs/fingers, no text, no watermark, full head and hands safely inside frame.
```

## 4. Environment / Clean Game Background (Zero UI)
```text
[ASPECT], atmospheric [ENVIRONMENT_DESCRIPTION] game background artwork.
Style: [ART_STYLE], strong depth layering (foreground framing, midground focal landmark, atmospheric distant background), balanced lighting with a calm low-clutter focal area suitable for overlaying game UI.
STRICTLY ZERO UI elements, ZERO buttons, ZERO text, ZERO logos, ZERO HUD overlays, no watermarks.
```

## 5. Multi-Screen Style-Lock (With Reference Image)
```text
Using the attached reference image as the STRICT visual style anchor (match exact color palette, panel material, bevel thickness, outline weight, typography family, and lighting):
Design a brand-new [NEW_SCREEN_NAME] screen at [ASPECT] featuring [NEW_LAYOUT_AND_ELEMENTS].
Keep shared chrome (top currency bar, close button, primary CTA button style) 100% consistent with the reference so assets can be reused in Unity.
```
