---
name: brutalist-design-poster
description: "Create bold Brutalist graphic posters with oversized condensed typography, raw textures, aggressive cropping, high contrast, and controlled visual tension. 用于粗野主义商业海报、活动主视觉和品牌宣传图，支持多画幅、可选二维码与可编辑成稿。"
---

# 粗野主义 · brutalist-design-poster

A concert, drop or experimental cultural campaign needs a physical sense of scale.

For commercial work use the [V3 production workflow](references/POSTER_DESIGN_CONTRACT.md) with this visual direction. Use [three visual examples](references/editions.jpg) to calibrate this style across a sound festival, a coffee tasting and a lamp launch. Reinterpret the structure for the new subject. Leave sample copy and brands behind.

## V3.6 type and composition

End the tall, tight Anton stack before the diagonal. Judge the small column against the widest actual line. Try a close side column, the far edge or a position under the stack. Enlarge a short first line only when the word below can carry it.

Use the bundled Anton as drawn. Ink black, tightly stacked, shoulders almost touching. If display capitals suit the brief, use them here. Let one word fill much of the width and swell the first short line above it. A 1.25–1.40 first-line scale is a useful starting point. Compress the supporting words into a small column clear of the last letter. Check both blocks together at 320 px. Keep each letter whole.

Art direction for short copy. Pale, raw cast concrete fills the image. Reserve its upper 46% as a continuous low-detail surface. A hard perspective cut below the lettering crosses the lower third, revealing one intense acid-yellow wedge and a small, legible black subject for scale. Let the diagonal run out of the composition. Keep the color in the cut, the black in the type. Avoid luminous headlines, broad black sky and centred hero cutouts.

For short English 3:4 posters, run [edition.py](scripts/edition.py) with --subject and use the [V3.6 measured workflow](references/RENDER.md#type36). Describe only the visible subject and action. In --plan use this style's full plate.prompt verbatim. Each prompt owns its surface, negative space, contrast and palette. Never append a shared coating, halftone or colour treatment to the set. Use the first plate in a first-pass test. Do not regenerate, retouch, edit blocks or choose among rendered versions. Keep any warnings. Check the automatic ink and position decisions in layout.json at thumbnail size and full size.

## Commercial production · V3.6

Keep copy verbatim in copy_blocks. Record the subject, line breaks and filled art prompt in styles["brutalist-design"]. Prioritize the supplied aspect ratio. For an unspecified print use 2∶3. Plan the image and type zones together. Generate a text-free plate or draw geometry, inspect the actual negative space and set real, editable type.

~~~text
Create one {artwork_area_aspect_ratio} text-free artwork for {purpose}. Show {subject} using {materials, palette, crop, visual action}. Leave {measured zones} as continuous, naturally quiet space for typesetting. Keep {protected contours} intact. Continue the surface to trim. No inset mockups, blank labels or UI panels. No text, digits, brand marks, codes, layout guides, watermarks, mockups or UI.
~~~

### Judge the poster at a glance

Compose the title and subject on the final canvas first. Reserve a natural opening for requested details. At thumbnail size, compare the arrangement with the reference and identify the first thing the eye sees. Check the actual delivered image ratio before placing the artwork. See [crop and scale](references/RENDER.md#composition).

Keep supplied logos intact. Use a QR only for an intended scan with a confirmed URL. Fit it next to the action text on an existing alignment. If the only reason for a new rail or footer is the QR, keep the illustration at its original scale and try another position or line break. Preserve its contours. Apply [QR checks](references/RENDER.md#qr-preflight) including protected_boxes, quiet margins, PNG decoding and clickable links.

Use [the V3 runner](scripts/render-v3.sh) with [the input example](references/commercial.json) and [options](references/RENDER.md). Replace sample copy and art. Run --plan before rendering and resolve any interrupted artwork. Use a fresh output folder for each run. The [V2 renderer](scripts/render.cjs) remains for the original [short-copy preset](references/input.json).

Deliver a finished poster and the editable copy or source. Inspect at 320 px and at full size. Reject gray-on-gray, hairline noise across glyphs or a lone block of black text without a physical confrontation with the photograph. Check the actual output for clipping, low contrast and invented details. For library evaluation use [the test protocol](references/STYLE_EVALUATION_RUBRIC.md).
