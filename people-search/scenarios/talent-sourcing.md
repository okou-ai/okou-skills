# Scenario Playbook: Talent & Recruiting Sourcing

## When to use
Use this playbook when sourcing engineering, product, design, research, or executive candidates for a role — or when mapping recruiters and hiring managers from a job description.

## 1. Propose Candidate Persona & Confirm Key Levers in Chat
Skip this step and start searching immediately if the user already provided a full job description, concrete role + skills + location criteria, a specific job posting to find the recruiter or hiring manager, or asked to run right away.

When the user gives a broad hiring goal or company/team context without locked screening criteria:
1. **Research lightly first**: understand the team, technical domain and comparable peer organizations before proposing a profile.
2. **Present a concrete Candidate Persona in chat**:
   - Core role scope and verifiable work/artifacts that prove fit (repos, papers, shipped systems, portfolios);
   - Priority target backgrounds/peer companies (P0 / P1) and exclusions;
   - Proposed criteria: domain/technical skills, level/scope, location/remote/timezone and search terms.
3. **Confirm 2–4 key levers directly in chat (no `okou chat form`)**: right below the Persona, ask if it looks right and list the key dimensions to confirm or tweak with your recommended defaults stated inline, inviting the user to approve or adjust in chat.

Key levers to confirm when not already locked:
- **For candidate sourcing**: target role/function and scope (or seniority when applicable), key domain or technical skills, location/remote/timezone requirements and any preferred background (e.g., open-source/papers, peer companies, industry experience).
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

## 3. Quality & Deduplication
- Deduplicate people by canonical LinkedIn or GitHub profile URL.
- Support each key requirement with a direct source link and short quote from the person's work or profile.
