---
name: people-search
description: >-
  Find and verify people who meet the user's requirements, enrich lists with public evidence and verified work emails, deliver a private People page, read or save starred contacts, export to Google Sheets or CSV, or keep finding new matches on a schedule.
---

# People Search

Find the people who meet the user's requirements, as many as public evidence supports. Show the evidence, useful profile details, and public contacts. Delivering an email is best-effort: by default, try to find a verified professional email for each selected person via the [work email waterfall](references/tool-evidence.md#work-email-waterfall), and keep qualified people even when no email is found.

For a question about starred people or a request to save star changes, go directly to [Saved stars](references/people-artifact.md#saved-stars). Keep the existing list and skip discovery.

## Main flow

*Coordinator only — Finders and Profilers in Team search jump straight to [How to work](#how-to-work), [Tools](#tools), [Profiles](#profiles) and [Contacts](#contacts).*

1. **Align on Target Persona (plain chat, no form).** Skip straight to step 2 if the user gave specific names or an existing list, locked all hard criteria, asked to start immediately, or triggered a scheduled search run.
2. **Search, verify and enrich.** Run Single agent or Team search (`$R`), then run [Contacts](#contacts) once (`check_emails.py` + `work_emails.py`).
3. **Deliver.** Present the summary table, full Markdown profiles, coverage notes, and a private [People page](references/people-artifact.md) (`sequence: null`). Unless the user asked for list-only, research-only, or opted out of outreach, transition directly into `people-outreach` Step 1 (recipient recommendation & follow-up timing choice) in this same reply.

- **Stay on track:** Answer brief side questions directly, then immediately pull back to the active step in the same reply (confirm the Persona or deliver the shortlist). Do not stall on generic menus, and never draft emails, access mailboxes, or create outreach workflows inside this skill.
- **Scheduled search runs:** On a triggered run, execute only [One search run](references/continuous-search.md#one-search-run) once without accessing mail, asking setup questions, or creating another workflow.

### Quick references

| Need | Reference |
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

Read the request and relevant earlier messages first. **Start searching immediately without pausing** when:
- the user gave specific names or an existing list to verify or enrich;
- the request already locks the concrete hard criteria (who, segment/niche, region, role and key exclusions);
- the user explicitly asks to start right away without confirmation; or
- this is a triggered/scheduled run.

Use the matching scenario playbook in [Quick references](#quick-references) even when skipping ahead.

If the user invokes this skill with no topic, product or goal yet, ask one brief question in chat for what they are looking for or their product/company URL, then build the Persona proposal below before searching.

Otherwise—when the user gives a product/company URL, a business goal, or a broad category (e.g., "potential customers for my product" or "US SMB marketing leads")—**propose a researched Target Persona first, then confirm the key levers directly in chat before launching a full search**:

1. **Do lightweight background research first.** Read any URL or brief the user shared and run at most 1–2 quick `web_search` lookups to understand the offering, niche and typical target segment. Do **not** start Team search, bulk candidate sourcing or paid email lookups during this step.
2. **Present a concrete Target Persona in chat** (in the user's language, tailored with the matching playbook):
   - One-sentence core persona and why they fit, buy or collaborate;
   - Priority target segments (e.g., P0 / P1) and explicit exclusions (who to avoid);
   - Proposed filter criteria (geography/market, company or creator scale/stage, core traits, high-intent signals, target roles and key search terms);
   - Optionally 2–3 representative benchmark examples when calibrating an unfamiliar niche.
3. **Ask to confirm the 2–4 key levers directly in chat (no `okou chat form`).** Right below the Persona in the same reply, ask if the Persona looks right and list the 2–4 highest-impact constraints that will narrow the search (such as company size, industry/segment, geography, or 1–2 business-specific questions) with your recommended defaults stated inline, so the user can reply "OK", adjust any detail, add context, or iterate naturally in chat. Follow each playbook's "Do NOT ask" guardrails, then end the turn.
4. **Lock and carry forward.** Once the user confirms or refines the Persona, apply it to the search (including `request.md` in Team search) and carry it into the People artifact's `persona` section. Keep unspecified optional details open rather than adding extra restrictions the user did not ask for.

## Choose how to run

Choose based on the user's goal and expected breadth of results, not a fixed headcount.

- **Single agent**: for a focused search or a small set of people, including named-person lookups and verifying or enriching a given list. Follow [How to work](#how-to-work). Also use this mode when subagents are unavailable.
- **Team search**: when the user expects a larger set of matching people or broader coverage, and subagents are available (check with `okou subagent list`). Two finders search different routes at the same time, and profilers add profiles as people are found.

Both follow How to work, Tools, Profiles, Contacts and Deliver below.

## Team search

You coordinate. Use a fresh sourcing folder `R`. A script handles team handoffs through files. Include the user's clarified criteria when writing `request.md`.

1. Create the sourcing folder and fetch the files the team uses (if this skill's folder is available locally, copy the same files from it instead):

   ```bash
   R=/home/user/workspace/people-search/$(date -u +%Y%m%d-%H%M%S); mkdir -p "$R/references"
   B=https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-search
   for f in SKILL.md references/tool-evidence.md scripts/tick.py scripts/compact.py scripts/check_emails.py scripts/work_emails.py; do curl -fsSL "$B/$f" -o "$R/${f#scripts/}"; done
   ```

   Save the user's request verbatim to `$R/request.md`. For scheduled searches use the saved criteria and this run's limits, then return the checked profiles to [One search run](references/continuous-search.md#one-search-run) instead of sending the full list. For repeat searches list previously delivered and excluded identities in `$R/exclude.md` before starting.
2. Choose two complementary starting routes with the route guide below and write them to `$R/routes.md` as two lines: `Finder 1: <route>` and `Finder 2: <route>`. Make each route concrete for this request: name the platforms, kinds of organizations, records or publications, languages and regions to start from.
3. Run `for i in $(seq 1 30); do python3 "$R/tick.py" && break; sleep 20; done` and repeat it until the script prints `DONE`. The script starts the finders, gives every 6–8 newly found people to a profiler as soon as a slot is free (at most 3 agents run at a time), asks any agent that runs longer than 20 minutes to write what it has and stops it 5 minutes later, wraps up after 80 minutes in total, and writes `$R/people-final.md`. While the script runs, leave the task files, search and agents alone. After `DONE`, run [Contacts](#contacts) once on `$R/people-final.md` (including entries filled from finder records) and update only the contact lines and table cells.
4. For interactive delivery, reply with the count, updated table and one or two lines on coverage. Attach the completed `$R/people-final.md`. If the user asked for a number, show that many rows and mention how many more the attachment holds. Keep the finders' decisions, order and evidence. Follow [Deliver](#deliver) for the requested format and next steps.

After the delivery, answer questions about the delivered people directly. For more people, choose how to run again; if using Team search, start a new folder with `exclude.md`.

Pick two routes that are likely to reach different people, and adapt them to the request:

| Request | Finder 1 starts from | Finder 2 starts from |
| --- | --- | --- |
| Creators, writers, educators | Platforms where their work lives: video, podcast, social and blog search in the request's language | Articles, portfolios, and publisher, agency, festival or award listings that name creators |
| Investors | Funding announcements and deal records for the sector, stage and region | Firm team and thesis pages, investor profiles and portfolio lists |
| Experts, researchers, trainers | Papers, reports, talks, courses, datasets and project pages | Organizations, programs, case studies and events that name practitioners |
| Candidates for hire, project talent | Work they produced: repositories, publications, case studies, talks | Professional-profile searches by role, skill and location |
| Customers, partners, account contacts | Organizations that meet the organization requirements (case studies, vendor customer lists, partnership news), then the people in the right roles | Professional-profile searches by role, industry and region |

## How to work

1. **Plan the search.** Read the user's goal, hard requirements, preferences, scope and count. List the directions where matching people can be found: role titles and synonyms (including other languages), target organizations, projects, publications or cases, platforms, and regions. If the user gives a list, verify and enrich those people first; when asked for more, exclude people already delivered.
2. **Search and skim.** Work through each direction with the matching tool below. Skim titles, links and snippets first, and open full pages only for promising results.
3. **Confirm and record.** Count a person only when public evidence shows each hard requirement is met, including requirements about their organization, such as which processes its systems cover; the person's own profile counts when it describes those systems or processes in their current role. A title, keyword or project announcement alone is not enough. Keep the link, a short quote, and the profile facts from the same page. Write each confirmed person to `people.md` as soon as you have them, and anyone with a requirement still unconfirmed as a lead with what is missing.
4. **Keep going.** Use what you learn, such as co-authors, teammates and related organizations, to open new directions. Paid search tools bill per returned record or per page, so request about 10 records first where a limit is exposed and page further only while the results stay relevant. Continue until every direction is covered or new searches mostly return people already in `people.md`, within the user's count, time and cost limits.
5. **Hand off to [Contacts](#contacts).** Keep every confirmed person in `people.md` unless the user set a count, then continue to [Deliver](#deliver).

## Tools

Run `okou data tools` and `okou data describe <tool>` before using a tool, and pass only the parameters its schema exposes. Platform tools, pagination, saved jobs and email lookups are covered in the [tool reference](references/tool-evidence.md).

| To | Use | How |
| --- | --- | --- |
| Find people from a description | `people_search`, `people_search_semantic` | `people_search` returns extracted profile fields with sources; `people_search_semantic` returns matching profile pages and text. |
| Filter people by exact criteria | `people_search_structured`, `contact_search` | `people_search_structured` filters current title, employer, country or skill, bills per returned record and pages with `scrollToken`; `contact_search` filters seniority, company size, domain or location and returns previews only. |
| Find people through their work | `web_search` | Search team pages, personal sites, papers, repositories, talks, interviews and case studies, then trace the work to the people behind it. |
| Find people on social or niche platforms | Platform tools in the [tool reference](references/tool-evidence.md#platform-tools) | Search accounts by handle, name or bio, or content by topic. Podcast search returns shows; confirm hosts and guests in episode sources. |
| Read a profile or page | Platform readers such as `linkedin_profile`, `web_contents`, `web_scrape` | Prefer platform readers. `web_contents` reads 1–20 URLs; `web_scrape` extracts one page. |
| Find organizations | `company_search`, `company_profile` | Use `company_profile` when the domain is known. Company facts do not prove a person's own work. |
| Enrich a selected person | `contact_enrich` | Default mode returns a full profile from an ID, LinkedIn URL, or name plus employer domain. Use it for selected people, not every result. |
| Find a company inbox, a department lead or the owner of a public business email | `company_email_search`, `decision_maker_search`, `email_reverse_lookup` | Use the [matching lookup](references/tool-evidence.md#professional-profiles-and-email) only for that specific request. |
| Find work emails | `scripts/work_emails.py` | For selected people, follow [Contacts](#contacts). The script runs an initial batch followed by up to three individual follow-ups (the last requires a public LinkedIn URL). Each step only sees people still missing a verified match. |

## Profiles

Research the profile details that matter for this request and this person instead of filling a fixed template, for example their role and scope, the specific work they did, its outcomes, and the context they worked in. Use the details on the pages you have read, and prefer the person's own account, such as an interview, talk, post or pull-request description, when one is available. Write the specifics, with links, rather than labels: steps, prices, timelines, test methods and results, modules or transactions handled, and who they worked with. Separate personal contributions from team or company results, keep current and past roles distinct, and mark what is unconfirmed. Missing profile details do not remove a person who meets the requirements.

## Contacts

Delivering an email is best-effort: by default, try to find a verified professional email for each confirmed person, and keep the person even when none is found. Start with published professional contacts on current personal or employer pages, papers or platform bios. Link the source and label shared, press and agency channels as indirect (a verified official agency or booking email for this person is fine unless the user asks for a direct address). Never guess an address or seek private phones or personal email.

1. Check published addresses once per batch with `python3 check_emails.py people.md --fix > checks.json` (use the scripts folder and actual profile file). The script can spend one additional check per address when `email_verify` returns `accept_all` or `unknown`. Review `statuses`. Only `valid` for the right person at their current employer settles a direct work email (or a `valid` official agency/booking email when that is their designated contact). A receiving domain, `accept_all`, `unknown` or an unchecked address is unverified. The script removes invalid addresses.
2. For each selected person still missing a verified email who has a confirmed public name and current employer domain (within the user's budget and unless the user opted out of email lookup), run the [work email waterfall](references/tool-evidence.md#work-email-waterfall) once with `python3 work_emails.py selected.json checks.json`. Reuse verified results. Never upload private lists, messages or notes.
3. Update each contact line with the best verified address and source after checking identity and current role. Keep unverified public addresses clearly labeled and separate from usable recipients. For unresolved people, include another published channel (such as a booking form, LinkedIn profile or business phone) when available and note what is missing. Actual outreach requires separate user authorization.

## Deliver

- Use the format the user asks for. Otherwise start with a table of every recommended person, ordered by relevance to the user's goal (rank, name with role and organization, why they match in one sentence with a link, preferences met and evidence, contact), then give a numbered list in the same order, one entry per person with labeled lines: role and organization, evidence for each requirement, profile, sources, and contact. The table summarizes the entries and does not replace them; put a long list in an attached Markdown file. In Team search the script writes both.
- List unconfirmed leads separately with what is missing, and note the coverage reached and the remaining gaps.
- When working on your own, follow Contacts on `people.md` before delivering. Use this skill’s `scripts/` folder or download the scripts as in Team search step 1. Then check that everyone confirmed in `people.md` is in the list, the counts match, and each key claim has a working link.
- Once a shortlist of multiple people is settled—whether in the first pass or after expanding an earlier lookup via follow-ups such as “any more?”—include a private [People artifact](references/people-artifact.md) (`sequence: null`) with the list. Use the same people and evidence. Skip it only for a single-person quick lookup or when the user specifies a different format only. If rendering is unavailable, deliver the results anyway.
- If no one qualifies, explain the gap and suggest a specific search adjustment.
- Otherwise—unless the user asked for list-only, research-only, or opted out of outreach—read and follow `people-outreach` from its local skill folder or `https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-outreach/SKILL.md`, and complete its Step 1 recipient recommendation and follow-up timing choice directly in this delivery reply so the outreach flow starts cleanly with cadence before strategy, copy, and drafting. Start [saving to Google Sheets or CSV](references/save-results.md) or [continuous search](references/continuous-search.md#offer-once) when the user asks for them.
