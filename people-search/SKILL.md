---
name: people-search
description: >-
  Find and verify people who meet the user's requirements, enrich lists with public evidence and verified work emails, deliver a private People page, export to Google Sheets or CSV, or keep finding new matches on a schedule.
---

# People Search

Find people who meet the user's requirements using public evidence, task-relevant profile details, and public professional contacts. Delivering an email is best-effort: by default, try to find a verified professional email for each selected person via the [work email waterfall](references/tool-evidence.md#work-email-waterfall), and keep qualified people even when no email is found.

## Main flow

1. **Align on Target Persona (plain chat, no `okou chat form`).** Skip straight to step 2 if the user gave specific names/list, locked concrete criteria, asked to start immediately, or triggered a scheduled run.
2. **Search, verify, and enrich.** Search with a single agent or parallel subagents, then run [Contacts](#contacts) once (`check_emails.py` + `work_emails.py`).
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

## Align on target persona before searching

Read the request and relevant context first. **Start searching immediately** when the user gave specific names/list, locked the hard criteria, asked to start right away, or triggered a scheduled run (still apply the matching scenario playbook).

If the user gave no topic, product, or goal yet, ask one brief question in chat for what they are looking for or their URL.

Otherwise—when given a product/company URL, business goal, or broad category—propose a researched Target Persona before launching bulk sourcing:
1. **Light background research:** Read any shared URL/brief and run 1–2 quick `web_search` lookups to understand the niche. Do not launch bulk sourcing or paid email lookups yet.
2. **Present a concise Target Persona in chat** (in the user's language, tailored with the matching scenario playbook): core persona, priority segments (P0/P1) and exclusions, key screening criteria, and optionally 2–3 benchmark examples.
3. **Confirm 2–4 key levers in chat (no `okou chat form`):** Right below the Persona, state your recommended defaults inline for the 2–4 highest-impact constraints so the user can reply "OK" or tweak naturally. Follow the scenario playbook's "Do NOT ask" rules, then wait.
4. **Lock and carry forward:** Apply the confirmed Persona to the search and carry it into the People page's `persona` section without adding extra restrictions the user didn't ask for.

## Search mode: Single agent vs. parallel search

Choose based on expected breadth, not a fixed headcount:
- **Single agent:** For focused searches, small lists, named-person verification/enrichment, or when subagents are unavailable.
- **Parallel search:** For broader coverage when subagents are available, launch **2 parallel finder subagents** on complementary starting routes (adapted from the table below). Pass each finder the confirmed criteria, any prior exclusions, and its starting route; let each return verified people with evidence links and quotes. Deduplicate their results, enrich missing profile details (in parallel if large), and run [Contacts](#contacts) **once** as coordinator before delivering.

| Request | Route 1 starts from | Route 2 starts from |
| --- | --- | --- |
| Creators, writers, educators | Platforms where their work lives (video, podcast, social, blog in target language) | Articles, portfolios, publisher/agency/award listings naming creators |
| Investors | Funding announcements and deal records for sector, stage, region | Firm team/thesis pages, investor profiles, portfolio lists |
| Experts, researchers, trainers | Papers, reports, talks, courses, datasets, project pages | Organizations, programs, case studies, events naming practitioners |
| Candidates for hire | Original work (repos, papers, case studies, talks) | Professional-profile search by role, skill, location |
| Customers, partners, B2B leads | Qualifying organizations (case studies, customer lists, news), then role owners | Professional-profile search by role, industry, region |

## How to work

1. **Plan directions:** Map role titles/synonyms (including local languages), target orgs, publications, platforms, and regions. Exclude previously delivered people on follow-ups.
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

Delivering an email is best-effort: by default, try to find a verified professional email for each confirmed person, and keep qualified people even when none is found. Start with published professional, business, booking, or agency emails on current pages, bios, or papers (note when an address is an agency or shared inbox). Never guess addresses or seek private personal phones/emails.

1. **Verify published addresses** once per batch using `$S` (this skill's folder): `python3 "$S/scripts/check_emails.py" people.md --fix > checks.json`. Only `valid` settles a verified address; `accept_all`, `unknown`, or unchecked stays unverified; invalid addresses are removed.
2. **Run the [work email waterfall](references/tool-evidence.md#work-email-waterfall)** once for selected people still missing a verified email who have a confirmed name and current employer domain (unless the user opted out or budget limits apply): `python3 "$S/scripts/work_emails.py" selected.json checks.json`. Never upload private lists or notes.
3. **Keep unverified addresses clearly labeled** and include alternative public channels (contact page, booking form, LinkedIn) when unresolved. Actual outreach requires separate user approval.

## Deliver

- **Private People page (default for multiple people):** Once a shortlist of multiple people is settled—on the first pass or after expanding an earlier lookup (e.g., “any more?”)—render and deliver a private read-only [People page](references/people-artifact.md) (`sequence: null`). In chat, share a concise summary table (ranked by relevance with key evidence links and contacts), coverage/gaps notes, any unconfirmed leads, and the exact page URL—no need to duplicate full per-person prose already on the page.
- **Plain text / single-person / fallback:** For a single-person lookup, when page rendering is unavailable, or when the user asks for plain text/Markdown only, provide the summary table plus numbered per-person profiles (put long lists in an attached Markdown file).
- **CSV / Sheets & continuous search:** For CSV from an existing People page, use the page's built-in **Export CSV** by default (see [Save results](references/save-results.md); use CRM columns only for Google Sheets or explicit CRM exports). Start [continuous search](references/continuous-search.md#offer-once) when the user asks for recurring updates.
- **No matches:** Explain the gap and suggest a concrete search adjustment.
- **Start outreach:** Otherwise—unless the user asked for list-only, research-only, or opted out of outreach—read and follow `people-outreach` from its local skill folder or `https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-outreach/SKILL.md`, and complete its Step 1 recipient recommendation and timing choice in this reply.
