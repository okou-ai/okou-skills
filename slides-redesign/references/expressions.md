# Built-in Advanced Expressions Reference

Every slide in `sample-plan.json` or `deck-plan.json` uses one of the 8 built-in expressions rendered by `scripts/render_deck.py`. Choose the expression that makes the slide's **content relationship** clearest—never force content into an arbitrary box count.

## Plan Envelope

```json
{
  "deck": {
    "title": "Deck Title",
    "footer": "Optional running footer",
    "date": "Q4 2026",
    "lang": "en"
  },
  "slides": [
    { "expression": "cover", "...": "..." }
  ]
}
```

Common optional fields on all content slides (`hero-metric`, `visual-contrast`, `spotlight-zoom`, `progressive-reveal`, `editorial-spread`, `data-story`, `visual-metaphor`):
- `eyebrow`: short section/topic label
- `headline`: concise claim or slide title
- `subhead`: optional one-line framing
- `source` / `footnote`: attribution, sample size, or caveat shown in the footer

---

## 1. `cover` / `section` / `close` (Ritual Framing)

Sets mood without clutter. Layout automatically adapts to the tone's `character.coverStyle` (`editorial`, `asymmetric`, or `band`).

```json
{
  "expression": "cover",
  "eyebrow": "PRODUCT REVIEW · 2026",
  "headline": "Rebuilding Checkout Conversion",
  "subhead": "What changed after simplifying the three-step payment flow",
  "image": "media/slide-01-img-01.png",
  "meta": [
    { "label": "Prepared for", "value": "Executive Committee" },
    { "label": "Scope", "value": "142k checkout sessions" }
  ]
}
```

Use `"expression": "section"` for chapter dividers and `"expression": "close"` for closing/Q&A slides.

---

## 2. `hero-metric` (Leading Number + Adaptive Breakdown)

Use when one decisive figure anchors the slide. Keep period, denominator, and caveats beside the number. Renders as a full-bleed split canvas (`anchorBg` gradient for the monumental number + open canvas for the breakdown) by default; pass `"canvasMode": "open"` for a single open canvas. Adapts cleanly from **0 to 4** breakdown items (with optional proportional `share` bars `0..100`).

```json
{
  "expression": "hero-metric",
  "eyebrow": "CORE OUTCOME",
  "headline": "Onboarding completion rose sharply after field removal",
  "metric": {
    "value": "84.2",
    "unit": "%",
    "delta": "+21.4 pp YoY",
    "context": "New workspaces finishing first task within 48 hours",
    "caveat": "n = 18,420 signups, Oct–Nov 2026; excludes enterprise SSO imports"
  },
  "breakdown": [
    { "label": "Self-serve SMB", "value": "88%", "share": 88, "detail": "Biggest gain after removing billing step", "highlight": true },
    { "label": "Mid-market", "value": "79%", "share": 79, "detail": "Stable after team-invite shortcut" },
    { "label": "Mobile web", "value": "64%", "share": 64, "detail": "Still constrained by small-screen upload" }
  ],
  "source": "Product analytics cohort export, Nov 2026"
}
```

---

## 3. `visual-contrast` (Structured Comparison)

Choose `mode` based on the real evidence shape:
- **`split`**: Two sides with aligned criteria rows; highlight the decisive side once (`"highlightSide": "left" | "right" | "none"`).
- **`image-pair`**: Before/after or A/B real images side by side with captions and metric tags.
- **`table`**: Multi-dimension comparisons (4+ rows × 3+ columns) rendered as a **native editable PowerPoint table**.

```json
{
  "expression": "visual-contrast",
  "mode": "split",
  "eyebrow": "ARCHITECTURE SHIFT",
  "headline": "Moving validation to write time cuts silent failures",
  "highlightSide": "right",
  "left": {
    "title": "Legacy Batch Check",
    "metric": "6h lag",
    "points": [
      { "criterion": "Detection", "value": "Overnight cron after customer impact" },
      { "criterion": "Recovery", "value": "Manual backfill across 3 tables" }
    ]
  },
  "right": {
    "title": "Inline Guardrail",
    "metric": "< 40ms",
    "points": [
      { "criterion": "Detection", "value": "Blocked at API boundary with clear error" },
      { "criterion": "Recovery", "value": "Zero dirty rows written to production" }
    ]
  },
  "takeaway": "Eliminated 100% of billing reconciliation tickets over the last 60 days."
}
```

`mode: "table"` shape:
```json
{
  "expression": "visual-contrast",
  "mode": "table",
  "headline": "Vendor Capability & Cost Comparison",
  "table": {
    "headers": ["Criterion", "Option A", "Option B", "Current"],
    "rows": [
      ["Annual cost", "$42k", "$68k", "$55k"],
      ["Latency P95", "180ms", "95ms", "410ms"]
    ],
    "highlightRow": 1
  },
  "takeaway": "Option B meets the sub-100ms SLA required by enterprise accounts."
}
```

`mode: "image-pair"` uses `left`/`right` objects with `label`, `image`, `metric` (optional), and `caption`.

---

## 4. `spotlight-zoom` (Overview Locator + Magnified Detail Crop)

Use when the original slide shows a dense screenshot, map, UI, or diagram where the audience cannot read the crucial region. Always produce `cropImage` and exact `sourceAspect` + `region` via `scripts/crop_detail.py`.

