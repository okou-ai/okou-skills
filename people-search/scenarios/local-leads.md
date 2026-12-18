# Scenario Playbook: Local Business & SMB Leads

## When to use
Use this playbook when finding local service businesses, clinics, restaurants, agencies, or SMB owners in specific cities or regions.

## 1. Clarify Only When Key Info Is Missing (`okou people form create`)
Skip the form and start searching immediately if the user already specified the business category and city/area (along with any filter they care about, such as missing websites).

Only send a short form (2–4 fields max, with pre-filled defaults) when key targeting details are missing. **Design the fields and options dynamically for the trade and what the user offers — do not copy a fixed template.**

Typical gaps worth checking when missing:
- **Business category / trade**: when the request is too broad (e.g., "local businesses").
- **Target city, neighborhood, or region**: especially when a city name is ambiguous without state or country.
- **Qualifying angle / what the user offers**: only if unclear what makes a business worth contacting (e.g., missing/outdated website, low rating, no online booking, independent vs chain).
- **Contact goal**: business phone/website only vs owner/manager contact, when ambiguous.

**Do NOT ask:**
- Do not re-ask qualifying filters (e.g., missing website, rating threshold) when the user already stated the criterion they want.
- Do not ask for criteria that cannot be reliably checked from public listings (e.g., private revenue or owners' personal phone numbers).
- Do not ask for list size up front (default to a fast calibration batch unless the user asks for more).

## 2. Qualification Rules
- **Verify active operation**: Confirm recent reviews or active listings so closed businesses are excluded.
- **Opportunity gap evidence**: If filtering for website or booking gaps, verify the website directly and note the exact gap (e.g., broken mobile layout, no booking CTA, Facebook-only page).
- **Owner attribution**: When finding the owner or general manager, verify from the About page, state business filings, or LinkedIn rather than guessing.

## 3. Dynamic Table Columns (`okou people list create`)
Use `skillSlug: "local-leads"`, `recommendedAction: "export_csv"`, and adapt the columns to the request (for example):

```json
[
  { "key": "category", "label": "Category", "type": "badge", "visible": true },
  { "key": "rating", "label": "Rating", "type": "number", "sortable": true, "visible": true },
  { "key": "reviews", "label": "Reviews", "type": "number", "sortable": true, "visible": true },
  { "key": "opportunity_gap", "label": "Opportunity", "type": "signal", "visible": true },
  { "key": "website", "label": "Website", "type": "link", "visible": true },
  { "key": "phone", "label": "Phone", "type": "text", "visible": true }
]
```

## 4. Row Quality & Deduplication
- Set `dedupeKey` to canonical website domain or `business_name|city_normalized`.
