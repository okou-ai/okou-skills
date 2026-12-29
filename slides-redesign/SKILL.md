---
name: slides-redesign
description: Redesign and polish an uploaded presentation (.pptx, .ppt, .pdf, or slide images) into an editable PowerPoint (.pptx). Use when a user uploads an existing or ugly slide deck and asks to improve its visual style, find the right tone and layout, beautify it, or restyle it without losing original facts and assets.
---

# Slides Redesign

Transform an uploaded presentation by separating **what each slide says**, **how it is expressed**, and **the visual tone that carries it**.

Core principle: **fit the visual system to the user's deck, not the user's deck to a fixed template.** Use the bundled advanced expressions so every slide's layout grows out of its real content, and generate **3 custom visual tones** tailored directly to this presentation's subject and audience instead of relying on fixed template libraries.

## Defaults & Guardrails

- **Preserve truth by default:** keep the user's original wording, figures, units, time periods, denominators, caveats, attributions, tables, chart values, and slide intent unless the user asks to edit or condense copy.
- **Respect privacy:** `scripts/inspect_source.py` skips hidden slides and hidden shapes automatically; never re-introduce hidden draft material.
- **Show before committing:** unless the user already specified a concrete visual direction or explicitly asked to skip style exploration, preview **2–3 representative real slides** across **3 distinct custom tones** before redesigning the entire deck.
- **Verify the actual `.pptx`:** always convert via `okou presentation convert --verify --json` and visually inspect the rendered PowerPoint pages (`okou presentation screenshot`) before delivery.

## Workflow

Use one working directory `<work>` per redesign job. Resolve script paths relative to this skill directory.

### 1. Inspect the Uploaded Deck

Run source extraction and visual page capture in parallel:

```bash
python3 scripts/inspect_source.py <uploaded.pptx> --out <work>
okou presentation screenshot --input <uploaded.pptx> --out <work>/originals
```

Build a single overview contact sheet of the originals and inspect it alongside `<work>/source.json`:

```bash
python3 scripts/compose_board.py contact --dir <work>/originals --out <work>/orig-board.html --title "Original Uploaded Deck"
# Capture using the width/height printed by compose_board.py:
okou presentation screenshot --input <work>/orig-board.html --out <work>/orig-board --slides none --width <W> --height <H>
```

Open individual `<work>/originals/page-NNN.png` files only when a screenshot, diagram, or cropped visual needs closer reading.

Diagnose in a brief internal pass:
1. **Audience & occasion** (board review, customer pitch, technical postmortem, conference talk, internal proposal).
2. **Per-slide expression upgrade** — match each slide's content relationship to one of the 8 built-in expressions in [references/expressions.md](references/expressions.md):
   - `cover` / `section` / `close` — ritual framing
   - `hero-metric` — one decisive number with caveats and 0–4 adaptive breakdown items
   - `visual-contrast` — `split`, `image-pair`, or native editable `table`
   - `spotlight-zoom` — overview with pixel-aligned locator box + real cropped detail magnification
   - `progressive-reveal` — anchored multi-step track across 1 unified slide or 2–4 consecutive spotlight slides
   - `editorial-spread` — magazine-grade pull-quote + readable columns for non-negotiable dense text
   - `data-story` — PPTX-safe horizontal bars (`hbar`), grouped series (`grouped`), or waterfall (`bridge`) + takeaways
   - `visual-metaphor` — `funnel`, `layers`, `flywheel`, `matrix`, `iceberg`, or `custom-image`

When a slide contains a dense UI screenshot, diagram, or map that needs magnification, extract a real high-resolution crop with `scripts/crop_detail.py`:

```bash
python3 scripts/crop_detail.py <work>/media/slide-05-img-01.png \
  --region 0.50,0.18,0.42,0.48 \
  --out <work>/crops/slide-05-zoom.png
```

