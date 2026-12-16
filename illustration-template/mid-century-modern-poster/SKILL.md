---
name: mid-century-modern-poster
description: "Create Mid-Century Modern posters with organic geometry, warm retro colors, playful asymmetry, simplified objects, and approachable editorial typography. 用于中古现代主义商业海报、活动主视觉和品牌宣传图，支持多画幅、可选二维码与可编辑成稿。"
---

# 中古现代主义 · mid-century-modern-poster

A lifestyle, home, food or cultural release benefits from a lived-in illustrated scene.

For commercial work use the [V3 production workflow](references/POSTER_DESIGN_CONTRACT.md) with this visual direction. Use [three visual examples](references/editions.jpg) to calibrate this style across a sound festival, a coffee tasting and a lamp launch. Reinterpret the structure for the new subject. Leave sample copy and brands behind.

## V3.6 type and composition

Place the italic caption below the Righteous stack on the same left grid. Reserve quiet paper behind the complete group. Leave the right side to the illustration whenever motion or colour changes cross it. Use a side caption only on a calm contrasting shape.

Use the bundled rounded geometric Righteous with lively bowls and tight, friendly spacing in dark charcoal. Let the short display stack occupy the cream upper-left area. Give the second copy a deliberate italic in Poppins Medium Italic on warm paper below the title. Check the slant and the clear space to either side.

Art direction for short copy. Flat, graphic 1950s gouache. A curving burnt-orange cut-paper sweep arcs inward at upper right and flows into mustard and olive along the lower part of the poster. One sculptural object, animal or vignette rests across the lower half. A small period starburst can balance the title. Preserve cream at x=0–65%, y=0–40%. Keep curves clean and paper softly toothy. Avoid a full-page naturalistic landscape, delicate book serifs or a photographic sky.

For short English 3:4 posters, run [edition.py](scripts/edition.py) with --subject and use the [V3.6 measured workflow](references/RENDER.md#type36). Describe only the visible subject and action. In --plan use this style's full plate.prompt verbatim. Each prompt owns its surface, negative space, contrast and palette. Never append a shared coating, halftone or colour treatment to the set. Use the first plate in a first-pass test. Do not regenerate, retouch, edit blocks or choose among rendered versions. Keep any warnings. Check the automatic ink and position decisions in layout.json at thumbnail size and full size.

## Commercial production · V3.6

Keep copy verbatim in copy_blocks. Record the subject, line breaks and filled art prompt in styles["mid-century-modern"]. Prioritize the supplied aspect ratio. For an unspecified print use 2∶3. Plan the image and type zones together. Generate a text-free plate or draw geometry, inspect the actual negative space and set real, editable type.

~~~text
Create one {artwork_area_aspect_ratio} text-free artwork for {purpose}. Show {subject} using {materials, palette, crop, visual action}. Leave {measured zones} as continuous, naturally quiet space for typesetting. Keep {protected contours} intact. Continue the surface to trim. No inset mockups, blank labels or UI panels. No text, digits, brand marks, codes, layout guides, watermarks, mockups or UI.
~~~

### Judge the poster at a glance

Compose the title and subject on the final canvas first. Reserve a natural opening for requested details. At thumbnail size, compare the arrangement with the reference and identify the first thing the eye sees. Check the actual delivered image ratio before placing the artwork. See [crop and scale](references/RENDER.md#composition).

Keep supplied logos intact. Use a QR only for an intended scan with a confirmed URL. Fit it next to the action text on an existing alignment. If the only reason for a new rail or footer is the QR, keep the illustration at its original scale and try another position or line break. Preserve its contours. Apply [QR checks](references/RENDER.md#qr-preflight) including protected_boxes, quiet margins, PNG decoding and clickable links.

Use [the V3 runner](scripts/render-v3.sh) with [the input example](references/commercial.json) and [options](references/RENDER.md). Replace sample copy and art. Run --plan before rendering and resolve any interrupted artwork. Use a fresh output folder for each run. The [V2 renderer](scripts/render.cjs) remains for the original [short-copy preset](references/input.json).

Deliver a finished poster and the editable copy or source. Inspect at 320 px and at full size. An object must touch a surface and feel inhabitable. Remove tangents through hands and busy retro props. Avoid a flat field of abstract squiggles. Check the actual output for clipping, low contrast and invented details. For library evaluation use [the test protocol](references/STYLE_EVALUATION_RUBRIC.md).
