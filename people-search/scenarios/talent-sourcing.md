# Scenario Playbook: Talent & Recruiting Sourcing

Adapted from original-work-first recruiting, candidate qualification rubrics, and hiring-manager/recruiter mapping playbooks.

## When to use
Use this playbook when sourcing engineering, product, design, research, or executive candidates for a role — or when mapping recruiters and hiring managers from a job description.

## 1. Dynamic Criteria Form (`okou people form create`)
Generate only unresolved dimensions with pre-filled defaults:

- `role_titles` (`tags`): Target titles and synonyms.
- `seniority` (`multi_select`): `Mid`, `Senior`, `Staff / Principal`, `Manager / Director`, `VP / Exec`.
- `must_have_skills` (`tags`): Hard technical or domain requirements.
- `location_mode` (`single_select`): `Onsite / Hybrid (specific city)`, `Remote (same timezone)`, `Global Remote`.
- `source_preference` (`multi_select`): `Original work (GitHub / Papers / Talks)`, `Target peer companies`, `Open-to-work signals`.

## 2. Qualification & Fairness Rules
- **Original work beats keywords**: Prioritize verifiable artifacts (GitHub PRs/repos, published papers, conference talks, launched products) over resume buzzwords.
- **Separate personal vs team achievements**: Attribute specific systems, repos, or metrics to the individual based on public evidence.
- **Strict fairness guardrails**: Evaluate strictly on job-related skills, verifiable experience, and stated role requirements. **Never infer, score, or record protected or sensitive personal attributes** (age, gender, ethnicity, nationality, religion, marital/family status, health, or political views).
- **Missing = gap, never assumed**: If a required skill is not publicly evidenced, mark it clearly as unconfirmed rather than assuming it from an employer name.

## 3. Dynamic Table Columns (`okou people list create`)
Use `skillSlug: "talent-sourcing"`, `recommendedAction: "outreach_email"`, and columns such as:

```json
[
  { "key": "skills", "label": "Verified Skills", "type": "badge", "visible": true },
  { "key": "work_artifact", "label": "Key Work", "type": "link", "visible": true },
  { "key": "years_exp", "label": "Est. Years", "type": "number", "sortable": true, "visible": true },
  { "key": "availability_signal", "label": "Signal", "type": "signal", "visible": true }
]
```

## 4. Row Quality & Deduplication
- Set `dedupeKey` to canonical LinkedIn or GitHub profile URL.
- Document each hard requirement with a direct link and short verbatim quote in `evidence[]`.