```json
{
  "expression": "spotlight-zoom",
  "eyebrow": "INTERFACE DIAGNOSTIC",
  "headline": "Users missed the secondary confirmation button below the fold",
  "sourceImage": "media/slide-05-img-01.png",
  "cropImage": "crops/slide-05-zoom.png",
  "sourceAspect": 1.7778,
  "region": { "x": 0.52, "y": 0.56, "w": 0.42, "h": 0.36 },
  "overviewCaption": "Full checkout screen (1440×900 desktop capture)",
  "zoomLabel": "Magnified Footer Action Zone",
  "zoomBadge": "34% drop-off",
  "detailCaption": "Low-contrast grey text blended into the legal disclaimer directly beneath.",
  "callouts": [
    { "label": "Hidden CTA", "detail": "Required scroll on 13-inch laptops." },
    { "label": "Competing links", "detail": "Three equal-weight links sat beside Submit." }
  ]
}
```

---

## 5. `progressive-reveal` (Anchored Continuity Sequence)

Use for multi-step processes, architectures, or phased rollouts (2–6 steps):
- **Unified single slide** (`"activeStep": "all"`): displays the entire ordered flow cleanly on one page.
- **Consecutive spotlight slides** (`"activeStep": 0`, then `1`, then `2`...): locks the top overview rail in identical pixel coordinates across adjacent slides while expanding only the active stage below.

```json
{
  "expression": "progressive-reveal",
  "eyebrow": "MIGRATION SEQUENCE",
  "headline": "Phase 2 shifts live read traffic with instant rollback",
  "steps": [
    { "title": "Dual Write", "metric": "Week 1", "summary": "Mirror writes to new store" },
    { "title": "Shadow Read", "metric": "Week 2", "summary": "Compare payloads at 100% traffic" },
    { "title": "Cutover", "metric": "Week 3", "summary": "Promote primary & keep fallback" }
  ],
  "activeStep": 1,
  "focusHeadline": "Shadow reads verify parity before users see a single change",
  "focusPoints": [
    "Diffs logged asynchronously with zero latency penalty",
    "Automated circuit breaker reverts if mismatch exceeds 0.01%"
  ],
  "focusMetric": "99.994%",
  "focusMetricNote": "Payload parity verified across 4.2M requests"
}
```

---

## 6. `editorial-spread` (Magazine-Grade Longform & Quotes)

Use when original text is dense and must be kept verbatim (strategy memos, customer quotes, policy terms, nuanced findings). Lifts an authentic line into the lead pull-quote, sets body paragraphs in readable measures, and keeps caveats/facts in structured margin notes.

```json
{
  "expression": "editorial-spread",
  "eyebrow": "CUSTOMER RESEARCH",
  "headline": "Why finance leads kept spreadsheets beside the ERP",
  "pullQuote": "“We don't distrust the numbers—we distrust not knowing which adjustment changed them.”",
  "attribution": "VP Finance, Series C Logistics Customer (Interview #14)",
  "paragraphs": [
    "Across 19 interviews, teams exported monthly closes into Excel primarily to annotate exceptions before board review.",
    "Auditability mattered more than automation speed: controllers preferred a 10-minute review with visible lineage over a 1-click black box."
  ],
  "marginNotes": [
    { "label": "Sample", "value": "19 controllers, 200–1,500 FTE" },
    { "label": "Exception", "value": "Teams under 50 people used ERP reports directly" }
  ]
}
```

---

## 7. `data-story` (PPTX-Safe Data Visual + Takeaway Rail)

Use when numbers tell a ranking, series comparison, or bridge story. Renders crisp vector bars + editable text without external chart libraries.
- `chartType: "hbar"` — ranked horizontal bars (`items: [{label, value, displayValue?, note?, highlight?}]`, `highlightIndex`)
- `chartType: "grouped"` — grouped series (`categories: [...]`, `series: [{name, values:[...]}]`)
- `chartType: "bridge"` — waterfall/bridge (`items: [{label, value, isTotal?}]`)

```json
{
  "expression": "data-story",
  "chartType": "hbar",
  "eyebrow": "SUPPORT DRIVERS",
  "headline": "Two failure modes drive 71% of escalated tickets",
  "unit": "%",
  "highlightIndex": 0,
  "items": [
    { "label": "SSO metadata expiry", "value": 44, "note": "Unannounced certificate rotation" },
    { "label": "CSV encoding mismatch", "value": 27 },
    { "label": "Webhook timeout", "value": 16 },
    { "label": "Other", "value": 13 }
  ],
  "insights": [
    { "label": "Immediate Lever", "text": "30-day expiry alerts eliminate nearly half of P1 escalations." },
    { "label": "Scope", "text": "Measured across 1,280 enterprise tickets in Q3." }
  ]
}
```

---

## 8. `visual-metaphor` (Structural Diagram or Bespoke Metaphor)

Use when an abstract relationship reads far faster spatially than as bullets. Supported `diagram` values:
- `funnel` — staged capacity/conversion drop-off (`nodes: [{title, detail?, metric?, highlight?}]`)
- `layers` — architectural stack from top to foundation (`nodes: [{title, detail?, highlight?}]`)
- `flywheel` — 3–5 reinforcing cycle nodes (`centerLabel`, `nodes: [{title, detail?}]`)
- `matrix` — 2×2 trade-off quadrants (`xAxis`, `yAxis`, `nodes: [{tag, title, detail?, highlight?}]` × 4)
- `iceberg` — visible symptoms vs. root drivers (`aboveLabel`, `belowLabel`, `nodes` with `zone: "above" | "below"`)
- `custom-image` — pairs a source or purpose-made visual metaphor `image` with structured `takeaways`

Optional right rail `takeaways: [{label, text}]` works with any diagram.
