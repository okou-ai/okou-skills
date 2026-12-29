# Color Taste & Visual Restraint (Avoiding "Cheap / Dated" Slides)

The single fastest way a redesigned presentation looks dated or "cheap" is **clashing multi-hue color palettes + heavy visual noise** (thick colored borders, bold `900` weights everywhere, solid bright pill badges, green-plus-orange or red-plus-navy collisions).

Modern studio-grade decks look unmistakably refined because they rely on **tonal single-hue / analogous ladders, light-to-medium display typography, `1px` hairline geometry, and generous breathing room**.

## 5 Laws of High-Taste Color & Typography

1. **Use a single-hue tonal ladder—never clashing complementary colors:**
   - **Avoid:** forest green + orange, bright red + black + dark blue, cyan + coral, Tailwind blue + grey, dark navy + neon amber, or pure `#000000` / `#FFFFFF` harsh collisions.
   - **Build every palette as a calibrated 6-step tonal ladder within ONE hue family** (monochromatic restraint / low-saturation greyed tones, high-key light or low-key dark):
     - `bg` (airy low-saturation tint, e.g. `#F2F5F0`, `#F3F6FC`, `#FAF3EB`)
     - `surface` (subtle tonal step; on dark canvases use **surface elevation**—slightly lighter stepped surfaces rather than bright borders—to separate depth)
     - `rule` (`1px` quiet hairline at ~18% opaque ink blend—never harsh black)
     - `series-3` → `series-2` → `accent` (three ascending intensities of the *same* hue for charts, segments, and outlier emphasis)
     - `ink` (deepest dark shade of that same hue)
     - `inverted-bg` (optional deep anchor canvas in that exact hue family for covers or key cadence slides, paired with soft pale text and a desaturated highlight tint)
   - **Never fake muted hierarchy with CSS opacity** (`/50`, `/60`) that pushes text below WCAG AA (`≥ 4.5:1` body, `≥ 3:1` display/indicators); always specify calibrated opaque hex stops.
2. **Match typography emotion to each direction and polish micro-typography (`300`–`500` display weights):**
   - Give each of the 3 directions its own distinct typographic voice across headlines, body, and numerals (e.g., editorial serif + serif numerals for print warmth, architectural sans + monospace for precision lab clarity, serif headline + light sans numerals for dark cinema contrast)—never reuse the exact same font combination across all 3 worlds.
   - Prefer light-to-medium display weights (`300`–`500`) with tightened headline tracking (`-0.02em` to `-0.045em`) and subtly widened micro-uppercase tracking (`+0.08em` to `+0.2em`). Reserve heavier weight (`600`–`700`) sparingly for micro-labels or one focal figure—never set an entire slide in heavy bold.
   - **Micro-typography discipline:** use `lining-nums tabular-nums` on figures, separate large numerals from their units (`g`, `°C`, `%`) in size and weight, optically tighten full-width CJK punctuation (`：`, `，`) in large titles, never apply faux CSS italics to CJK text, and protect quantity+unit pairs (`15 g`, `92 °C`, `3 min`) with `&nbsp;` to prevent broken units and trailing single-character widows.
3. **Eliminate decorative visual noise:**
   - Replace chrome with typography, `1px` tonal hairlines, subtle elevation, and open whitespace; enforce every item in the **Hard Rejections** ban list below before delivering any explore board or final `.pptx`.
4. **Anchor bespoke imagery in physical CMF materials & lighting:**
   Match the deck's domain to real tactile craft rather than generic stock scenes, and follow these **AI visual prompt controls** when calling `okou generate image --provider built-in`:
   - **Material & lighting anchor:** name one concrete CMF finish and light quality (see table below) to eliminate plastic CG gloss.
   - **Single light direction & converged spectrum:** lock one consistent light angle across all generated visuals and restrict the image to the slide's 2–3 tonal hues.
   - **Subject proportion & single focus:** keep the sculptural subject in ~40–50% of the frame, leaving a clean negative-space zone for typography; ban all text, watermarks, fake UI overlays, and neon glow.

| Deck Domain | CMF Material & Architectural Lighting Cues |
|---|---|
| **Hardware, Robotics, Deep Tech** | Bead-blasted anodized aluminium, subtle CNC chamfer rim glint, brushed matte steel, Braun functional restraint |
| **SaaS, AI, Cloud, Architecture** | Vertical fluted glass, frosted translucent diffusion, architectural concrete, crisp linear louver shadows, dark surface elevation |
| **Finance, Strategy, Publishing** | Warm celadon ceramic glaze, tactile archival cotton paper, diffused gallery skylight, wabi-sabi minimalism, subtle chiaroscuro |
| **Consumer, Luxury, Brand** | Matte glazed stoneware, soft silk/velvet folds with warm directional rim light, warm travertine stone shadows |
5. **Make the 3 Explore Directions genuinely distinct and carry cover DNA into every inner slide:**
   - Offer 3 completely different refined worlds—varying temperature, typography voice, photography treatment, and data-visualization form—never 3 recolored copies of the same layout.
   - **Cover-to-content continuity:** KPI, parameter, chart, and process slides must sustain the exact same editorial, photographic, and typographic polish as the cover—never pair a magazine-grade cover with flat whiteboard inner slides.

## Reference Tonal Ladders (Adapt to Each Deck's Brand or Domain)

