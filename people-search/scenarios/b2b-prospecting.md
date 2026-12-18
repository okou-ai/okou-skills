# Scenario Playbook: B2B Prospecting & Buyer-Signal Discovery

## When to use
Use this playbook when the user is looking for B2B customers, sales prospects, partnership decision-makers, or accounts showing active buying intent.

## 1. Clarify Only When Key Info Is Missing (`okou people form create`)
Skip the form and start searching immediately if the user already gave enough direction to identify the right companies and roles.

Only send a short form (2–4 fields max, with pre-filled defaults) when missing details would send the search in the wrong direction. **Design the fields and options dynamically for the user's specific industry and offer — do not copy a fixed template.**

Typical gaps worth checking when missing:
- **What they are offering**: ask only if they ask for "potential customers" without saying what they sell or who buys it.
- **Target company profile**: whatever best narrows this segment — e.g. industry/vertical, company headcount, revenue/store scale, platform/business model, or funding stage. Choose ranges that fit the segment instead of fixed buckets.
- **Target roles**: roles that actually buy or own this problem in that industry (e.g., Head of Merchandising for retail, VP Engineering for devtools, Practice Owner for clinics).
- **Geography / language**: country, region, or market when relevant.

**Do NOT ask:**
- Do not ask about company profile, size, or region when the user already named specific target companies.
- Do not ask for list size up front (default to a fast 5–10 calibration sample unless the user asks for a larger batch).
- Do not add speculative signal checkboxes (e.g., hiring, tech stack) unless the user asked for signal-driven prospecting.

## 2. High-Signal Discovery Rules
- **Hiring-post intent first**: Active job postings are one of the highest-precision public buying signals (a company hiring for a problem has confirmed budget and urgency). Quote the exact role/posting in `evidence`.
- **Stale funding check**: Do not treat funding rounds older than 18 months as a "recent funding" signal unless paired with a fresh expansion signal.
- **Role fallback ladder**: When the exact target title is missing at a qualifying account, fall back cleanly by company size:
  - `< 50` employees: Founder / CEO / CTO
  - `50–250` employees: VP / Head of Function
  - `250+` employees: Director / Senior Manager owning the specific team
- **Do not assume missing facts**: Never assume an unverified attribute is satisfied; record missing details explicitly as unconfirmed gaps. Skip placeholder employers (`Stealth`, `Self-employed`, `Freelance`) unless the user specifically wants them.

## 3. Dynamic Table Columns (`okou people list create`)
Use `skillSlug: "b2b-prospecting"`, `recommendedAction: "outreach_email"`, and adapt the columns to what matters for the request (for example):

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
