# Art-Directing 3 Truly Distinct Visual Worlds

When a user uploads an ugly presentation, your job is **not** to pick a template or repaint one layout in three colors. Your job is to give the user that unmistakable *"wait—this is MY deck?!"* moment by presenting **3 genuinely different design worlds** tailored to their subject and audience.

## Anti-Cliché & Craft Laws

1. **Ban default AI palettes:** never fall back to Tailwind blue (`#1D4ED8` / `#2563EB`) on `#F5F7FB`, generic dark navy (`#0F172A`) + amber (`#F59E0B`), or neon purple gradients unless explicitly present in the user's own brand assets.
2. **Never reuse the same layout across the 3 explore directions:** Direction 1, Direction 2, and Direction 3 should feel designed by **three different studios**. Vary composition geometry (e.g., editorial asymmetrical split vs. bold Swiss poster grid vs. centered cinematic stage), typography voice (refined serif vs. monumental geometric grotesk vs. crisp technical mono/sans), imagery treatment, and color temperature.
3. **Design with real visual depth, not flat boxes:**
   - Combine a **two-canvas palette** (warm/cool tinted primary canvas + deep contrasting anchor zone) with a **primary accent + harmonious companion hue (`accent2`)**.
   - Use **bespoke editorial imagery** (`okou generate image --provider built-in`) purposefully for covers, section openers, or conceptual spreads when the uploaded deck has no photography—keep prompts sculptural, architectural, and uncluttered with generous clean negative space for typography.
   - Use subtle **hue-tinted shadows**, crisp **hairline rules**, and clean **SVG geometry** (benchmark lines, slope charts, callout pins, subway-map timelines).
4. **Vary visual pacing across the full deck:** never put 6 consecutive slides on the exact same background. Alternate full-bleed dark/imagery covers, crisp split-canvas hero slides, open gallery visual teardowns, bold typographic scorecards, and editorial spreads.

## Curated Aesthetic Territories (Adapt to Each Deck's Domain)

Choose 3 contrasting territories that genuinely fit the uploaded deck's topic and audience—never copy mechanically:

### A. Tactile Editorial / Monocle Monograph
- **Feel:** sunlit architectural magazine, calm authority, financial/strategic gravitas.
- **Color world:** warm stone linen (`#F4EFE6 → #E9E1D3`) + deep forest pine (`#122923 → #0A1814`) or oxblood espresso (`#2C141A`) + burnt persimmon (`#D45D2F`) + sage (`#4D7A6B`).
- **Typography:** `Noto Serif` italic/bold headlines (`52–76px`) + `Lato` clean body + `Noto Sans Mono` micro-indices.
- **Visual craft:** bespoke raking-light architectural photography on covers, open hairline rules, optical pull-quotes, zero heavy SaaS cards.

### B. Bold Swiss Exhibition / Bauhaus Poster
- **Feel:** unapologetic graphic clarity, kinetic typographic tension, museum-catalog precision.
- **Color world:** warm gallery chalk (`#F7F5EE`) + dense carbon black (`#141518`) + international vermilion (`#DC3824`) + cobalt/Prussian steel (`#234E70`) or ochre (`#D99B26`).
- **Typography:** monumental `Lato` Black (`900`) headlines with tight tracking (`-0.035em`), oversized cropped numerals (`180–240px`), crisp `Noto Sans Mono` registration labels (`FIG. 02`, `02 / 06`).
- **Visual craft:** bold asymmetric color blocks, crisp 1px architectural grid lines, high-contrast typographic shift scorecards.

### C. Atmospheric Dark Studio / Keynote Cinema
- **Feel:** Apple/Linear keynote polish, moody studio lighting, effortless focus on metrics and product UI.
- **Color world:** deep volcanic slate or petroleum teal-black (`#0B161C → #060D11`) + luminous warm ivory (`#F3EFE6`) + electric coral (`#F26348`) or mineral turquoise (`#2CC5B4`) + champagne (`#DFB057`).
- **Typography:** crisp `Noto Sans Display` light/bold contrast + `Lato` + `Noto Sans Mono` precision telemetry readouts.
- **Visual craft:** bespoke low-key moody studio lighting/glass artwork on cover, dark-framed sleek browser bezels for product screenshots, glowing luminous SVG charts and arcs.

### D. Warm Craft / Modern Studio (Consumer, Design, Brand)
- **Feel:** tactile ceramic/paper warmth, human-centered storytelling, inviting yet elevated.
- **Color world:** soft alabaster/sand (`#F6EFE7`) + deep walnut (`#241C18`) + terracotta (`#C7502B`) + botanical olive (`#5B7048`).
- **Typography:** `Noto Serif` warm display + `Lato` humanist sans.
- **Visual craft:** soft sculptural imagery, generous organic margins, editorial color washes.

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
      "id": "monocle-editorial",
      "name": "Tactile Editorial",
      "tagline": "Architectural daylight, pine & linen warmth, serif poise",
      "swatches": ["#122923", "#F4EFE6", "#D45D2F", "#4D7A6B"],
      "images": [
        "explore/monocle-editorial-pages/page-001.png",
        "explore/monocle-editorial-pages/page-002.png",
        "explore/monocle-editorial-pages/page-003.png"
      ]
    }
  ]
}
```
