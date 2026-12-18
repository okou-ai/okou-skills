# Scenario Playbook: Investor & Founder Discovery

## When to use
Use this playbook when finding angel investors, VC partners, syndicate leads, or early-stage founders launching in a specific sector.

## 1. Clarify Only When Key Info Is Missing (`okou people form create`)
Skip the form and start searching immediately if the user already gave enough direction (e.g., sector + stage + region for investors, or sector/theme for early-stage founders).

Only send a short form (2–4 fields max, with pre-filled defaults) when missing details would pull the wrong kind of investors or founders. **Design the fields and options dynamically for the user's goal — do not copy a fixed template.**

Typical gaps worth checking when missing:
- **When finding investors**: sector/thesis focus, funding stage, geography/market, investor type or check size (angel, syndicate, micro-VC, institutional fund) if it narrows the list, and whether recent active deployment matters.
- **When sourcing early-stage founders**: focus area/sector, geography/market (if any), and any launch or traction angle they care about.

**Do NOT ask:**
- When sourcing **early-stage or stealth founders**, do **NOT** ask about funding stage or check size — early startups rarely have public stage data, so filtering on stage hurts recall.
- Do not ask check size when the user only wants a market map of funds or partners in a sector.
- Do not ask for list size up front (default to a fast calibration batch unless the user asks for more).

## 2. Discovery & Verification Rules
- **Verify active deployment**: For investors, confirm at least one recent deal, board seat, or public thesis statement within the requested activity window. Do not list inactive partners or departed principals as current check-writers.
- **Social-graph & launch signals**: Cross-check founder/KOL followings on X, recent demo-day lists, and public launch threads to surface active angels and early founders before deals hit databases. For stealth/early founders, rely on X bios, launch posts, and company sites first rather than commercial databases that often miss them.
- **Check-writer clarity**: Distinguish Partners/GPs/Angels who lead deals from Associates/Platform roles unless the user explicitly asks for intros via team members.

## 3. Dynamic Table Columns (`okou people list create`)
Use `skillSlug: "investor-sourcing"`, `recommendedAction: "outreach_email"`, and adapt the columns to whether the user is finding investors or founders (for example):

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