| Aesthetic World | Airy Canvas (`bg`) | Subtle Surface | Hairline (`rule`) | Soft / Mid Series | Focal Accent | Deep Ink | Inverted Anchor |
|---|---|---|---|---|---|---|---|
| **Celadon Glaze** | `#F2F5F0` | `#E6EEE5` | `#C7D6C9` | `#9EC0B4` / `#5F9383` | `#2B6B5C` | `#132E27` | `#112822` (text `#EDF3EC`, accent `#9AC4B5`) |
| **Glacier Glass** | `#F3F7FD` | `#E6EEF9` | `#CCD9EC` | `#9AB4DB` / `#5A7FBB` | `#1B49B2` | `#0D1C38` | `#0D1A33` (text `#EFF4FC`, accent `#8EB2E6`) |
| **Bordeaux Monograph** | `#FAF3EB` | `#F2E6D9` | `#DECBB8` | `#CFA891` / `#A86472` | `#7E2038` | `#3D0E1B` | `#360B17` (text `#FCEFE2`, accent `#E3B89B`) |
| **Warm Alabaster & Ink** | `#F6F4F0` | `#ECE8E0` | `#D7D1C6` | `#B2AA9E` / `#787066` | `#2C2824` | `#181614` | `#1A1816` (text `#F4F1EC`, accent `#C7B8A5`) |
| **Smoked Obsidian** | `#111317` | `#181B21` | `#292E38` | `#4A5263` / `#8591A6` | `#DCE3F0` | `#F3F5F8` | `#0B0D10` (text `#F3F5F8`, accent `#9BB0D4`) |

If the uploaded deck already has a recognizable company brand color, derive one of the 3 directions as a **refined tonal ladder built from that exact brand hue**, and offer two contrasting high-taste alternatives.

## Hard Rejections (Anti-AI-Slop Ban List)

Check every explore direction and final slide against these explicit rejections—telling the layout what to refuse eliminates cheap AI-template drift faster than abstract style adjectives.

### Visual & Decoration Rejections
- **No cyber-SaaS effects:** ban purple-blue / cyan-purple / pink-purple gradients, gradient text (`background-clip: text`), neon outer glow, decorative background glow orbs, frosted glassmorphism (`backdrop-filter: blur`), heavy drop shadows, and pure `#000000` / `#FFFFFF` harsh collisions.
- **No emoji-as-icons or SaaS icon boxes:** never use emoji (`🚀`, `✨`, `💡`, `🔥`, `🎯`) as slide icons, and ban the cliché of pairing every bullet item with a tiny colored rounded icon box.
- **No decorative chrome, master-slide bars, or normal-state badges:** ban full-width header/footer horizontal rule bars across every slide (use quiet frameless folios, micro accent dots, and open whitespace instead), floating eyebrow pill badges above headlines (`✨ Introducing…`, `🚀 AI-Powered…`), colored badges on normal/healthy states (reserve badges strictly for exceptions, risks, or drop-offs), colored left-border accent strips (`border-left: 3–4px solid`), double borders, thick bright frames, and oversized colored pin circles.
- **No fake decorative visuals or unsafe text-over-photo overlap:** never invent crude hand-drawn SVG clip-art or fake placeholder dashboards when real imagery is absent—use pure typography, verified data charts, or restrained geometry instead. Keep photo aspect ratios, tone, and corner treatments consistent on a slide; keep headlines, page numbers, and folios strictly inside clean gradient/solid safe zones, never colliding with bright photo regions or a subject's face/gaze.
- **Never encode meaning by color alone:** pair red/green or positive/negative status colors with explicit text labels, signs (`+`/`−`), or symbols so grayscale and color-blind readers read the distinction unambiguously.

### Layout & Spatial Rejections
- **No uniform card-grid inertia:** ban card-inside-card nesting, wrapping every block in bordered shadow boxes, forced Bento Grid filler, and repeating identical multi-column card grids on consecutive slides—group by whitespace and `1px` hairlines first.
- **No prose paragraphs inside tables:** use `<table>` only when readers must scan/compare short values or phrases across rows and columns. Reject tables for multi-sentence explanations, root-cause analyses, or recommendations (use numbered lists, transformation strips, or editorial columns instead).
- **No sloppy geometry, half-pixel escapes, or silent font-shrinking:** snap spacing and radii to a `4px / 8px` rhythm, use clean integer font sizes (no `.5px` escapes), merge stray vertical alignment edges, keep nested corners concentric (`inner_radius = outer_radius − padding`), and never shrink body text below readable slide scale (`< 14px` on `1600×900`) to cram overcrowded copy—restructure or split the slide instead, without enforcing rigid cross-language word-count caps.

### Copy & Content Rejections
- **No AI marketing fluff or gratuitous decorative English:** never inject empty buzzwords in any language (e.g., *Elevate, Seamless, Unlock, Next-gen, Supercharge, Game-changer*, or their non-English equivalents), polite filler welcome/intro subtitles absent from the source deck, or invented English sub-labels/numbered badges (`STAGE 01`, `01 · DOSE`, `UNIVERSAL START`) that compete with non-English core copy.
- **No fabricated facts or filler blocks:** never invent placeholder statistics (`99.9%`, `10x`), fake testimonials/quotes, fake logo walls, or unrequested summary/KPI cards.
- **No duplicated or raw-token UI labels:** never repeat the same KPI, status, or badge twice on one slide; never expose raw code tokens (`true`, `null`, `snake_case`) or inconsistent mixed-language labels when polishing headings.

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
