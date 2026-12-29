# Color Taste & Visual Restraint (Avoiding "Cheap / Dated" Slides)

The single fastest way a redesigned presentation looks dated or "cheap" is **clashing multi-hue color palettes + heavy visual noise** (thick colored borders, bold `900` weights everywhere, solid bright pill badges, green-plus-orange or red-plus-navy collisions).

Modern studio-grade decks look unmistakably refined because they rely on **tonal single-hue / analogous ladders, light-to-medium display typography, `1px` hairline geometry, and generous breathing room**.

## 5 Laws of High-Taste Color & Typography

1. **Use a single-hue tonal ladder—never clashing complementary colors:**
   - **Avoid:** forest green + orange, bright red + black + dark blue, cyan + coral, Tailwind blue + grey, dark navy + neon amber.
   - **Build every palette as a 6-step tonal ladder within ONE hue family** (or tightly adjacent warm/cool temperature):
     - `bg` (airy low-saturation tint, e.g. `#F2F5F0`, `#F3F6FC`, `#FAF3EB`)
     - `surface` (subtle tonal step, 4–6% deeper or pure crisp white)
     - `rule` (`1px` quiet hairline at ~18% ink blend—never harsh black)
     - `series-3` → `series-2` → `accent` (three ascending intensities of the *same* hue for charts, segments, and hierarchy)
     - `ink` (deepest dark shade of that same hue—never flat pure `#000000`)
     - `inverted-bg` (optional deep anchor canvas in that exact hue family for covers or focal moments, paired with whisper-soft pale text and a desaturated highlight tint)
2. **Prefer light-to-medium display weights (`300`–`500`) over shouting heavy bold (`800`–`900`):**
   - Light/regular display typography (`Noto Serif` 400, `Lato` 300/400, `Noto Sans Display` 300/400) with crisp tight tracking (`-0.03em` to `-0.045em`) immediately feels architectural and contemporary.
   - Reserve heavier weight (`600`–`700`) sparingly for micro-labels or one focal figure—never set an entire slide in heavy bold.
3. **Eliminate decorative visual noise:**
   - **No solid loud pill badges** scattered across headers (use quiet inline typographic labels or a subtle tonal wash instead).
   - **No thick `3px–4px` bright borders** around boxes or screenshots—use hairline `1px` tonal borders and clean elevation or generous negative space.
   - **No oversized colored pin circles or heavy drop shadows**—use crisp refined `1px` callout markers and subtle atmospheric shadows.
4. **Keep bespoke imagery tonal and quiet:**
   - When generating cover or spread artwork via `okou generate image --provider built-in`, lock the image's exact hue family to the slide's tonal ladder (e.g., misty pale celadon ceramic, cool translucent fluted glass, warm champagne architectural shadow) so photography and typography breathe as one continuous surface.
5. **Make the 3 Explore Directions genuinely distinct in mood, structure, and temperature:**
   - Offer 3 completely different refined worlds—for example:
     - **Celadon Quietude** (soft organic celadon-green tonal ladder + `Noto Serif` 400 + calm airy open margins)
     - **Glacier Precision** (crisp ice-blue monochrome ladder + `Lato` Light/Regular + architectural split precision)
     - **Bordeaux Monograph** (warm champagne cream & deep merlot tonal ladder + `Noto Serif` 400 + luxury editorial cadence)
   - Never offer 3 recolored copies of the same layout—vary composition geometry, data visualization form, and cover staging across all 3 directions.

## Reference Tonal Ladders (Adapt to Each Deck's Brand or Domain)

| Aesthetic World | Airy Canvas (`bg`) | Subtle Surface | Hairline (`rule`) | Soft / Mid Series | Focal Accent | Deep Ink | Inverted Anchor |
|---|---|---|---|---|---|---|---|
| **Celadon Glaze** | `#F2F5F0` | `#E6EEE5` | `#C7D6C9` | `#9EC0B4` / `#5F9383` | `#2B6B5C` | `#132E27` | `#112822` (text `#EDF3EC`, accent `#9AC4B5`) |
| **Glacier Glass** | `#F3F7FD` | `#E6EEF9` | `#CCD9EC` | `#9AB4DB` / `#5A7FBB` | `#1B49B2` | `#0D1C38` | `#0D1A33` (text `#EFF4FC`, accent `#8EB2E6`) |
| **Bordeaux Monograph** | `#FAF3EB` | `#F2E6D9` | `#DECBB8` | `#CFA891` / `#A86472` | `#7E2038` | `#3D0E1B` | `#360B17` (text `#FCEFE2`, accent `#E3B89B`) |
| **Warm Alabaster & Ink** | `#F6F4F0` | `#ECE8E0` | `#D7D1C6` | `#B2AA9E` / `#787066` | `#2C2824` | `#181614` | `#1A1816` (text `#F4F1EC`, accent `#C7B8A5`) |
| **Smoked Obsidian** | `#111317` | `#181B21` | `#292E38` | `#4A5263` / `#8591A6` | `#DCE3F0` | `#F3F5F8` | `#0B0D10` (text `#F3F5F8`, accent `#9BB0D4`) |

If the uploaded deck already has a recognizable company brand color, derive one of the 3 directions as a **refined tonal ladder built from that exact brand hue**, and offer two contrasting high-taste alternatives.

## Explore Manifest Schema (`scripts/compose_board.py explore`)

```json
{
  "title": "Style Exploration — <Deck Title>",
  "originals": [
    { "label": "Slide 01 · Cover", "image": "originals/page-001.png" },
    { "label": "Slide 02 · Key Results", "image": "originals/page-002.png" },
    { "label": "Slide 03 · UI Drop-off", "image": "originals/page-003.png" }
  ],
  "directions": [
    {
      "id": "celadon-quietude",
      "name": "Celadon Quietude",
      "tagline": "Single-hue celadon tonal ladder, whisper-light serif & airy poise",
      "swatches": ["#F2F5F0", "#9EC0B4", "#2B6B5C", "#132E27"],
      "images": [
        "explore/celadon-quietude-pages/page-001.png",
        "explore/celadon-quietude-pages/page-002.png",
        "explore/celadon-quietude-pages/page-003.png"
      ]
    }
  ]
}
```
