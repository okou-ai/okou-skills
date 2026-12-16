---
name: bauhaus-poster
description: "Create Bauhaus-inspired posters with functional geometric composition, primary colors, circles, rectangles, disciplined asymmetry, and geometric sans-serif typography. 用于包豪斯商业海报、活动主视觉和品牌宣传图，支持多画幅、可选二维码与可编辑成稿。"
---

# 包豪斯 · bauhaus-poster

A workshop, brand launch or event can be expressed through a clear geometric relationship.

For commercial work use the [V3 production workflow](references/POSTER_DESIGN_CONTRACT.md) with this visual direction. Use [three visual examples](references/editions.jpg) to calibrate this style across a sound festival, a coffee tasting and a lamp launch. Reinterpret the structure for the new subject. Leave sample copy and brands behind.

## V3.6 type and composition

Bring the subhead directly under the measured stack, especially if the lower-left area carries the mechanism. Plan for a quiet upper-left column across both text blocks. Build the object itself from arcs, straight cuts and counterweights. Avoid a photograph pasted over primary shapes.

Use the bundled Poppins ExtraBold, short, dense and nearly touching from line to line. Give type a narrow vertical home in the top left and set the small label in Poppins Regular on that same axis. A stray short word may form its own line when it fits the mechanism. Measure the last letter against the upright. Keep the left edge clear.

Art direction for short copy. Build one oversized mechanism, legible at stamp size. A single bold black vertical axis at about 56% width, a cobalt quarter circle above, sunflower quadrant below, one large vermilion pivot. Translate the subject into one contour cut in the moving parts or one dominant silhouette. Preserve paper inside the geometry. Preserve upper left through x=52%, y=33% including the area under the last word. Aim for 3–5 large shapes and hairline-free construction. Avoid a diagram, swarms of tiny icons and decorative scatter.

For short English 3:4 posters, run [edition.py](scripts/edition.py) with --subject and use the [V3.6 measured workflow](references/RENDER.md#type36). Describe only the visible subject and action. In --plan use this style's full plate.prompt verbatim. Each prompt owns its surface, negative space, contrast and palette. Never append a shared coating, halftone or colour treatment to the set. Use the first plate in a first-pass test. Do not regenerate, retouch, edit blocks or choose among rendered versions. Keep any warnings. Check the automatic ink and position decisions in layout.json at thumbnail size and full size.

## Commercial production · V3.6

Keep copy verbatim in copy_blocks. Record the subject, line breaks and filled art prompt in styles["bauhaus"]. Record motif and shape_relationship. Draw new mechanisms as editable shapes. Prioritize the supplied aspect ratio. For an unspecified print use 2∶3. Plan the image and type zones together. Generate a text-free plate or draw geometry, inspect the actual negative space and set real, editable type.

~~~text
Create one {artwork_area_aspect_ratio} text-free artwork for {purpose}. Show {subject} using {materials, palette, crop, visual action}. Leave {measured zones} as continuous, naturally quiet space for typesetting. Keep {protected contours} intact. Continue the surface to trim. No inset mockups, blank labels or UI panels. No text, digits, brand marks, codes, layout guides, watermarks, mockups or UI.
~~~

### Judge the poster at a glance

Compose the title and subject on the final canvas first. Reserve a natural opening for requested details. At thumbnail size, compare the arrangement with the reference and identify the first thing the eye sees. Check the actual delivered image ratio before placing the artwork. See [crop and scale](references/RENDER.md#composition).

Keep supplied logos intact. Use a QR only for an intended scan with a confirmed URL. Fit it next to the action text on an existing alignment. If the only reason for a new rail or footer is the QR, keep the illustration at its original scale and try another position or line break. Preserve its contours. Apply [QR checks](references/RENDER.md#qr-preflight) including protected_boxes, quiet margins, PNG decoding and clickable links.

Use [the V3 runner](scripts/render-v3.sh) with [the input example](references/commercial.json) and [options](references/RENDER.md). Replace sample copy and art. Run --plan before rendering and resolve any interrupted artwork. Use a fresh output folder for each run. The [V2 renderer](scripts/render.cjs) remains for the original [short-copy preset](references/input.json).

Deliver a finished poster and the editable copy or source. Inspect at 320 px and at full size. Trace the axis. Each colored shape must touch, align to, pivot on or carve another. Discard unrelated decoration. Check the actual output for clipping, low contrast and invented details. For library evaluation use [the test protocol](references/STYLE_EVALUATION_RUBRIC.md).
