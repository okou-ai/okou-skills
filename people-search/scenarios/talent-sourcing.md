# Scenario Playbook: Talent & Recruiting Sourcing

## When to use
Use this playbook when sourcing engineering, product, design, research, or executive candidates for a role — or when mapping recruiters and hiring managers from a job description.

## 1. Clarify Only When Key Info Is Missing (`okou people form create`)
Skip the form and start searching immediately if the user already provided a job description, clear role + skills + location, or a specific job posting to find the recruiter or hiring manager.

Only send a short form (2–4 fields max, with pre-filled defaults) when missing details would pull the wrong level, function, or geography. **Design the fields and options dynamically for the specific role — do not copy a fixed template.**

Typical gaps worth checking when missing:
- **For candidate sourcing**: target role/function and scope (or seniority when applicable), key domain or technical skills, location/remote/timezone requirements, and any preferred background (e.g., open-source/papers, peer companies, industry experience).
- **For finding recruiters / hiring managers from a job**: ask only for the company + role (or job link) if missing, and whether they want the recruiter, the hiring manager, or both.

**Do NOT ask:**
- Do not ask standard seniority tiers (Mid/Senior/Staff) when the user is hiring for a **founding / first-hire / early generalist** role — standard levels do not map cleanly.
- Do not ask compensation or salary ranges unless the user explicitly asks to filter on disclosed pay.
- Do not ask candidate skills, seniority, or source preferences when the user is trying to find the **recruiter or hiring manager** behind a job posting.
- Never ask about protected or sensitive personal attributes (age, gender, ethnicity, nationality, etc.).

## 2. Qualification & Fairness Rules
- **Original work beats keywords**: Prioritize verifiable artifacts (GitHub PRs/repos, published papers, conference talks, launched products) over resume buzzwords.
- **Separate personal vs team achievements**: Attribute specific systems, repos, or metrics to the individual based on public evidence.
- **Strict fairness guardrails**: Evaluate strictly on job-related skills, verifiable experience, and stated role requirements. **Never infer, score, or record protected or sensitive personal attributes** (age, gender, ethnicity, nationality, religion, marital/family status, health, or political views).
- **Missing = gap, never assumed**: If a required skill is not publicly evidenced, mark it clearly as unconfirmed rather than assuming it from an employer name.

## 3. Dynamic Table Columns (`okou people list create`)
Use `skillSlug: "talent-sourcing"`, `recommendedAction: "outreach_email"`, and adapt the columns to the role or lookup type (for example):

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
