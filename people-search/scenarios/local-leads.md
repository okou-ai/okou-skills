# Scenario Playbook: Local Business & SMB Leads

Adapted from local business discovery and website/reputation gap triage playbooks.

## When to use
Use this playbook when finding local service businesses, clinics, restaurants, agencies, or SMB owners in specific cities or regions.

## 1. Dynamic Criteria Form (`okou people form create`)
Generate only unresolved dimensions with pre-filled defaults:

- `category` (`tags`): Business category (e.g., `Dental clinics`, `HVAC contractors`, `Boutique gyms`).
- `cities` (`tags`): Target cities, neighborhoods, or postal codes.
- `opportunity_filter` (`multi_select`): `Missing or outdated website`, `Rating < 4.3`, `High review volume (50+)`, `No online booking`.
- `contact_goal` (`single_select`): `Owner / decision-maker email` (default), `Business phone + website`, `CSV export only`.

## 2. Qualification Rules
- **Verify active operation**: Confirm recent reviews or active listings so closed businesses are excluded.
- **Opportunity gap evidence**: If filtering for website or booking gaps, verify the website directly and note the exact gap (e.g., broken mobile layout, no booking CTA, Facebook-only page).
- **Owner attribution**: When finding the owner or general manager, verify from the About page, state business filings, or LinkedIn rather than guessing.

## 3. Dynamic Table Columns (`okou people list create`)
Use `skillSlug: "local-leads"`, `recommendedAction: "export_csv"`, and columns such as:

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
