---
name: slides-motion
description: "Add tasteful page transitions and element animations to an existing PowerPoint (.pptx) or HTML slide deck. Decide the beats from what each slide says, write one motion plan, then let the bundled scripts compile native PowerPoint animations or a no-UI HTML motion layer and verify that the final state still matches the original. Use for requests like \"add animations to this deck\" or \"reveal the slides step by step\". Not for video export."
---

# Slides Motion

Add page transitions and element animations that help the audience follow the content. The goal is not decoration.

You only decide: how many beats each slide has, what appears in each beat, and which action it uses. Write that down as a motion plan. The bundled scripts write the PowerPoint XML or the HTML runtime. Never hand-write or hand-edit animation code.

**Core principle: motion uses time to show how pieces of content relate. If there is no relationship to show, nothing moves.**

## Decide each slide in four steps

1. Write what the slide says in one sentence (`claim`).
2. Label each block of content: frame, evidence, sequence, parallel, turn or exception, or aside.
3. Use the table to choose beats and actions.
4. Check the plan against the checklist at the end.

| Content | How it appears | Action |
|---|---|---|
| Frame: title, page number, source, footer, decoration | With the slide; never a beat | none |
| Cover slide | All at once | none |
| Evidence: table, chart, study design | With its title, when the slide appears | none |
| Sequence: steps, a path, numbered conclusions | One beat per step | `rise` |
| Parallel: features, cautions, side notes | Together in one beat | `fade` |
| A turn or an exception | Its own beat | `fade` |
| An aside or a method note | The last beat | `fade` |
| Bars whose length is the point | Grow from the baseline in their beat | `grow` |
| Key evidence buried in a long table or list | Same beat as the sentence about it, plus a highlight | `highlight` (1–2 per deck) |
| The last step of a loop | After it appears, nudge the first step | `pulse` (1–2 per deck at most) |

- Use one quiet fade for every page turn. Do not mix transition styles; the scripts only offer the fade or none.
- When there is a speaker script, one script segment is one beat.
- Put every part of one item (badge, number, title, description) in one unit, so the parts can never move separately.

## Common mistakes

- **A beat for every text box.** Beats follow the argument, not the layout.
- **A title-only beat.** The evidence arrives one click late.
- **Revealing parallel items one by one.** It suggests an order that does not exist.
- **Moving a number and its text separately.** They drift out of sync.
- **Highlights, fly-ins, bounces and spins everywhere.** The more things move, the less anything stands out.
- **Motion that changes position or size.** After the last beat, every slide must look exactly like the original.

## Example: a product review deck

| Slide | Content | Decision |
|---|---|---|
| 1 | Cover | 0 beats |
| 2 | Agenda with four parallel topics | 0 beats; parallel topics arrive with the slide |
| 3 | "Onboarding takes three steps" and a tip | One `rise` beat per step; the tip in 1 beat |
| 4 | "Weekly actives tripled", a bar chart and a takeaway | Axis and labels with the title; bars `grow` in 1 beat (a native PowerPoint chart grows as one object); the takeaway in 1 beat |
| 5 | Eight-row pricing table and "Team is the cheapest per seat" | Table with the title; the sentence in 1 beat, with a `highlight` on the Team row |
| 6 | "Retention improved everywhere except the EU" | Overall result with the title; the EU exception in 1 beat |
| 7 | A four-step review cycle | One `rise` beat per step; after step 4, `pulse` step 1 |
| 8 | Three conclusions and the limitations | One `rise` beat per conclusion; limitations together in 1 beat |

`references/plan-format.md` shows this deck as a plan.

## Do it

Identify the format, then follow its reference:

- **`.pptx`:** follow `references/pptx.md`. You inspect the shapes, compile native animations and check the final state.
- **HTML slides:** follow `references/html.md`. This covers decks whose pages are sibling elements in one deck container. You inspect the blocks, build a copy with no added UI and verify it in a browser.

Other slide players, such as reveal.js or React players, are out of scope.

Always deliver a new copy and never overwrite the original. Tell the user what each slide does, using the plan's labels. Also say what you could not verify; for PPTX, that is playback in PowerPoint itself.

## Checklist

- [ ] Every slide has a `claim`
- [ ] Titles, page numbers and sources take no beat
- [ ] Tables and charts arrive with their title
- [ ] All parts of one item are in one unit
- [ ] Parallel items share one beat
- [ ] No more than 2 `highlight` and 2 `pulse` in the whole deck
- [ ] Usually 0–5 beats per slide, and no more than 3 on average
