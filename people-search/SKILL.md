---
name: people-search
description: >-
  Find and verify people who meet the user's requirements, enrich lists with public evidence and verified work emails, deliver a private People page, export to Google Sheets or CSV, or keep finding new matches on a schedule.
---

# People Search

Find people who meet the user's requirements using public evidence and task-relevant profile details. Prioritize a verified professional email for each person. Keep qualified people even when no contact details can be found.

## Main flow

1. **Align on goal and Target Persona.** Wait for the user's reply whenever the goal or target persona still needs alignment. Skip straight to step 2 if the user wants to verify or enrich specific people, locked concrete criteria, asked to start immediately, or triggered a scheduled run.
2. **Search, verify, and enrich.** Deduplicate matches. You must make every effort to provide [usable contact details](#contacts) for every selected person, even if the user hasn't explicitly asked for them. Before delivery, follow up on other missing details that matter to the user.
3. **Deliver.** Share a concise summary table, coverage/gaps notes, and a private read-only [People page](references/people-artifact.md) (`sequence: null`). Unless the user asked for list-only, research-only, or opted out of outreach, transition directly into `people-outreach` Step 1 (recipient recommendation and timing choice) in the same reply.

- **Scope boundary:** Never draft emails, access mailboxes, or create outreach workflows inside this skill.
- **Scheduled runs:** On a triggered search run, execute only [One search run](references/continuous-search.md#one-search-run) once without accessing mail, asking setup questions, or creating another workflow.

### Quick references

| Need | Guide |
| --- | --- |
| Customer prospecting / B2B leads | [scenarios/b2b-prospecting.md](scenarios/b2b-prospecting.md) |
| Finding creators / KOLs | [scenarios/creator-sourcing.md](scenarios/creator-sourcing.md) |
| Hiring / talent sourcing | [scenarios/talent-sourcing.md](scenarios/talent-sourcing.md) |
| Finding investors / founders | [scenarios/investor-sourcing.md](scenarios/investor-sourcing.md) |
| Local businesses / SMB leads | [scenarios/local-leads.md](scenarios/local-leads.md) |
| Platform tools, pagination & email waterfall | [references/tool-evidence.md](references/tool-evidence.md) |
| Create or refresh the private People page | [references/people-artifact.md](references/people-artifact.md) |
| Export to Google Sheets or CSV | [references/save-results.md](references/save-results.md) |
| Schedule recurring continuous search | [references/continuous-search.md](references/continuous-search.md) |

## Align on goal and target persona before searching

**Start searching immediately** when the user wants to verify or enrich specific people, locked concrete criteria, asked to start right away, or triggered a scheduled run (apply the matching scenario playbook).

Otherwise, align on the Target Persona in plain chat before bulk sourcing—**help the user decide rather than deciding for them**:

- **Align on direction first.** If context is missing, ask briefly what this search is for. If a company, product, or URL is given, research it first; whenever there are multiple ways to target people for it and the user hasn't chosen one, share a brief takeaway, lay out a few distinct directions, and let the user pick.
- **Propose the Target Persona once the direction is clear** (from the user's ask, reference examples, or after picking a direction above). Guided by the matching scenario playbook, draft a concise Persona in the user's language (who fits, priorities/exclusions, screening signals, optional examples) with defaults for open levers (respecting "Do NOT ask" rules), and wait for confirmation.

Skip whichever step is already answered. Once confirmed, carry the agreed Persona into step 2 and the People page's `persona` section without extra rounds or unrequested restrictions.

## How to work

1. **Plan directions.** Search related role titles, local terms, profiles, original work and organization pages. Exclude past results when finding more people. When filling gaps, keep the same people and reuse verified facts.
2. **Search and skim:** Skim titles, links, and snippets first; open full pages only for promising matches. For large API responses, `python3 "$S/scripts/compact.py" call <tool> '<input JSON>'` keeps output concise and lets you inspect specific items (`--item <n> --terms '...'`) without dumping raw JSON.
3. **Confirm with public evidence:** Count a person only when public evidence proves each hard requirement—including organization-level criteria (the person's own profile counts when describing their current role). A title or keyword alone is not enough. Keep the link and a short supporting quote; list partially verified prospects separately as leads with what is missing.
4. **Track coverage.** Paid tools bill per record or page. Start around 10 records where possible. Count distinct qualified people toward the user's target. While short, follow promising pages or change sources within budget. Stop looking for new people when you reach the target or sources run dry. Distinguish failed searches from empty results.

## Tools

Run `okou data tools` and `okou data describe <tool>` before use. See [tool guidance](references/tool-evidence.md) for platform inputs, saved jobs and email lookup. When reading the hosted guide, fetch needed files relative to it and preserve the folder structure under `$S`.

| To | Use |
| --- | --- |
| Find people from a description | `people_search`, `people_search_semantic` |
| Filter people by exact criteria | `people_search_structured` (bills per record, pages via `scrollToken`), `contact_search` (previews only) |
| Find people through their work | `web_search` |
| Find people through social posts or comments | [Threads search, LinkedIn posts and comments, other platforms](references/tool-evidence.md#platform-tools) |
| Read a profile or page | `linkedin_profile`, `web_contents` (1–20 URLs), `web_scrape` |
| Find organizations | `company_search`, `company_profile` |
| Enrich one selected person | `contact_enrich` (selected people only) |
| Company inbox / dept lead / reverse lookup | `company_email_search`, `decision_maker_search`, `email_reverse_lookup` |
| Resolve work emails in batch | `scripts/work_emails.py` (see [Contacts](#contacts)) |

## Profiles

Capture the specifics that help the user compare and reach each person—actual work, outcomes, scope, numbers, and links—preferring the person's own account (talks, posts, repos, interviews) over generic labels. Separate personal contributions from team/company results, keep current and past roles distinct, and mark gaps clearly without dropping a qualified person.

## Contacts

Respect opt-outs and contact budgets throughout. Start with published professional, booking or agency emails on current pages, bios or papers. Identify shared inboxes and agencies. Never guess addresses.

1. **Verify published addresses** once per batch using `$S` (this skill's folder): `python3 "$S/scripts/check_emails.py" people.md --fix > checks.json`. Only `valid` settles a verified address; `accept_all`, `unknown`, or unchecked stays unverified; invalid addresses are removed.
2. **Run the [work email waterfall](references/tool-evidence.md#work-email-waterfall)** once for selected people with a confirmed name and employer domain who still need an email. Use `python3 "$S/scripts/work_emails.py" selected.json checks.json`. Never upload private lists or notes.
3. **Follow up before delivery.** For each person without a verified email, [pursue other credible leads](references/tool-evidence.md#review-missing-contacts) such as their professional profile, staff directory or agency page. Resolve `reviewEmail` candidates before counting them as verified. Label unverified addresses clearly.
4. **Provide an alternative.** If you can't verify an email, find and include the best available public way to reach that person, such as a contact form, booking page or professional profile that accepts messages. If none can be found, say so. Outreach requires separate approval.

## Deliver

- **Private People page (default for multiple people):** Once a shortlist of multiple people is settled—on the first pass or after expanding an earlier lookup (e.g., “any more?”)—render and deliver a private read-only [People page](references/people-artifact.md) (`sequence: null`). In chat, share a concise summary table (ranked by relevance with key evidence links and contacts), coverage/gaps notes, any unconfirmed leads, and the exact page URL—no need to duplicate full per-person prose already on the page.
- **Plain text / single-person / fallback:** For a single-person lookup, when page rendering is unavailable, or when the user asks for plain text/Markdown only, provide the summary table plus numbered per-person profiles (put long lists in an attached Markdown file).
- **CSV / Sheets & continuous search:** For CSV from an existing People page, use the page's built-in **Export CSV** by default (see [Save results](references/save-results.md); use CRM columns only for Google Sheets or explicit CRM exports). Start [continuous search](references/continuous-search.md#offer-once) when the user asks for recurring updates.
- **No matches:** Explain the gap and suggest a concrete search adjustment.
- **Start outreach:** Otherwise—unless the user asked for list-only, research-only, or opted out of outreach—read and follow `people-outreach` from its local skill folder or `https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-outreach/SKILL.md`, and complete its Step 1 recipient recommendation and timing choice in this reply.
