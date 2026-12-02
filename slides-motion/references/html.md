# HTML slides

This covers HTML decks whose pages are sibling elements inside one deck container, usually a vertically scrolling `.deck > .slide` with a `.stage`. Other slide players are out of scope.

The output adds no menus, buttons, page numbers, progress bars, tooltips or reserved space. It also never changes the slide content or layout.

```bash
S=<skill-dir>/scripts; W=<work-dir>/<deck>; mkdir -p $W
python3 -m venv /tmp/slides-motion-venv && /tmp/slides-motion-venv/bin/pip install -q pillow numpy
PY=/tmp/slides-motion-venv/bin/python
```

1. **Get the deck.** Put `index.html` and its local assets in an input directory of their own, `$W/in`. For a hosted Okou site, use `okou host clone <site> $W/in`. Leave this directory untouched.

2. **Inspect it.**
   ```bash
   okou presentation screenshot --input $W/in/index.html --out $W/pages
   $PY $S/html_inspect.py $W/in/index.html $W/inventory-html.md
   ```
   - `inventory-html.md` lists every block per slide with a selector that starts with `:scope >`. That selector matches only inside its own slide. The list also shows each block's text and how many child blocks it has.
   - Choose containers as units: a card, a column, a list item or a table row. Do not choose a card's separate text lines.
   - Bars are listed as `[bar 70%]`, even though they have no text, and their value labels as `[label]`. For a chart series, select all of its bars, or all of its labels, with one selector, as described in `plan-format.md`.
   - If the deck has `script[data-deck-navigation]`, read what it does. The motion layer takes over keyboard and click navigation, so this script must be replaced.

3. **Write `$W/motion-plan.json`.** Use the format in `plan-format.md` with `"format": "html"`. If the deck does not use `.deck`, `.deck > .slide` and `.stage`, set them in the `"html"` object. Pin `count` whenever a selector can match more than one element.

4. **Build the copy.**
   ```bash
   $PY $S/html_apply.py --input $W/in --output $W/out --plan $W/motion-plan.json --replace-nav-attr data-deck-navigation
   ```
   Leave out `--replace-nav-attr` when the deck has no such script. The builder refuses to:
   - overwrite or nest inside the input;
   - follow symlinks;
   - add a second motion layer;
   - change anything between the `BEGIN SLIDES` and `END SLIDES` markers.

5. **Verify it in a real browser.** This step needs `agent-browser` and the okou CLI.
   ```bash
   $PY $S/html_verify.py $W/out $W/in $W/motion-plan.json $W/verify
   ```
   It should print `OK`. It checks four things:
   - With motion off, every slide matches the original.
   - Every slide has the planned number of beats, and every beat starts an animation.
   - Nothing stays hidden after the last beat.
   - The runtime started without errors.

   It cannot tell whether a selector points at the element you meant. A selector that matches nothing, or the wrong number of elements when `count` is set, is reported. A valid selector that matches the wrong element passes, so check the screenshots.

   - Look at `verify/final-*.png` for slides with beats. They are taken after every animation has finished.
   - Highlight bands are the only intended difference from the original.
   - If a screenshot shows the wrong element moving, fix the selector and rebuild.

6. **Deliver.** Publish `$W/out` as a new site, following `okou host --help` and the platform's publishing rules, and keep it private by default. Do not replace the original site unless the user asks. Explain the controls in one sentence in your reply, not inside the deck.

## Controls in the output

There is no visible UI.

| Input | Effect |
|---|---|
| → or space, or a click on a non-interactive area | Next beat, then next slide |
| ← or Shift+click | Previous beat |
| PageUp or PageDown | Change slide |
| R | Replay the slide |
| M | Turn motion on or off |
| F | Full screen |

- Links, form fields, media and text selection keep working. Add `data-hsm-interactive` to a custom interactive widget so clicks on it do not advance the deck.
- `?motion=off` shows everything and still allows page turns. `?export=1` disables the layer completely.
- Printing, `prefers-reduced-motion` and any runtime failure all fall back to the complete static deck.
- Highlights exist only while presenting. The static deck stays identical to the original.
- `window.HTMLSlidesMotion` offers `goTo(page, {complete})`, `next()`, `previous()`, `replay()`, `setEnabled()` and `state` for testing.
