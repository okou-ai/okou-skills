---
name: slides-redesign
description: Redesign and polish an uploaded presentation (.pptx, .ppt, .pdf, or slide images) into a studio-grade editable PowerPoint (.pptx). Use when a user uploads an existing or ugly slide deck and asks to improve its visual style, find the right tone and layout, beautify it, or restyle it without losing original facts and assets.
---

# Slides Redesign

Turn an uploaded presentation into a **studio-grade, editable PowerPoint** by redesigning **both** its visual world (**tone**) and how every slide communicates (**expression**)—without trapping the user's deck inside a fixed template library or rigid JSON boxes.

Core rule: **do not restyle the old boxes; rethink how each slide makes its point visually, and craft 3 genuinely distinct design worlds directly from the deck's content and audience.**

## Guardrails

- **Truth first:** preserve the user's original wording intent, figures, units, time periods, denominators, caveats, attributions, tables, chart values, and real media unless the user asks to edit or cut copy—never inject AI marketing buzzwords, fabricated benchmarks, or unrequested filler sections.
- **Keep private material hidden:** `scripts/inspect_source.py` skips hidden slides and hidden shapes; never bring hidden draft material back onto redesigned slides.
- **3 truly different directions, not 3 color skins:** when exploring styles on 2–3 representative slides, each direction must have its own **visual world, composition geometry, typography voice, imagery/texture treatment, and color harmony**—never the exact same layout recolored three times.
- **Enforce the Hard Rejections ban list:** before showing explore boards or final slides, reject every AI-slop cliché listed in [references/tone-craft.md](references/tone-craft.md#hard-rejections-anti-ai-slop-ban-list) (cyber gradients/glow/glass, emoji-as-icons, colored icon boxes per bullet, floating headline pills, colored left-border bars, card-in-card nesting, forced Bento Grids, and prose paragraphs crammed into tables).
- **Author expressive PPTX-safe HTML/CSS/SVG directly:** compose every slide on a `1600px × 900px` `.slide` canvas using Flexbox, Grid, crisp SVG data visuals/diagrams, real source crops, and selective bespoke imagery—then verify with `scripts/lint_deck.py`, `okou presentation convert --verify --json`, and rendered `.pptx` screenshots.

## Workflow

Use one working directory `<work>` per job. Resolve script paths relative to this skill directory.

### 1. Inspect the Uploaded Deck & Prepare Real Visual Assets

Run structured extraction and original page rendering in parallel:

```bash
python3 scripts/inspect_source.py <uploaded.pptx> --out <work>
okou presentation screenshot --input <uploaded.pptx> --out <work>/originals
```

Generate a single contact sheet of the originals and review it alongside `<work>/source.json`:

```bash
python3 scripts/compose_board.py contact --dir <work>/originals --out <work>/orig-board.html --title "Original Uploaded Deck"
okou presentation screenshot --input <work>/orig-board.html --out <work>/orig-board --slides none --width <W> --height <H>
```

Open individual `<work>/originals/page-NNN.png` files when a screenshot, chart, or diagram needs close inspection.

For any dense UI screenshot, map, or diagram that needs magnification, generate **both** a crisp high-resolution detail crop AND a **spotlight-dimmed overview** (darkening everything outside the focal region so it glows in PowerPoint):

```bash
python3 scripts/crop_detail.py <work>/media/slide-03-img-01.png \
  --region 0.56,0.66,0.42,0.30 \
  --out <work>/crops/slide-03-zoom.png \
  --spotlight-out <work>/crops/slide-03-spotlight.png \
  --border-color "#D46233"
```

### 2. Explore 3 Distinct Visual Worlds on 2–3 Representative Real Slides

*(Skip to Step 3 only when the user already locked a concrete style or asked for a direct full-deck pass.)*

1. Select **2–3 representative real slides** from the uploaded deck:
   - Cover / opening thesis
   - One core metric or comparison slide
   - One hard/visual slide (dense UI screenshot, multi-step system, or wall-of-text quote)
2. Design **3 genuinely different, restrained aesthetic worlds** following [references/tone-craft.md](references/tone-craft.md)—build each around a **single-hue tonal ladder** (never clashing complementary colors), light-to-medium display weights (`300–500`), quiet `1px` hairlines, generous whitespace, and distinct composition geometry across all 3 directions.
3. When the uploaded deck lacks photography or editorial artwork, generate **1 bespoke studio visual per direction** (parallel, max 3 concurrent) with `okou generate image --provider built-in` following the **CMF material & AI prompt-control rules** in [references/tone-craft.md](references/tone-craft.md) (anchored physical material, single light direction, converged tonal palette, generous negative space for typography, zero watermarks or plastic CG gloss):

```bash
okou generate image --provider built-in --raw-prompt "<art-directed prompt>" --size 1536x1024 --quality medium --wait --json
okou generate get <generation-id> --out <work>/assets/<direction>-hero.png
```

4. Author one clean, PPTX-safe HTML file per direction (`<work>/explore/<dir-id>.html`), choosing expressive, content-driven layouts from [references/expressions.md](references/expressions.md) so each direction interprets the 2–3 real slides through its own spatial and visual grammar.
5. Lint and screenshot all 3 directions, then build the Before vs. 3 Directions board:

```bash
python3 scripts/lint_deck.py <work>/explore/<dir-id>.html
okou presentation screenshot --input <work>/explore/<dir-id>.html --out <work>/explore/<dir-id>-pages
python3 scripts/compose_board.py explore --manifest <work>/explore-manifest.json --out <work>/explore-board.html
okou presentation screenshot --input <work>/explore-board.html --out <work>/explore-board --slides none --width <W> --height <H>
```

6. Inspect `<work>/explore-board/page-001.png`, fix any visual flaw before showing the user, upload it via `okou web upload-file`, and present the 3 directions briefly so the user can choose one (or blend elements from two).

### 3. Rebuild the Full Deck & Deliver Verified Editable PPTX

1. Author the complete deck `<work>/deck.html` covering every non-hidden slide from the uploaded deck using the chosen visual world and the strongest expression for each slide's real content (see [references/expressions.md](references/expressions.md)). Vary visual cadence across adjacent slides—alternate bold full-bleed dark/imagery moments, graphic data stories, airy gallery spreads, and crisp structured views.
2. Lint before conversion:

```bash
python3 scripts/lint_deck.py <work>/deck.html
```

3. Convert to an editable native PowerPoint file and inspect the JSON diagnostics:

```bash
okou presentation convert --input <work>/deck.html --out <work>/redesigned.pptx --verify --json
```

Verify `verify.coverage` is ~1.0 (no dropped source text), `clippedSource` is empty, and `unsupported` is empty.

4. Render the actual `.pptx` slides and build a Before → After comparison sheet:

```bash
okou presentation screenshot --input <work>/redesigned.pptx --out <work>/final-pages
python3 scripts/compose_board.py compare --before <work>/originals --after <work>/final-pages --out <work>/before-after.html --title "Before → After Redesign"
okou presentation screenshot --input <work>/before-after.html --out <work>/before-after --slides none --width <W> --height <H>
```

5. Visually inspect `<work>/before-after/page-001.png` (and any individual `<work>/final-pages/page-NNN.png` that needs closer checking) using a **60-second visual check**:
   - **Squint test:** the main claim, focal number, or visual hero jumps out first—never borders, boxes, emoji icons, or floating pills.
   - **Whitespace & ban-list test:** removing half the dividers still leaves grouping clear (group gap ≥ 2× item gap, ≥ 35% breathing room, aligned vertical rails, zero colored left-border bars, zero normal-state badges, zero card-in-card nesting, zero prose-filled tables).
   - **Contrast & fidelity check:** lightest footnotes stay ≥ 4.5:1 AA (no opacity-washed grey), status is never encoded by color alone, zero orphan single-word wraps, text never collides with focal subjects, spotlight crops align, and all source numbers/caveats stay intact.
   If defects appear, batch-fix `<work>/deck.html`, re-convert, and re-verify once.
6. Upload `<work>/redesigned.pptx` and `<work>/before-after/page-001.png` via `okou web upload-file`, and summarize the redesign concisely.
