# PPTX

The scripts need Python 3 with Pillow, NumPy and lxml. Page images come from the okou CLI.

```bash
S=<skill-dir>/scripts; W=<work-dir>/<deck>; mkdir -p $W
python3 -m venv /tmp/slides-motion-venv && /tmp/slides-motion-venv/bin/pip install -q pillow numpy lxml
PY=/tmp/slides-motion-venv/bin/python
```

1. **Get the deck.** Download the PPTX to `$W/in.pptx`. Any animations already in the deck will be replaced, so tell the user first.

2. **Inspect it.**
   ```bash
   okou presentation screenshot --input $W/in.pptx --out $W/pages
   $PY $S/pptx_inspect.py $W/in.pptx $W --pages $W/pages
   ```
   Read `$W/inventory.md`, which lists each slide's top-level shapes with their id, name, position, reading load, text and table rows. If there are speaker notes, they are listed one paragraph per line; each paragraph is a natural script segment. Read `$W/annotated/page-*.png` as well: these are screenshots with every id labeled. Use only these ids in the plan. Duplicate shape ids, which some generators produce, are renumbered the same way here and in the compiler.

3. **Write `$W/motion-plan.json`.** Use the format in `plan-format.md`.

4. **Compile it, then check the final state.**
   ```bash
   $PY $S/pptx_compile.py $W/in.pptx $W/motion-plan.json $W/out.pptx --report $W/report.json --summary $W/summary.md
   okou presentation screenshot --input $W/out.pptx --out $W/pages-out
   $PY $S/pptx_check.py $W/pages $W/pages-out $W/report.json
   ```
   - If the compiler reports an error, fix the plan and run it again.
   - Judge every `note:` line. Notes are advice, not errors.
   - The check should report `same` for every slide. Highlight areas are excluded, and differences under 50 pixels are tolerated as anti-aliasing.

5. **Deliver.** Hand over `out.pptx` together with `summary.md`. Say that playback in PowerPoint was not verified.

## How the compiler works

- **Units.** A unit with several ids is wrapped in one native group, so its parts appear in the same frame. Placeholders cannot be grouped; they appear together instead.
- **Adjacent shapes.** The compiler groups only shapes that sit next to each other in `inventory.md`. If a unit's shapes are not adjacent, each adjacent part becomes its own group and the parts appear together, so no other shape is moved. Overlapping parts, such as a badge and its number, are normally adjacent, so they stay grouped.
- **Charts.** A native chart is one object. `grow` wipes the whole chart in from the left, and its bars cannot move separately.
- **Text boxes.** One text box moves as a whole. If several items share a single text box, either reveal them together or let them arrive with the slide.
- **Narration-only beats.** Beats that have only `say` create no click. With `write_notes`, their text still goes into the notes in order.
- **Clicks.** Each beat is one click. The first target triggers on the click, and the others start with it. A `pulse` starts after the beat finishes.
- **Highlights.** A table-row highlight goes behind the table when the row's fill matches the slide background, and that fill is made transparent. Otherwise the band sits in front and is more transparent. A `box` highlight goes behind every shape.
- **Optional notes.** `"write_notes": true` writes `entry_say` and every beat's `say` into the speaker notes, with `[click n]` markers. This replaces those slides' existing notes.
