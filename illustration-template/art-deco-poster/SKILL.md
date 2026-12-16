---
name: art-deco-poster
description: "Create elegant Art Deco posters with symmetrical geometry, stepped forms, sunbursts, refined display typography, and restrained metallic-inspired palettes. 用于装饰艺术商业海报、活动主视觉和品牌宣传图，支持多画幅、可选二维码与可编辑成稿。"
---

# 装饰艺术 · art-deco-poster

An invitation, hospitality event or premium product calls for a staged central reveal.

For commercial work use the [V3 production workflow](references/POSTER_DESIGN_CONTRACT.md) with this visual direction. Use [three visual examples](references/editions.jpg) to calibrate this style across a sound festival, a coffee tasting and a lamp launch. Reinterpret the structure for the new subject. Leave sample copy and brands behind.

## V3.6 type and composition

Treat title and subtitle as one centred group high inside the dark opening. Preserve an unbroken field there. Keep rays and fine gold rules below the small line. A low subtitle is a fallback for quiet lower margins. Let the hero determine the symmetry, such as a radial wheel or a fluted glass contour.

Use the bundled Limelight for the central display. Where capitals suit the copy, try separate lines in capitals, optically centred and fitted to the available black opening. Let short and long lines differ in scale. Use muted amber against black. Track the supporting line in the same dark opening. Leave the border open wherever a fine rule would cross a letter.

Art direction for short copy. A deep black central opening occupies x=7–93%, y=7–36% of the finished page. Keep even the faintest ray, corner step, fan and rule outside that opening. The lower half holds one sculptural gold hero. Strong light rays spread outward from below it. Corner detailing stays close to the side edges and clear of the text. Let the hero fill the lower field. No plaques or empty boxes. Check top and bottom of actual art after cropping. Where the source proportions change, retain the ornament and use matching near-black paper at the side edges.

For short English 3:4 posters, run [edition.py](scripts/edition.py) with --subject and use the [V3.6 measured workflow](references/RENDER.md#type36). Describe only the visible subject and action. In --plan use this style's full plate.prompt verbatim. Each prompt owns its surface, negative space, contrast and palette. Never append a shared coating, halftone or colour treatment to the set. Use the first plate in a first-pass test. Do not regenerate, retouch, edit blocks or choose among rendered versions. Keep any warnings. Check the automatic ink and position decisions in layout.json at thumbnail size and full size.

## Commercial production · V3.6

Keep copy verbatim in copy_blocks. Record the subject, line breaks and filled art prompt in styles["art-deco"]. Prioritize the supplied aspect ratio. For an unspecified print use 2∶3. Plan the image and type zones together. Generate a text-free plate or draw geometry, inspect the actual negative space and set real, editable type.

~~~text
Create one {artwork_area_aspect_ratio} text-free artwork for {purpose}. Show {subject} using {materials, palette, crop, visual action}. Leave {measured zones} as continuous, naturally quiet space for typesetting. Keep {protected contours} intact. Continue the surface to trim. No inset mockups, blank labels or UI panels. No text, digits, brand marks, codes, layout guides, watermarks, mockups or UI.
~~~

### Judge the poster at a glance

Compose the title and subject on the final canvas first. Reserve a natural opening for requested details. At thumbnail size, compare the arrangement with the reference and identify the first thing the eye sees. Check the actual delivered image ratio before placing the artwork. See [crop and scale](references/RENDER.md#composition).

Keep supplied logos intact. Use a QR only for an intended scan with a confirmed URL. Fit it next to the action text on an existing alignment. If the only reason for a new rail or footer is the QR, keep the illustration at its original scale and try another position or line break. Preserve its contours. Apply [QR checks](references/RENDER.md#qr-preflight) including protected_boxes, quiet margins, PNG decoding and clickable links.

Use [the V3 runner](scripts/render-v3.sh) with [the input example](references/commercial.json) and [options](references/RENDER.md). Replace sample copy and art. Run --plan before rendering and resolve any interrupted artwork. Use a fresh output folder for each run. The [V2 renderer](scripts/render.cjs) remains for the original [short-copy preset](references/input.json).

Deliver a finished poster and the editable copy or source. Inspect at 320 px and at full size. Check optical centering. No competing frame and emblem, invented monograms, generic gold glitter or rays crossing small copy. Check the actual output for clipping, low contrast and invented details. For library evaluation use [the test protocol](references/STYLE_EVALUATION_RUBRIC.md).
