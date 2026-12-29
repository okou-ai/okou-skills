# Built-in Advanced Expressions Playbook

Author every slide directly on a `1600px × 900px` `.slide` stage using PPTX-safe HTML, CSS, and crisp inline SVG. **Never trap content in generic bullet lists or uniform card grids.** Pick the visual expression that makes each slide's core argument unmistakable in under 2 seconds.

## PPTX-Safe Authoring Contract

- **Safe & native in PowerPoint (`okou presentation convert`):** Flexbox, CSS Grid, `linear-gradient`, solid & opaque blended hex colors, crisp `box-shadow`, `border-radius`, CSS dashed borders (`border-left: 2px dashed ...`), semantic `<table>`, minimal non-dashed `<svg>` (solid lines, arrows, circles, polygons), and local `<img>`.
- **Keep 100% of text editable:** never put `<text>` inside `<svg>` and avoid SVG `stroke-dasharray` (both cause `dom-to-pptx` to freeze the SVG as a non-editable vector picture). Place all chart values, benchmark labels, and diagram box copy as positioned HTML elements so every word and number remains native editable PowerPoint text.
- **Avoid:** `backdrop-filter`, `conic-gradient`, `mix-blend-mode`, `filter: blur()`, `background-clip: text`, fractional `opacity` on container `<div>`s (causes `group-opacity` warnings—use opaque blended hex colors instead), and `rgba()` inside `<td>` backgrounds (use opaque blended hex tints).
- **Anti-clutter & spatial order** (full ban list in [tone-craft.md](tone-craft.md#hard-rejections-anti-ai-slop-ban-list)):
  - **Gestalt proximity & 4/8px scale:** snap spacing to a `4px / 8px` rhythm, keep group gaps ≥ 2× inner item spacing, merge stray vertical alignment lines, keep nested radii concentric (`inner_radius = outer_radius − padding`), group via whitespace before adding dividers, maintain ≥ 35% open canvas, use ≤ 2 font families per slide, and check headings for awkward single-word trailing widows.
  - **Zero AI-slop chrome:** no emoji-as-icons, no colored icon boxes per bullet, no floating headline eyebrow pills, no normal-state badges, no colored left-border bars, no card-inside-card nesting, no forced Bento Grid filler, and never encode status by color alone or place text over a visual subject's focal point.
- **Fonts:** use locally installed fonts so Chromium and PowerPoint/LibreOffice wrap identically (`Noto Serif`, `Liberation Serif`, `Lato`, `Noto Sans Display`, `Noto Sans`, `Noto Sans Mono`, plus `Noto Serif CJK SC` / `Noto Sans CJK SC` fallbacks).

---

## The 8 Studio Expressions

### 1. Sculptural Cover & Section Rituals
Never settle for plain centered text on a flat box. Give the deck immediate authority:
- **Editorial Full-Bleed Image + Architectural Scrim:** pair a bespoke studio visual (`okou generate image --provider built-in`) with an intentional asymmetric dark/warm scrim (`linear-gradient`) and refined display serif + tracked uppercase kicker + crisp bottom metadata rail.
- **Swiss Typographic Poster:** monumental cropped display typography (e.g., `220px` ghosted or bold `Q4` / chapter numeral), dramatic asymmetric color-blocking (e.g., 58/42 split), hairline registration marks, and crisp geometric rhythm.
- **Dark Cinema Stage:** deep atmospheric canvas with a subtle studio light image or fine radial/linear edge light, razor-sharp oversized display headline, and minimal luminous metadata.

### 2. Hero Metric + Visual Proof (Beyond Plain Progress Bars)
When one decisive number leads the slide, give it monumental scale (`160px–240px`) **and** pair it with a real visual reading of the supporting breakdown:
- **Benchmark Skyline / Lollipop Chart (inline SVG):** plot segment figures against a dashed overall average line (e.g., `84.2%` baseline) so outliers above and below the line jump out visually instead of reading like identical bars.
- **Slope / Leap Graphic (inline SVG):** when a YoY or Before→After delta (`+21.4 pp`) is the story, draw the actual upward slope from baseline (`62.8%`) to current (`84.2%`) with crisp endpoints and annotations.
- Always keep **time period, sample size (`n=...`), and exclusions/caveats** visibly anchored beside the figure.

### 3. Product & Detail Spotlight Teardown (Apple / Linear Style)
When the uploaded slide shows a tiny unreadable UI screenshot, architecture diagram, or map:
1. Run `scripts/crop_detail.py` with **both** `--out` (high-res zoom crop) and `--spotlight-out` (dimmed overview where only the focal zone glows at 100% brightness).
2. Frame the spotlight overview inside a minimal sleek browser/device bezel (3 small dots + clean bar + soft elevation shadow).
3. Connect the glowing ROI to a large, elevated **Magnified Loupe Card** via a crisp SVG leader line or directional bridge.
4. Place **numbered pin callouts (`①`, `②`)** visually anchored to the exact offending/highlighted elements inside the magnified crop, paired with concise explanations and the impact metric badge (e.g., `34% drop-off`).

### 4. Visual Shift Scorecard (Upgrading Boring Before→After Tables)
Do not leave 3–5 dramatic Before→After improvements trapped inside a dull spreadsheet grid:
- Render bold horizontal **Transformation Strips** where each row pairs: `[Dimension label]  [Muted Legacy Value] ━━━▸ [Monumental Accented New Value]  [Concrete impact note]`.
- Reserve native HTML `<table>` strictly for scannable multi-entity matrices where cells hold short values or phrases compared across rows/columns—never cram multi-sentence explanations, root-cause analyses, or recommendations into table cells (use structured lists or editorial columns instead). Style tables with a high-contrast header band, opaque alternating row tint, and one subtle accented focus row.

### 5. Architectural Continuity & Telemetry Timeline (Progressive Reveal)
Turn flat numbered lists of rollout phases, workflows, or pipelines into a real visual system:
- Draw a continuous horizontal **SVG backbone rail** connecting circular milestone nodes across the top (identical pixel coordinates across consecutive slides if split into multi-page progressive reveal).
- Highlight the active stage with a bold high-contrast card and expand its real mechanism below—e.g., a crisp **SVG data-flow mini-diagram** (`Live Traffic → Primary + Shadow → Async Diff <0.01% → Circuit Breaker`) beside a precision telemetry readout (`99.994%`) instead of plain bullet text.

### 6. Editorial Magazine Spread (For Dense Non-Negotiable Text & Quotes)
When original text, customer quotes, or legal/policy nuance cannot be cut:
- Create unmistakable editorial tension: e.g., a dramatic full-bleed dark/colored left column (or bespoke textured editorial plate) carrying an oversized optical quotation mark and pull-quote in serif, paired with open magazine columns on the right.
- Add a **visual contrast callout** inside the prose column when the text makes a sharp trade-off (e.g., `10-min auditable review` vs. `1-click black box`) and anchor sample sizes / exceptions cleanly in structured bottom marginalia.

### 7. High-Signal Data Story (Data-Ink Ratio & Outlier Focus)
Draw clean HTML/CSS + non-dashed `<svg>` charts directly from verified source numbers (exact labels & units, zero 3D effects or heavy gridlines):
- **Maximize data-ink ratio & highlight outliers only:** mute routine series into the middle of the tonal ladder and reserve the focal accent solely for the key inflection, leader, or gap. Place reference-line labels cleanly at the top of dashed guides or in open whitespace—never cutting across curves or bars—and keep decimal precision consistent across one chart.
- **Small Multiples:** when comparing multiple trends or cohorts, render side-by-side miniature plots on one shared scale instead of cramming overlapping lines onto one noisy chart.
- **Ranked Lollipop / Horizontal Bars / Bridge / Tonal Heat Matrix / Inline Sparklines:** choose the minimal geometry that reveals ranking, variance, or concentration immediately, paired with one concise takeaway stating *why the numbers matter*.

### 8. Bespoke Visual Metaphor & Structural Diagram
When an abstract mechanism (bottleneck, flywheel, iceberg, 2×2 trade-off, layered architecture) beats prose:
- Build crisp geometric SVG diagrams (concentric rings, tapered funnel bands, waterline iceberg, plotted 2×2 quadrant) **or** generate one restrained conceptual editorial illustration via `okou generate image --provider built-in` that visually embodies the slide's thesis while keeping literal facts in a clean structured rail.
