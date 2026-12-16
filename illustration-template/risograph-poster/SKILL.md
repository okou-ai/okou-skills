---
name: risograph-poster
description: "Create tactile Risograph-inspired posters with limited spot inks, visible halftone, paper grain, imperfect registration, and expressive editorial typography. 用于孔版印刷商业海报、活动主视觉和品牌宣传图，支持多画幅、可选二维码与可编辑成稿。"
---

# 孔版印刷 · risograph-poster

A workshop, independent release or community event needs an intimate tactile image.

For commercial work use the [V3 production workflow](references/POSTER_DESIGN_CONTRACT.md) with this visual direction. Use [three visual examples](references/editions.jpg) to calibrate this style across a sound festival, a coffee tasting and a lamp launch. Reinterpret the structure for the new subject. Leave sample copy and brands behind.

## V3.6 type and composition

Use the real width of the last blue letter to set the gap to the raspberry text. Keep isolated foliage, fingers, rims and fine silhouettes out of that gap. Preserve the screened source and ink-grain layer. Keep the smaller lettering clean.

Use the bundled Archivo Black as a dense cobalt ink shape. Keep the short stack tight in the upper left. The second copy sits independently in a narrow raspberry column at the upper right. Leave a gap at the last letter before the pink shape and any isolated specks belonging to the subject. Preserve dark blue mass through the grain. Keep the tiny copy sharp.

Art direction for short copy. One large, intimate photo cutout in ultramarine ink enters at the lower right and extends beyond the bottom edge. Use a single fluorescent pink disc behind its head or gesture. Reserve only the upper 28% as lightly speckled unprinted blush stock. Insist on coarse, distinct halftone dots already readable at 320 px, photocopied stipple clusters in the midtones, crisp uninked pinholes inside solids, torn-edge ink breakup, tactile dry paper fibres and a broad violet third tone from the two overlapping plates. Keep a tiny offset at image edges. Exclude smooth digital gradients, distant miniature subjects, uniform film noise and marker outlines.

Check a dark patch, a midtone and unprinted paper at 100%. Black or blue solids must break up, individual dots must merge into tone from a distance, and the overprint must read purple. The adjustable vector flecks in the [print settings](references/RENDER.md#type36) carry the ink surface over the editable title. They cannot replace a screened source. If the source is smooth, flag the cause for a future edition.

For short English 3:4 posters, run [edition.py](scripts/edition.py) with --subject and use the [V3.6 measured workflow](references/RENDER.md#type36). Describe only the visible subject and action. In --plan use this style's full plate.prompt verbatim. Each prompt owns its surface, negative space, contrast and palette. Never append a shared coating, halftone or colour treatment to the set. Use the first plate in a first-pass test. Do not regenerate, retouch, edit blocks or choose among rendered versions. Keep any warnings. Check the automatic ink and position decisions in layout.json at thumbnail size and full size.

## Commercial production · V3.6

Keep copy verbatim in copy_blocks. Record the subject, line breaks and filled art prompt in styles["risograph"]. Prioritize the supplied aspect ratio. For an unspecified print use 2∶3. Plan the image and type zones together. Generate a text-free plate or draw geometry, inspect the actual negative space and set real, editable type.

~~~text
Create one {artwork_area_aspect_ratio} text-free artwork for {purpose}. Show {subject} using {materials, palette, crop, visual action}. Leave {measured zones} as continuous, naturally quiet space for typesetting. Keep {protected contours} intact. Continue the surface to trim. No inset mockups, blank labels or UI panels. No text, digits, brand marks, codes, layout guides, watermarks, mockups or UI.
~~~

### Judge the poster at a glance

Compose the title and subject on the final canvas first. Reserve a natural opening for requested details. At thumbnail size, compare the arrangement with the reference and identify the first thing the eye sees. Check the actual delivered image ratio before placing the artwork. See [crop and scale](references/RENDER.md#composition).

Keep supplied logos intact. Use a QR only for an intended scan with a confirmed URL. Fit it next to the action text on an existing alignment. If the only reason for a new rail or footer is the QR, keep the illustration at its original scale and try another position or line break. Preserve its contours. Apply [QR checks](references/RENDER.md#qr-preflight) including protected_boxes, quiet margins, PNG decoding and clickable links.

Use [the V3 runner](scripts/render-v3.sh) with [the input example](references/commercial.json) and [options](references/RENDER.md). Replace sample copy and art. Run --plan before rendering and resolve any interrupted artwork. Use a fresh output folder for each run. The [V2 renderer](scripts/render.cjs) remains for the original [short-copy preset](references/input.json).

Deliver a finished poster and the editable copy or source. Inspect at 320 px and at full size. Zoom in. Visible dots in subject, paper in highlights, and a third color from overprint should coexist. Reject flat digital duo-tone, RGB glitches and doubled dates. Check the actual output for clipping, low contrast and invented details. For library evaluation use [the test protocol](references/STYLE_EVALUATION_RUBRIC.md).
