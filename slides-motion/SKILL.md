---
name: slides-motion
description: "Guidance for adding tasteful page transitions and element animations to an existing PowerPoint (.pptx) or HTML slide deck. Plan the beats from what each slide says, then let the bundled scripts compile native PowerPoint animations or a no-UI HTML motion layer and check that the final state still matches the original. Use for requests like \"add animations to this deck\" or \"reveal the slides step by step\". Not for video export."
---

# Slides Motion

Guidance for adding page transitions and element animations that help an audience follow a deck. Motion should explain the content, not decorate it.

Treat everything below as defaults that usually work, not as hard rules. When a slide's content clearly asks for something else, follow the content and write down why in the plan's `why` field.

You plan the beats; the bundled scripts write the PowerPoint XML or the HTML runtime. Letting them write the animation code keeps grouping, timing and verification reliable.

**Core idea: motion uses time to show how pieces of content relate. When there is no relationship to show, letting content simply appear is usually best.**

## Thinking through a slide

1. Say in one sentence what the slide says (`claim`).
2. Notice how its pieces relate: frame, evidence, sequence, parallel, turn or exception, or aside.
3. Choose beats and actions. The table lists the defaults.
4. Read the plan back against the questions at the end.

| Content | Usually | Action |
|---|---|---|
| Frame: title, page number, source, footer, decoration | Arrives with the slide | none |
| Cover | Arrives all at once | none |
| Evidence: data table, chart, study design | Arrives with its title, so the claim is not left waiting | none |
| Sequence: steps, a path, a flow diagram, numbered conclusions | One beat per step; the title can stand alone first | `rise` |
| Parallel items | Together | `fade` |
| A turn or an exception | Its own beat | `fade` |
| An aside or a method note | Last | `fade` |
| A bar or column chart where the lengths are the message | Axes and labels with the title; bars grow in a beat | `grow` |
| Key evidence that is hard to find, such as one row of a long table | Highlighted in the beat that talks about it | `highlight` |
| The last step of a loop | Nudges the first step after it appears | `pulse` |

**Parallel items: one beat or none?** Give them one beat when they are the slide's main content and the presenter introduces them after the title; a title-first moment is fine here. Let them arrive with the slide when they are context, such as an agenda or an overview.

**Charts.** A chart is evidence, so by default it arrives with its title. When comparing lengths is the point, let the bars grow instead. If the chart reads in an order, such as a legend that says "progress first, success second", give each series its own beat. Value labels can fade in with their bars.

**Speaker scripts.** When there is a script, beats follow it, usually one paragraph per segment.
- A segment that brings something new onto the screen gets a beat.
- A segment that talks about what is already visible needs no click, for example the cover, an introduction or a summary. Keep it as a narration-only beat: one with `say` and nothing to show.
- When the script and the slide's structure disagree, follow the script, because the presenter will speak in that order. For example, two steps covered in one paragraph share one beat. Still keep each item's parts together in one unit.

**A few habits that keep motion readable:**
- One quiet fade for every page turn suits almost every deck.
- Keep the parts of one item together in one unit (badge, number, title and description) so they move as one.
- Highlights and pulses stand out because they are rare. A deck rarely needs more than one or two of each.

## What usually goes wrong

- **A beat for every text box.** Beats should follow the argument, not the layout.
- **Evidence held back.** When a table or chart supports the title's claim, showing the title alone makes the claim wait. A title-first moment before a sequence or a list the presenter introduces is fine.
- **Revealing parallel items one by one.** It implies an order that is not there.
- **A number moving separately from its text.** They drift out of sync.
- **Motion everywhere**, such as highlights, fly-ins, bounces and spins. Nothing stands out.
- **Motion that changes position or size.** After the last beat, a slide should look like the original.

## Example: a product review deck

| Slide | Content | A good plan |
|---|---|---|
| 1 | Cover | 0 beats |
| 2 | Agenda with four parallel topics | 0 beats. The topics are context, so they arrive with the slide |
| 3 | "Onboarding takes three steps" and a tip | One `rise` beat per step, then the tip |
| 4 | "Weekly actives tripled", a bar chart and a takeaway | Axes and labels with the title; bars `grow` in 1 beat; the takeaway in 1 beat |
| 5 | Eight-row pricing table and "Team is the cheapest per seat" | Table with the title; the sentence in 1 beat with a `highlight` on the Team row |
| 6 | "Retention improved everywhere except the EU" | Overall result with the title; the EU exception in 1 beat |
| 7 | A four-step review cycle | One `rise` beat per step; after step 4, `pulse` step 1 |
| 8 | Three conclusions and the limitations | One `rise` beat per conclusion; the limitations together in 1 beat |

`references/plan-format.md` shows how to write a plan like this.

## Doing it

- **`.pptx`:** follow `references/pptx.md`. You inspect the shapes, compile native animations and check the final state.
- **HTML slides:** follow `references/html.md`. It covers decks whose pages are sibling elements in one deck container. You inspect the blocks, build a copy without added UI and verify it in a browser.

Other slide players, such as reveal.js or React players, are not covered here.

Deliver a new copy and leave the original untouched. Tell the user what each slide does, using the plan's labels, and anything you could not verify. For PPTX, that includes playback in PowerPoint itself.

## Questions to ask before you compile

- Does every slide have a `claim`, and do its beats follow it?
- Does any beat exist only because a text box exists?
- Do the title and its evidence arrive together?
- Do the parts of each item move together? Do parallel items share a beat?
- Would a viewer notice the one or two places where you used `highlight` or `pulse`?
- Would a presenter actually click through this many beats? Usually that means 0–5 per slide.
