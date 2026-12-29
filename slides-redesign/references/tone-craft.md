# Crafting 3 Custom Visual Tones

When a user uploads a presentation, do **not** map it to fixed template IDs. Instead, derive **3 genuinely distinct Tone Specs** directly from the deck's domain, audience, emotional register, and media.

## What Makes 3 Directions Genuinely Different

Never offer three versions of the same white slide with blue vs. green vs. purple accents. Vary at least **four** axes across the three directions:

1. **Canvas polarity & temperature:** warm paper light vs. crisp cool light vs. deep atmospheric dark (`bg`, `bgAlt`, `surface`).
2. **Surface grammar (`character.surfaceStyle`):**
   - `editorial-rules` — open canvas, crisp hairlines, zero boxy cards (ideal for strategy memos, board narratives, research, publishing)
   - `elevated-cards` — clean structured panels with refined borders (ideal for SaaS, product reviews, operational dashboards)
   - `tonal-blocks` — confident architectural color-blocked panels (ideal for brand pitches, commercial proposals, design stories)
   - `dark-luminous` — deep slate/obsidian canvas with restrained translucent borders and one crisp luminous accent (ideal for technical keynotes, AI/infra launches, visionary narratives)
3. **Typography voice (`typography`):**
   - Editorial serif display (`Noto Serif Display`) + clean humanist sans body (`Lato`)
   - Geometric authoritative sans (`Lato` Heavy/Black or `Noto Sans Display`) + crisp mono kickers (`Noto Sans Mono`)
   - Technical precision sans (`Noto Sans`) + prominent monospace data & indices (`Noto Sans Mono`)
4. **Cover & chrome personality:** vary `coverStyle` (`editorial`, `asymmetric`, `band`), `radius` (`0px` sharp architectural vs. `8px–16px` approachable modern), `accentBar` (`none`, `top`, `left`), and `chromeStyle` (`editorial`, `index`, `minimal`).

## Tone Spec Schema

Each item in `tones.json` (or `chosen-tone.json`) follows this structure:

```json
{
  "id": "warm-editorial",
  "name": "Warm Editorial",
  "tagline": "Serif authority on warm archival paper with hairline dividers.",
  "rationale": "Fits board-level storytelling where dense reasoning and credibility matter more than flash.",
  "palette": {
    "bg": "#F6F2EA",
    "bgAlt": "#1D242B",
    "bgAltInk": "#F6F2EA",
    "surface": "#EFE9DC",
    "surfaceAlt": "#FAF7F1",
    "ink": "#1C1B19",
    "muted": "#5C574F",
    "accent": "#B84227",
    "accentSoft": "rgba(184, 66, 39, 0.11)",
    "contrastText": "#FFFFFF",
    "rule": "rgba(28, 27, 25, 0.16)"
  },
  "typography": {
    "displayFont": "Noto Serif Display",
    "bodyFont": "Lato",
    "monoFont": "Noto Sans Mono",
    "displayWeight": 700,
    "headlineTracking": "-0.022em",
    "eyebrowStyle": "rule-prefix"
  },
  "character": {
    "surfaceStyle": "editorial-rules",
    "coverStyle": "editorial",
    "radius": "0px",
    "accentBar": "none",
    "chromeStyle": "editorial"
  }
}
```

## Contrast & Font Discipline

- **Always use locally installed primary fonts** so Chromium (`okou presentation convert`) and LibreOffice/PowerPoint match line wrapping without overflow:
  - Display/Body Serif: `Noto Serif Display`, `Noto Serif`, `Liberation Serif`
  - Display/Body Sans: `Lato`, `Noto Sans Display`, `Noto Sans`, `Liberation Sans`
  - Monospace: `Noto Sans Mono`, `Liberation Mono`
  - CJK fallbacks (`Noto Serif CJK SC`, `Noto Sans CJK SC`) are automatically appended by `render_deck.py`.
- **One decisive accent:** pick one strong accent color and reserve it for the focal number, key delta, locator box, or highlighted option—never paint every box bright.
- **Check contrast:** `render_deck.py` reports WCAG contrast warnings automatically. Aim for `ink` vs `bg` ≥ 7:1, `muted` vs `bg` ≥ 4.5:1, and `contrastText` vs `accent` ≥ 4.5:1.

## Explore Manifest Schema (`compose_board.py explore`)

```json
{
  "title": "Style Exploration — Q4 Product Review",
  "originals": [
    { "label": "Slide 01 · Cover", "image": "originals/page-001.png" },
    { "label": "Slide 03 · Core Metric", "image": "originals/page-003.png" },
    { "label": "Slide 05 · UI Detail", "image": "originals/page-005.png" }
  ],
  "directions": [
    {
      "id": "warm-editorial",
      "name": "Warm Editorial",
      "tagline": "Serif authority on warm paper with hairline structure",
      "swatches": ["#F6F2EA", "#1C1B19", "#B84227", "#EFE9DC"],
      "images": [
        "explore/warm-editorial-pages/page-001.png",
        "explore/warm-editorial-pages/page-002.png",
        "explore/warm-editorial-pages/page-003.png"
      ]
    }
  ]
}
```