Pass the returned `sourceAspect` and clamped `region` directly into the `spotlight-zoom` slide object so the overview locator box matches the crop to the pixel.

### 2. Explore 3 Custom Tones on 2–3 Real Slides

*(Skip to Step 3 only when the user already locked a style or explicitly asked for a direct full-deck pass.)*

1. Pick **2–3 representative real slides** from the uploaded deck:
   - The cover / opening thesis
   - One core quantitative or comparison slide (`hero-metric`, `data-story`, or `visual-contrast`)
   - One hard/rich slide (`spotlight-zoom`, `editorial-spread`, `progressive-reveal`, or `visual-metaphor`)
2. Write `<work>/sample-plan.json` using the real content and chosen built-in expressions.
3. Craft **3 genuinely distinct custom Tone Specs** in `<work>/tones.json` following [references/tone-craft.md](references/tone-craft.md). Vary **palette, surface character (`editorial-rules`, `elevated-cards`, `tonal-blocks`, `dark-luminous`), cover architecture, typography pairing, and chrome** — never just swap accent colors.
4. Render all 3 directions from the same content plan:

```bash
python3 scripts/render_deck.py --plan <work>/sample-plan.json --tones <work>/tones.json --out-dir <work>/explore
```

Fix any `contrastWarnings` reported by `render_deck.py`.

5. Screenshot each rendered direction (`okou presentation screenshot --input <work>/explore/<tone-id>.html --out <work>/explore/<tone-id>-pages`), write `<work>/explore-manifest.json`, and build the Before vs. 3 Directions board:

```bash
python3 scripts/compose_board.py explore --manifest <work>/explore-manifest.json --out <work>/explore-board.html
okou presentation screenshot --input <work>/explore-board.html --out <work>/explore-board --slides none --width <W> --height <H>
```

6. Inspect `<work>/explore-board/page-001.png`, upload it (`okou web upload-file`), and present the 3 directions briefly (name, visual feel, why it fits this audience). Ask the user to pick a direction or request a quick blend (for example, "Direction 2's typography with Direction 1's light canvas").

### 3. Redesign the Full Deck & Deliver Editable PPTX

1. Save the chosen (or blended) Tone Spec to `<work>/chosen-tone.json` and author `<work>/deck-plan.json` covering every non-hidden slide from the uploaded deck.
2. Render the complete HTML deck and check `contrastWarnings`:

```bash
python3 scripts/render_deck.py --plan <work>/deck-plan.json --tone <work>/chosen-tone.json --out <work>/deck.html
```

3. Convert to an editable native PowerPoint file with verification diagnostics:

```bash
okou presentation convert --input <work>/deck.html --out <work>/redesigned.pptx --verify --json
```

Inspect the JSON output: confirm `verify.coverage` is high (no missing source text), `clippedSource` is empty, and `unsupported` is empty.

4. Render the actual `.pptx` slides and build a Before → After comparison sheet:

```bash
okou presentation screenshot --input <work>/redesigned.pptx --out <work>/final-pages
python3 scripts/compose_board.py compare --before <work>/originals --after <work>/final-pages --out <work>/before-after.html --title "Before → After Redesign"
okou presentation screenshot --input <work>/before-after.html --out <work>/before-after --slides none --width <W> --height <H>
```

5. Visually review `<work>/before-after/page-001.png` (and any individual `<work>/final-pages/page-NNN.png` that looks tight or misaligned). Check:
   - Zero text overlap, truncation, or overflow
   - Locator boxes align cleanly with zoomed crops
   - Tables, numbers, units, and caveats match the original deck
   - Visual rhythm varies across adjacent slides while tone stays cohesive
   If defects appear, batch-fix `<work>/deck-plan.json` or `<work>/chosen-tone.json`, re-render, re-convert, and re-verify once.
6. Upload the final editable `<work>/redesigned.pptx` and `<work>/before-after/page-001.png` via `okou web upload-file` and report a concise summary of what changed across the deck.
