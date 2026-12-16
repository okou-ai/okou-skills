---
name: swiss-modernism-poster
description: "Create clear, disciplined Swiss Modernist posters using asymmetric grids, neo-grotesk typography, strong hierarchy, generous whitespace, and restrained accent color. 用于瑞士现代主义商业海报、活动主视觉和品牌宣传图，支持多画幅、可选二维码与可编辑成稿。"
---

# 瑞士现代主义 · swiss-modernism-poster

A design forum, new product or exhibition needs a clear information grid.

For commercial work use the [V3 production workflow](references/POSTER_DESIGN_CONTRACT.md) with this visual direction. Use [three visual examples](references/editions.jpg) to calibrate this style across a sound festival, a coffee tasting and a lamp launch. Reinterpret the structure for the new subject. Leave sample copy and brands behind.

## V3.6 type and composition

Start the title about one eighth down the sheet. Keep the fine kicker on its top grid line. Let three short words stack when that gives the title more presence. Use the stepped accent and a tightly cropped image to recover the opposite corner.

Use the bundled Inter Regular like an economical neo-grotesque. Set a compact, flush-left title in black, negative tracking, 2–3 close lines. Start about one sixth down the sheet. The widest line should use roughly 55–64% of the width. A light, much smaller line at the top starts on the same grid. Keep space above the first ascender and below every descender. Avoid using extra-bold to imitate impact.

Art direction for short copy. A continuous, lightly fibrous ivory field for the left two thirds of the top 40%. One large vermilion rectilinear step climbing up the right, one angular documentary monochrome photograph entering from the lower right and visibly cutting across the step. Keep the crop strong enough to see the subject at thumbnail size. Simplify the photograph down to one event. Let empty paper in the lower left balance the black at the foot.

For short English 3:4 posters, run [edition.py](scripts/edition.py) with --subject and use the [V3.6 measured workflow](references/RENDER.md#type36). Describe only the visible subject and action. In --plan use this style's full plate.prompt verbatim. Each prompt owns its surface, negative space, contrast and palette. Never append a shared coating, halftone or colour treatment to the set. Use the first plate in a first-pass test. Do not regenerate, retouch, edit blocks or choose among rendered versions. Keep any warnings. Check the automatic ink and position decisions in layout.json at thumbnail size and full size.

## Commercial production · V3.6

Keep copy verbatim in copy_blocks. Record the subject, line breaks and filled art prompt in styles["swiss-modernism"]. Prioritize the supplied aspect ratio. For an unspecified print use 2∶3. Plan the image and type zones together. Generate a text-free plate or draw geometry, inspect the actual negative space and set real, editable type.

~~~text
Create one {artwork_area_aspect_ratio} text-free artwork for {purpose}. Show {subject} using {materials, palette, crop, visual action}. Leave {measured zones} as continuous, naturally quiet space for typesetting. Keep {protected contours} intact. Continue the surface to trim. No inset mockups, blank labels or UI panels. No text, digits, brand marks, codes, layout guides, watermarks, mockups or UI.
~~~

### Judge the poster at a glance

Compose the title and subject on the final canvas first. Reserve a natural opening for requested details. At thumbnail size, compare the arrangement with the reference and identify the first thing the eye sees. Check the actual delivered image ratio before placing the artwork. See [crop and scale](references/RENDER.md#composition).

Keep supplied logos intact. Use a QR only for an intended scan with a confirmed URL. Fit it next to the action text on an existing alignment. If the only reason for a new rail or footer is the QR, keep the illustration at its original scale and try another position or line break. Preserve its contours. Apply [QR checks](references/RENDER.md#qr-preflight) including protected_boxes, quiet margins, PNG decoding and clickable links.

Use [the V3 runner](scripts/render-v3.sh) with [the input example](references/commercial.json) and [options](references/RENDER.md). Replace sample copy and art. Run --plan before rendering and resolve any interrupted artwork. Use a fresh output folder for each run. The [V2 renderer](scripts/render.cjs) remains for the original [short-copy preset](references/input.json).

Deliver a finished poster and the editable copy or source. Inspect at 320 px and at full size. The image must intersect the colored plane. Reject a detached thumbnail or a generic red underline. Check the actual output for clipping, low contrast and invented details. For library evaluation use [the test protocol](references/STYLE_EVALUATION_RUBRIC.md).
