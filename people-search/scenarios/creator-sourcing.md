# Scenario Playbook: Creator & KOL Sourcing (Outlier-First)

## When to use
Use this playbook when finding YouTube, TikTok, Instagram, X, Substack, or podcast creators, influencers, or brand ambassadors.

## 1. Clarify Only When Key Info Is Missing (`okou people form create`)
Skip the form and start searching immediately if the user already gave enough direction (e.g., platform + niche, or concrete reference creators to find similar accounts).

Only send a short form (2–4 fields max, with pre-filled defaults) when missing details would materially change which creators to search. **Design the fields and option ranges dynamically for the user's niche and platform — do not copy a fixed template.**

Typical gaps worth checking when missing:
- **Platform(s)**: where the creators should be active, if not already clear from the request.
- **Content niche / angle**: specific topics, formats, or product fit if the request is too broad to search directly.
- **Creator scale**: follower/subscriber or typical-view ranges sized for that niche and budget (do not reuse one fixed tier ladder across every vertical).
- **Audience language / region**: when target market or language matters.
- **Collaboration goal**: e.g., breakout viral reach, steady niche authority, UGC/sponsorship, or editorial/interview fit (only when it changes who to pick).

**Do NOT ask:**
- Do not ask follower tiers or enforce viral/outlier thresholds when searching for specialist creators in a tiny niche (strict caps filter out most relevant people).
- Do not re-ask niche or platform when the user already gave reference creators or channels to match.
- Do not ask for list size up front (default to a fast calibration batch unless the user asks for more).

## 2. Outlier Scoring & Qualification Rules
- **Outlier Score**: `Outlier Score = recent hit views / median views of >= 8 baseline posts`.
  - Exclude pinned posts, posts older than 6 months, and brand-new posts under 2 days (views not settled) from the baseline median.
  - Flag creators with `Outlier Score >= 3.0` as strong breakout momentum, and note steady high-median creators separately from one-off viral spikes.
- **Content-first verification**: Read actual recent video titles/posts to confirm niche fit; bio keywords alone are insufficient.
- **Contact path**: Check channel About page, link-in-bio, personal website, and newsletter footer for business/sponsorship emails. Label talent-agency contacts as indirect.

## 3. Dynamic Table Columns (`okou people list create`)
Use `skillSlug: "creator-sourcing"`, `recommendedAction: "outreach_email"`, and adapt the columns to the platform and request (for example):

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
