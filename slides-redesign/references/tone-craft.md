# Crafting 3 Custom Visual Tones (Art Direction Playbook)

When a user uploads a presentation, do **not** map it to fixed template IDs and never fall back to generic SaaS defaults. Derive **3 genuinely distinct, art-directed Tone Specs** from the deck's domain, audience, emotional register, and existing brand cues.

## Anti-Cliché Rules

- **Ban generic AI/Tailwind defaults:** never default to Tailwind blue (`#1D4ED8` / `#2563EB`) on cool grey (`#F5F7FB`), generic dark navy (`#0F172A`) + neon amber (`#F59E0B`), or neon purple gradients unless explicitly present in the user's brand guidelines.
- **Design a two-canvas pair, never one flat hex:** every Tone Spec pairs an airy **primary canvas** (`bg` → `bgEnd` subtle tonal gradient) with a rich, contrasting **anchor zone** (`anchorBg` → `anchorBgEnd`, e.g., deep pine, oxblood espresso, Prussian indigo, or volcanic slate). `render_deck.py` automatically uses this contrast across covers, full-bleed split hero metrics, editorial pull-quotes, active spotlight stages, and table headers so the deck breathes with real pacing.
- **Pair a decisive primary accent with a restrained companion hue (`accent2`):** use `accent` for the focal figure, locator box, or highlighted delta, and `accent2` for secondary series, supporting bars, and structural contrast—eliminating monochrome grey-plus-one-color flatness.
- **Respect brand equity when present:** if the uploaded deck clearly carries a company logo or deliberate brand color, offer 1 direction that elevates that brand palette and 2 bolder editorial/keynote alternatives.

## What Makes 3 Directions Truly Different

Vary at least **four** axes across the three directions:

1. **Color territory & temperature:**
   - *Deep Botanical / Editorial Ledger*: warm archival linen (`#F5F1E8`) + deep pine forest anchor (`#152F29` → `#0D1F1B`) + persimmon accent (`#D46233`) + muted sage companion (`#4B7A6B`)
   - *Swiss Kunsthalle / Gallery Precision*: crisp warm chalk (`#F7F5F0`) + charcoal ink anchor (`#1B1C20` → `#111215`) + international vermilion (`#D63A26`) + Prussian steel (`#2F597A`)
   - *Atelier Bordeaux / Executive Monograph*: soft ivory parchment (`#F7F3EE`) + deep oxblood plum anchor (`#33151F` → `#1F0C13`) + burnished ochre (`#C7832A`) + dusty slate (`#526478`)
   - *Deep Petroleum Keynote / Technical Cinema*: rich petroleum teal-black (`#0D1B22` → `#081217`) + luminous mineral mint (`#2CC5B4`) or coral (`#F06449`) + warm bone ivory (`#F3EFE6`) + champagne gold (`#D9A441`)
2. **Surface grammar (`character.surfaceStyle`):**
   - `editorial-rules` — open canvas, crisp hairlines, zero boxy cards
   - `elevated-cards` — crisp surfaces with soft hue-tinted ambient elevation
   - `tonal-blocks` — architectural color-blocked panels with bold anchor highlights
   - `dark-luminous` — deep atmospheric canvas with luminous accents and restrained borders
3. **Typography voice (`typography`):**
   - Authoritative serif display (`Noto Serif`) + clean humanist sans (`Lato`)
   - High-impact geometric sans (`Lato` 900) + technical monospace kickers (`Noto Sans Mono`)
   - Refined architectural sans (`Noto Sans Display`) + crisp editorial body (`Noto Sans`)
4. **Cover & chrome personality:** vary `coverStyle` (`editorial`, `asymmetric`, `band`), `radius` (`0px` sharp gallery vs. `8px–14px` modern), `accentBar` (`none`, `top`, `left`), and `chromeStyle` (`editorial`, `index`, `minimal`).

## Tone Spec Schema

```json
{
  "id": "pine-editorial",
  "name": "Pine & Linen Editorial",
  "tagline": "Deep pine anchor zones paired with warm archival linen and persimmon punctuation.",
  "rationale": "Brings print-magazine authority and calm financial rigor while letting core numbers command the room.",
  "palette": {
    "bg": "#F5F1E8",
    "bgEnd": "#ECE5D6",
    "anchorBg": "#152F29",
    "anchorBgEnd": "#0D1E1A",
    "anchorInk": "#F5F1E8",
    "anchorMuted": "#B4C7C1",
    "surface": "#FDFBF7",
    "ink": "#16211F",
    "muted": "#54635F",
    "accent": "#D46233",
    "accentOnAnchor": "#EE8455",
    "accent2": "#48786A",
    "contrastText": "#FFFFFF"
  },
  "typography": {
    "displayFont": "Noto Serif",
    "bodyFont": "Lato",
    "monoFont": "Noto Sans Mono",
    "displayWeight": 700,
    "headlineTracking": "-0.022em",
    "eyebrowStyle": "rule-prefix"
  },
  "character": {
    "surfaceStyle": "editorial-rules",
    "coverStyle": "editorial",
    "radius": "6px",
    "accentBar": "none",
    "chromeStyle": "editorial"
  }
}
```

## Contrast & Font Discipline

- **Locally installed primary fonts** guarantee pixel-consistent line wrapping between Chromium (`okou presentation convert`) and LibreOffice/PowerPoint:
  - Serif: `Noto Serif`, `Liberation Serif` (avoid `Noto Serif Display` for dense `%` figures; reserve it for pure display headlines if needed)
  - Sans: `Lato`, `Noto Sans Display`, `Noto Sans`, `Liberation Sans`
  - Monospace: `Noto Sans Mono`, `Liberation Mono`
  - CJK fallbacks (`Noto Serif CJK SC`, `Noto Sans CJK SC`) are automatically appended by `render_deck.py`.
- **Automatic contrast guardrails:** `render_deck.py` validates both light-canvas (`ink/bg`, `muted/bg`, `contrastText/accent`) and anchor-zone (`anchorInk/anchorBg`) contrast ratios, and computes opaque PPTX-safe blended hex tints so table highlights and muted labels never shift in PowerPoint.

## Explore Manifest Schema (`compose_board.py explore`)

```json
{
  "title": "Style Exploration — Q4 Product Review",
  "originals": [
    { "label": "Slide 01 · Cover", "image": "originals/page-001.png" },
    { "label": "Slide 02 · Key Metric", "image": "originals/page-002.png" },
    { "label": "Slide 03 · UI Detail", "image": "originals/page-003.png" }
  ],
  "directions": [
    {
      "id": "pine-editorial",
      "name": "Pine & Linen Editorial",
      "tagline": "Deep pine anchor zones, warm archival linen & persimmon focus",
      "swatches": ["#152F29", "#F5F1E8", "#D46233", "#48786A"],
      "images": [
        "explore/pine-editorial-pages/page-001.png",
        "explore/pine-editorial-pages/page-002.png",
        "explore/pine-editorial-pages/page-003.png"
      ]
    }
  ]
}
```
