# Motion plan format

PPTX and HTML use the same plan. Only the way you point at content differs.

```json
{
  "format": "pptx",
  "transition": "fade",
  "slides": [
    {
      "slide": 3,
      "claim": "Onboarding takes three steps",
      "beats": [
        {"show": [["4", "5", "6"]], "motion": "rise", "label": "Step 1: sign up", "why": "steps have an order"},
        {"show": [["7", "8", "9"]], "motion": "rise", "label": "Step 2: invite the team"},
        {"show": [["10", "11", "12"]], "motion": "rise", "label": "Step 3: connect data"},
        {"show": ["13"], "motion": "fade", "label": "Tip", "why": "an aside comes last"}
      ]
    },
    {
      "slide": 5,
      "claim": "Team is the cheapest per seat",
      "beats": [
        {"show": ["9"], "motion": "fade", "label": "Cheapest per seat",
         "highlight": {"table": "7", "rows": ["Team"]}}
      ]
    }
  ]
}
```

## Fields

**Top level**
- `format`: `pptx` or `html`.
- `transition`: `fade` (default) or `none`. It applies to every page turn.

**Each slide**
- `slide`: the 1-based page number.
- `claim`: one sentence saying what the slide says. Required.
- `beats`: usually one entry per click. Content that is in no beat arrives with the slide. A slide with no beats appears all at once.
- `entry_say` (optional): what the presenter says when the slide appears.

**Each beat**
- `show`: the targets that appear together in this beat.
- `motion`: `fade` (default), `rise` or `grow`.
- `label`: a short name for the beat. It appears in the generated summary.
- `why`: the reason for this beat. It is for your own reasoning and for review, and it does not appear in the summary.
- `highlight` (optional): marks key evidence in the same beat.
- `pulse` (optional): nudges one target after this beat appears.
- `say` (optional): the script segment for this beat. A beat with only `say` and nothing to show is narration only: it needs no click, and the scripts skip it.

## Targets

| | PPTX | HTML |
|---|---|---|
| A unit in `show` | A shape id from `inventory.md`, or a list of ids. A list becomes one grouped object. `{"ids": [...], "motion": "fade"}` gives this unit its own action. | A selector from `inventory-html.md`. Every match appears together. Use `{"selector": "...", "count": 2}` to pin the number of matches, and add `"motion"` to give this target its own action. |
| `highlight` | `{"table": "<id>", "rows": ["text in the row"]}`, or `{"box": [x, y, w, h]}` on a 1600×900 canvas. Optional: `"color": "FFD34D"`, `"alpha": 30`. | A selector, or `{"selector": "...", "count": 2, "color": "rgba(255,211,77,.35)"}`. Target whole rows or blocks. |
| `pulse` | A shape id, or any member of a unit | A selector |

### A chart that reads in order (HTML)

Bars grow while their value labels fade in, one beat per series:

```json
{"show": [{"selector": ":scope … > div > div:nth-child(2) > div:nth-child(1) > div:nth-child(1)", "count": 6},
          {"selector": ":scope … > div > div:nth-child(2) > div:nth-child(1) > span", "count": 6, "motion": "fade"}],
 "motion": "grow", "label": "Progress rate first"}
```

To select one series across all rows, drop the `:nth-child(...)` from the step that changes from row to row. Then pin `count`.

HTML plans also take an optional `"html"` object. Its defaults are:

```json
"html": {"deck": ".deck", "slide": ".deck > .slide", "stage": ".stage", "pageSize": [1600, 900]}
```

## Actions

| Action | PowerPoint | HTML | Use for |
|---|---|---|---|
| `fade` | Fade, 0.4 s | Opacity, 0.42 s | Parallel items, turns, asides |
| `rise` | Float In, moving 1.5% of the slide height, 0.5 s | Opacity plus a 14 px rise, 0.52 s | Sequences |
| `grow` | Wipe from the left, 0.6 s | Horizontal scale from the left edge, 0.72 s | Bars whose length is the point |
| `highlight` | Translucent band with a Wipe, 0.6 s | Background sweep, 0.6 s, only while presenting | Key evidence |
| `pulse` | Grow/Shrink to 104% and back, 0.5 s | Scale to 104% and back, 0.5 s | Closing a loop |
| Page turn | Fade, 0.5 s | Stage fade, 0.38 s | Every slide |
