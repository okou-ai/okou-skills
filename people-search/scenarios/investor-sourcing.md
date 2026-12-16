# Scenario Playbook: Investor & Founder Discovery

Adapted from thesis-aligned investor sourcing, KOL social-graph diffing, and early-stage launch discovery playbooks.

## When to use
Use this playbook when finding angel investors, VC partners, syndicate leads, or early-stage founders launching in a specific sector.

## 1. Dynamic Criteria Form (`okou people form create`)
Generate only unresolved dimensions with pre-filled defaults:

- `sector` (`tags`): Target investment sectors (e.g., `AI agents`, `developer tools`, `climate`).
- `stage` (`multi_select`): `Pre-Seed`, `Seed`, `Series A`, `Series B+`, `Angel`.
- `region` (`tags`): Geography or fund focus region.
- `check_size` (`single_select`): `< $250K`, `$250K–$1M`, `$1M–$5M`, `$5M+`, `Flexible`.
- `activity_window` (`single_select`): `Active in last 12 months` (default), `Any recent thesis match`.

## 2. Discovery & Verification Rules
- **Verify active deployment**: Confirm at least one recent deal, board seat, or public thesis statement within the requested activity window. Do not list inactive partners or departed principals as current check-writers.
- **Social-graph & launch signals**: Cross-check founder/KOL followings on X, recent demo-day lists, and public launch threads to surface active angels before deals hit databases.
- **Check-writer clarity**: Distinguish Partners/GPs/Angels who lead deals from Associates/Platform roles unless the user explicitly asks for intros via team members.

## 3. Dynamic Table Columns (`okou people list create`)
Use `skillSlug: "investor-sourcing"`, `recommendedAction: "outreach_email"`, and columns such as:

```json
[
  { "key": "stage", "label": "Stage", "type": "badge", "visible": true },
  { "key": "check_size", "label": "Check Size", "type": "text", "visible": true },
  { "key": "recent_deals", "label": "Recent Deals", "type": "badge", "visible": true },
  { "key": "thesis_signal", "label": "Thesis Signal", "type": "signal", "visible": true },
  { "key": "fund_url", "label": "Firm / Profile", "type": "link", "visible": true }
]
```

## 4. Row Quality & Deduplication
- Set `dedupeKey` to canonical LinkedIn / X URL or `name|firm_domain`.
- Cite the exact portfolio company announcement or thesis post in `evidence[]`.
