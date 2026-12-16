# Scenario Playbook: Creator & KOL Sourcing (Outlier-First)

Adapted from outlier-creator discovery and UGC performance analysis playbooks.

## When to use
Use this playbook when finding YouTube, TikTok, Instagram, X, Substack, or podcast creators, influencers, or brand ambassadors.

## 1. Dynamic Criteria Form (`okou people form create`)
Generate only unresolved dimensions with pre-filled defaults:

- `platforms` (`multi_select`): `YouTube`, `TikTok`, `X / Twitter`, `Instagram`, `Substack / Newsletter`, `Podcast`.
- `niche` (`tags`): Content topics or verticals (e.g., `AI coding`, `indie SaaS`, `productivity`).
- `follower_tier` (`multi_select`): `Nano (<10K)`, `Micro (10K–100K)`, `Mid (100K–500K)`, `Macro (500K+)`.
- `audience_region` (`tags` or `single_select`): Primary language / region.
- `priority_signal` (`single_select`): `Outlier viral hit (high views vs baseline)` (default), `Consistent engagement`, `High audience authority`.

## 2. Outlier Scoring & Qualification Rules
- **Outlier Score**: `Outlier Score = recent hit views / median views of >= 8 baseline posts`.
  - Exclude pinned posts and posts older than 6 months from the baseline median.
  - Flag creators with `Outlier Score >= 3.0` as strong breakout momentum.
- **Content-first verification**: Read actual recent video titles/posts to confirm niche fit; bio keywords alone are insufficient.
- **Contact path**: Check channel About page, link-in-bio, personal website, and newsletter footer for business/sponsorship emails. Label talent-agency contacts as indirect.

## 3. Dynamic Table Columns (`okou people list create`)
Use `skillSlug: "creator-sourcing"`, `recommendedAction: "outreach_email"`, and columns such as:

```json
[
  { "key": "platform", "label": "Platform", "type": "badge", "visible": true },
  { "key": "channel", "label": "Channel", "type": "link", "visible": true },
  { "key": "followers", "label": "Followers", "type": "number", "sortable": true, "visible": true },
  { "key": "outlier_score", "label": "Outlier Score", "type": "number", "sortable": true, "visible": true },
  { "key": "median_views", "label": "Median Views", "type": "number", "sortable": true, "visible": true },
  { "key": "top_hit", "label": "Recent Breakout", "type": "signal", "visible": true }
]
```

## 4. Row Quality & Deduplication
- Set `dedupeKey` to canonical channel/handle URL (e.g., `youtube:@handle`).
- Put the breakout video/post URL and view count vs baseline in `whyNow` and `evidence[]`.
