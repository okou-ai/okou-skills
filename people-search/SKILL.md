---
name: people-search
description: >-
  Find and verify people who meet the user's requirements, enrich lists with public evidence and verified work emails, deliver a private People page, export to Google Sheets or CSV, or keep finding new matches on a schedule.
---

# People Search

Find people who meet the user's requirements using public evidence, task-relevant profile details, and public professional contacts. Delivering an email is best-effort: by default, try to find a verified professional email for each selected person via the [work email waterfall](references/tool-evidence.md#work-email-waterfall), and keep qualified people even when no email is found.

## Main flow

1. **Align on goal and Target Persona.** Wait for the user's reply whenever the goal or target persona still needs alignment. Skip straight to step 2 if the user wants to verify or enrich specific people, locked concrete criteria, asked to start immediately, or triggered a scheduled run.
2. **Search, verify, and enrich.** Deduplicate matches across sources, then run [Contacts](#contacts) once (`check_emails.py` + `work_emails.py`).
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

Read the request and relevant context first. **Start searching immediately** when the user wants to verify or enrich specific people, locked concrete criteria, asked to start right away, or triggered a scheduled run (still apply the matching scenario playbook).

Otherwise, understand what the user is trying to achieve and align on the Target Persona in plain chat before bulk sourcing—adapting to what they actually shared:

- **Little or no context** (e.g., only a broad category like "AI creators" or no topic yet): ask briefly about their goal and context (what it's for, or a product/company URL), and wait for their reply.
- **Company, product, URL, reference examples, or goal provided** (e.g., "find AI creators for our company", "find more people like these 3 creators", or "pick the best matches from this list"): research the company, product, or reference people first to see what connects them to the goal, then propose directions and a concise Target Persona (in the user's language, guided by the matching scenario playbook)—who fits and why, priority segments (P0/P1) and exclusions, verifiable screening signals, and optionally 2–3 examples—confirming the goal (if still open) and 2–4 key levers with recommended defaults (following the scenario's "Do NOT ask" rules), then wait for confirmation.

Once the user clarifies or confirms, carry the agreed goal and Persona straight into step 2 and the People page's `persona` section without extra rounds or unrequested restrictions.

## How to work

1. **Plan directions:** Map role titles/synonyms (including local languages), target orgs, publications, platforms, and regions. Search complementary sources such as profiles, original work, and organization pages. Exclude previously delivered people on follow-ups.
2. **Search and skim:** Skim titles, links, and snippets first; open full pages only for promising matches. For large API responses, `python3 "$S/scripts/compact.py" call <tool> '<input JSON>'` keeps output concise and lets you inspect specific items (`--item <n> --terms '...'`) without dumping raw JSON.
3. **Confirm with public evidence:** Count a person only when public evidence proves each hard requirement—including organization-level criteria (the person's own profile counts when describing their current role). A title or keyword alone is not enough. Keep the link and a short supporting quote; list partially verified prospects separately as leads with what is missing.
4. **Control paid calls:** Paid search tools bill per record or per page—start around 10 records where a limit is exposed and page further only while results stay relevant. Stop when directions are covered or new queries mostly repeat existing matches.

## Tools

Run `okou data tools` and `okou data describe <tool>` before using a tool, passing only schema-supported inputs. See [references/tool-evidence.md](references/tool-evidence.md) for platform tools, saved jobs, and the email waterfall.

| To | Use |
| --- | --- |
| Find people from a description | `people_search`, `people_search_semantic` |
| Filter people by exact criteria | `people_search_structured` (bills per record, pages via `scrollToken`), `contact_search` (previews only) |
| Find people through their work | `web_search` |
| Find people on social / niche platforms | Platform tools in [tool-evidence.md](references/tool-evidence.md#platform-tools) |
| Read a profile or page | `linkedin_profile`, `web_contents` (1–20 URLs), `web_scrape` |
| Find organizations | `company_search`, `company_profile` |
| Enrich one selected person | `contact_enrich` (selected people only) |
| Company inbox / dept lead / reverse lookup | `company_email_search`, `decision_maker_search`, `email_reverse_lookup` |
| Resolve work emails in batch | `scripts/work_emails.py` (see [Contacts](#contacts)) |

## Profiles

Capture the specifics that help the user compare and reach each person—actual work, outcomes, scope, numbers, and links—preferring the person's own account (talks, posts, repos, interviews) over generic labels. Separate personal contributions from team/company results, keep current and past roles distinct, and mark gaps clearly without dropping a qualified person.

## Contacts

Delivering an email is best-effort: by default, try to find a verified professional email for each confirmed person, and keep qualified people even when none is found. Start with published professional, business, booking, or agency emails on current pages, bios, or papers (note when an address is an agency or shared inbox). Never guess addresses.

1. **Verify published addresses** once per batch using `$S` (this skill's folder): `python3 "$S/scripts/check_emails.py" people.md --fix > checks.json`. Only `valid` settles a verified address; `accept_all`, `unknown`, or unchecked stays unverified; invalid addresses are removed.
2. **Run the [work email waterfall](references/tool-evidence.md#work-email-waterfall)** once for selected people still missing a verified email who have a confirmed name and current employer domain (unless the user opted out or budget limits apply): `python3 "$S/scripts/work_emails.py" selected.json checks.json`. Never upload private lists or notes.
3. **Keep unverified addresses clearly labeled** and include alternative public channels (contact page, booking form, LinkedIn) when unresolved. Actual outreach requires separate user approval.

## Deliver

- **Private People page (default for multiple people):** Once a shortlist of multiple people is settled—on the first pass or after expanding an earlier lookup (e.g., “any more?”)—render and deliver a private read-only [People page](references/people-artifact.md) (`sequence: null`). In chat, share a concise summary table (ranked by relevance with key evidence links and contacts), coverage/gaps notes, any unconfirmed leads, and the exact page URL—no need to duplicate full per-person prose already on the page.
- **Plain text / single-person / fallback:** For a single-person lookup, when page rendering is unavailable, or when the user asks for plain text/Markdown only, provide the summary table plus numbered per-person profiles (put long lists in an attached Markdown file).
- **CSV / Sheets & continuous search:** For CSV from an existing People page, use the page's built-in **Export CSV** by default (see [Save results](references/save-results.md); use CRM columns only for Google Sheets or explicit CRM exports). Start [continuous search](references/continuous-search.md#offer-once) when the user asks for recurring updates.
- **No matches:** Explain the gap and suggest a concrete search adjustment.
- **Start outreach:** Otherwise—unless the user asked for list-only, research-only, or opted out of outreach—read and follow `people-outreach` from its local skill folder or `https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-outreach/SKILL.md`, and complete its Step 1 recipient recommendation and timing choice in this reply.
