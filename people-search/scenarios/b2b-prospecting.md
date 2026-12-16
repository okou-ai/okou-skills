# Scenario Playbook: B2B Prospecting & Buyer-Signal Discovery

Adapted from proven public prospecting playbooks (hiring-intent qualification, role fallback ladders, buying-signal triage, and strict evidence-based qualification).

## When to use
Use this playbook when the user is looking for B2B customers, sales prospects, partnership decision-makers, or accounts showing active buying intent.

## 1. Dynamic Criteria Form (`okou people form create`)
Generate only the fields that are still open after reading the user's message and background context. Pre-fill `defaultValue` with sensible inferences so the user can confirm in one click:

- `target_icp` (`text` or `tags`): Target industries / segments (e.g., `DevTools`, `FinTech`, `B2B SaaS`).
- `company_size` (`multi_select`): `1–50`, `51–200`, `201–1000`, `1000+`.
- `buyer_roles` (`multi_select` or `tags`): e.g., `CTO`, `VP Engineering`, `Head of Growth`, `Founder`.
- `buying_signals` (`multi_select`): `Active hiring for related roles`, `Recent funding (< 12 mo)`, `New leadership hire`, `Product launch / expansion`, `Public tech stack match`.
- `region` (`tags` or `single_select`): Target geography / timezone.
- `sample_size` (`single_select`): `10 (fast calibration)` (default), `25`, `50`.

## 2. High-Signal Discovery Rules
- **Hiring-post intent first**: Active job postings are one of the highest-precision public buying signals (a company hiring for a problem has confirmed budget and urgency). Quote the exact role/posting in `evidence`.
- **Stale funding check**: Do not treat funding rounds older than 18 months as a "recent funding" signal unless paired with a fresh expansion signal.
- **Role fallback ladder**: When the exact target title is missing at a qualifying account, fall back cleanly by company size:
  - `< 50` employees: Founder / CEO / CTO
  - `50–250` employees: VP / Head of Function
  - `250+` employees: Director / Senior Manager owning the specific team
- **Required vs disqualifying separation**: Never assume an unverified attribute is satisfied. Treat missing data as an explicit gap, not a positive match.

## 3. Dynamic Table Columns (`okou people list create`)
Use `skillSlug: "b2b-prospecting"`, `recommendedAction: "outreach_email"`, and columns such as:

```json
[
  { "key": "company_size", "label": "Company Size", "type": "badge", "visible": true },
  { "key": "buying_signal", "label": "Buying Signal", "type": "signal", "visible": true },
  { "key": "funding_stage", "label": "Stage", "type": "badge", "visible": true },
  { "key": "fit_score", "label": "Fit Score", "type": "number", "sortable": true, "visible": true },
  { "key": "company_site", "label": "Website", "type": "link", "visible": true }
]
```

## 4. Row Quality & Deduplication
- Set `dedupeKey` to canonical LinkedIn profile URL or `work_email` (lowercased) or `name|company_domain`.
- Populate `whyMatch` (ICP + role fit) and `whyNow` (specific dated buying signal).
- Attach at least one verifiable URL + short quote in `evidence[]`.
