# Scenario Playbook: B2B Prospecting & Buyer-Signal Discovery

## When to use
Use this playbook when the user is looking for B2B customers, sales prospects, partnership decision-makers, or accounts showing active buying intent.

## 1. Propose Buyer Persona & Confirm Key Levers (`okou chat form`)
Skip this step and start searching immediately if the user already locked concrete target companies or full hard criteria (segment, size, geography, roles and exclusions), or asked to run right away.

When the user gives a product/company URL, offering description or broad prospecting brief:
1. **Research lightly first**: inspect the user's site/brief (plus 1–2 quick `web_search` lookups if needed) to understand what they sell, who buys it and where their angle fits best. Do not launch bulk sourcing or paid email lookups yet.
2. **Present a concrete Buyer Persona (ICP) in chat**:
   - One-sentence core buyer profile and value angle;
   - Priority customer segments (P0 / P1) and clear exclusions (e.g., pure distributors, competitors, or oversized incumbents already touched);
   - Proposed screening table: geography, company size/stage, core traits, high-intent buying signals, target buyer roles and English/local search keywords;
   - Optionally 2–3 representative benchmark companies to calibrate direction.
3. **Attach a short confirmation form (2–4 fields max)** with recommended `default` values pre-filled from the Buyer Persona above so the user can approve in one click or adjust key levers. **Design the fields and options dynamically for the user's specific industry and offer — do not copy a fixed template.**

Key levers to confirm when not already locked:
- **What they are offering**: ask only if they asked for "potential customers" without sharing any product, URL or value proposition.
- **Target company profile**: whatever best narrows this segment — e.g., industry/vertical, company headcount, revenue/store scale, platform/business model or funding stage. Choose ranges that fit the segment instead of fixed buckets.
- **Target roles**: roles that actually buy or own this problem in that industry (e.g., Head of Merchandising for retail, VP Engineering for devtools, Practice Owner for clinics).
- **Geography / market**: country, region or language market.

**Do NOT ask:**
- Do not ask about company profile, size, or region when the user already named specific target companies.
- Do not ask for list size up front (default to a fast 5–10 calibration sample unless the user asks for a larger batch).
- Do not add speculative signal checkboxes (e.g., hiring, tech stack) unless the user asked for signal-driven prospecting.

## 2. High-Signal Discovery Rules
- **Hiring evidence**: Cite the active job and the responsibility that matches the offer. Hiring can indicate a need. It does not establish purchasing intent, budget or urgency.
- **Stale funding check**: Do not treat funding rounds older than 18 months as a "recent funding" signal unless paired with a fresh expansion signal.
- **Role fallback ladder**: When the exact target title is missing at a qualifying account, fall back cleanly by company size:
  - `< 50` employees: Founder / CEO / CTO
  - `50–250` employees: VP / Head of Function
  - `250+` employees: Director / Senior Manager owning the specific team
- **Do not assume missing facts**: Never assume an unverified attribute is satisfied; record missing details explicitly as unconfirmed gaps. Skip placeholder employers (`Stealth`, `Self-employed`, `Freelance`) unless the user specifically wants them.

### Buying signals

When the brief calls for buying signals, combine the category or competitor with language a buyer would use to ask for alternatives, switch providers or describe a specific problem. Use `web_search` with recency filters for public discussions, careers pages and news. Check `linkedin_company_posts` for known companies. Open the original source, check the date and exclude vendor pitches, reposts and stale events.

Group independent signals by company. Prioritize explicit recent requests over indirect clues like hiring or financing. Trace the relevant function to a current owner and show the dated evidence separately from the inference. Keep an unattributed discussion as a research lead. Never guess the author's employer. On [repeat searches](../references/continuous-search.md), compare event dates and source URLs so the same announcement does not create fresh leads.

## 3. Quality & Deduplication
- Deduplicate people by canonical LinkedIn URL, verified work email, or `name + company domain`.
- State clearly why each person fits (company/role fit plus any dated buying signal) with a verifiable source URL and short quote.
