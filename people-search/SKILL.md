---
name: people-search
description: >-
  Find and verify people, enrich lists with evidence and public professional contacts, or keep finding new matches on a schedule. Continue from a People shortlist through outreach recommendations, email strategy, drafts and reply tracking, including short replies accepting or revising a proposal.
---

# People Search

Find the people who meet the user's requirements, as many as public evidence supports. Show the evidence, useful profile details, and public contacts. Delivering an email is best-effort: by default, try to find a verified professional email for each selected person via the [work email waterfall](references/tool-evidence.md#work-email-waterfall), and keep qualified people even when no email is found.

For an existing list, go straight to the requested task. Use [continuous search](references/continuous-search.md) to keep finding people, [outreach drafting](scenarios/outreach-drafting.md) for choices and copy, [follow-up workflow](references/outreach-workflow.md) for email checks, and [People artifact](references/people-artifact.md) for page updates.

On a triggered run, execute only the saved task once. A [search run](references/continuous-search.md#one-search-run) finds new matches without accessing mail. An [email check](references/outreach-workflow.md#one-check) skips sourcing and works only on enrolled recipients. Skip interactive delivery, setup and creating new workflows on both paths.

## Shortlist and outreach checklist

**First tool on each interactive search or outreach turn: run `scripts/next_step.py`.** Use its returned tasks as the completion check. A successful tool, page, CSV or draft completes only its own step. Act on the returned `pending` items **in this turn**. The check queues all work up to the next decision. Follow dependencies in order. If blocked, hold dependent work. Stop only after delivering the requested result, presenting a genuinely unresolved choice or reporting a blocker. Skip this loop on triggered runs, quick individual lookups and standalone questions.

Create or reuse a private workspace directory `D` for this campaign outside the published site. Set `S` to this skill directory. Call [next_step.py](scripts/next_step.py) with **one exact milestone** below, without flags. Read the task keys it returns before marking anything complete. For example, once both the copy and the request to create first drafts are confirmed:

```bash
python3 "$S/scripts/next_step.py" "$D" drafts-approved
```

- Use the latest confirmed milestone. For example, `drafts-approved` includes `drafts-ready` so workflow setup, page sync and review happen in this turn after verifying the drafts. Skip settled choices. Use `approach-chosen` when both timing and angle are known. Pass only the listed keys, never contact data.
- After interruption, omit the milestone to read `people-progress.json`. Reconcile with chat, the current page and live results. If missing, reconstruct from that evidence and run the current milestone. Use a fresh folder for each new batch, changed plan or separate refresh.
- Current limits and pauses override old tasks. Neither a checkpoint nor “continue” grants permission. If the helper is unavailable, follow the table directly.
- **Read before writing.** On setup or recovery, make a separate read-only call for the relevant drafts, workflow and triggers. Wait for its result. Never batch a lookup with a write that depends on it. If a prior write is uncertain, hold that operation until verified.

| Evidence | Milestone and work due |
| --- | --- |
| New search | `brief` → [source](#how-to-work) → `selected` → [check contacts](#contacts) → `contacts-checked` → [prepare the list](#deliver). Continue below. |
| No matches, explicit limits, or no direct route | `no-matches` → suggest a search adjustment. `limited` → honor a list, research or preview-only request or opt-out. `indirect-only` → include ready-to-forward text in this reply, no direct enrollment. |
| List ready | `list-ready` → [propose](scenarios/outreach-drafting.md#what-to-do-with-the-list) specific recipients, why, an ask and concrete follow-up days alongside the list. Frame an unstated goal conditionally. |
| Timing settled, approach still open | `timing-chosen` → [show first-email strategies with previews](scenarios/outreach-drafting.md#offer-a-strategy-in-chat) now. |
| Approach selected or copy supplied | `approach-chosen` → [preview personalized copy](scenarios/outreach-drafting.md#turn-the-chosen-approach-into-a-plan) for every agreed step. Request outstanding approval. |
| Copy confirmed | `copy-approved` → check draft permission. `drafts-approved` → resolve the sender and [prepare only first drafts](scenarios/outreach-drafting.md#prepare-only-the-requested-drafts). Never send. |
| Drafts verified, even just one | `drafts-ready` → keep agreed follow-ups. [Save or reuse the workflow](references/outreach-workflow.md#save-the-workflow) if applicable, update the page and include the separate activation question with the review link. |
| Tracking only | `tracking-requested` → prepare tracking and ask for activation without writing drafts. |
| Checks authorized | `checks-approved` → [inspect each trigger](references/outreach-workflow.md#enable-checks) first. After readback, complete missing approved checks, verify and sync now. Reuse an active timer. |
| Manual refresh or first check | `refresh-requested` → [check actual sends and replies](references/outreach-workflow.md#one-check) and update the same page. Report verified state. A confirmed send supersedes “draft”. A confirmed human reply ends follow-up for that person. |
| Any uncertain write | `uncertain` takes priority. Read back before retrying. If unresolved, hold that write and explain the gap. |

A side request changes only its own scope. Deliver the export or acknowledge the search preference, then **include the outstanding result in the same reply**. Declining recurring search leaves the invitation open. With timing settled, show first-email options. With the approach selected, include every agreed email preview. With checks approved, recover missing checks and update the page. Never infer a new authorization from a side request.

## Clarify only when key info is missing

Read the request and relevant earlier messages first. **Start searching immediately without asking** if the user already gave enough direction to find the right people, asked to run right away, or gave specific names / an existing list to verify or enrich.

Use the relevant playbook for discovery even when the brief is complete. Only pause to clarify when missing information would materially change who to look for.

| Use case | Scenario playbook | What it guides |
| --- | --- | --- |
| Customer prospecting / B2B leads | [b2b-prospecting.md](scenarios/b2b-prospecting.md) | Missing-info checks, role fallback, dated buying signals |
| Finding creators / KOLs | [creator-sourcing.md](scenarios/creator-sourcing.md) | Missing-info checks, breakout scoring, creators featuring a competitor |
| Hiring / talent sourcing | [talent-sourcing.md](scenarios/talent-sourcing.md) | Candidate sourcing vs JD recruiter/HM lookup, work-first checks, fairness rules |
| Finding investors / founders | [investor-sourcing.md](scenarios/investor-sourcing.md) | Investor vs early-founder checks, active deployment verification |
| Local businesses / SMB leads | [local-leads.md](scenarios/local-leads.md) | Local targeting checks, website/review gap verification, owner attribution |

If needed, do a brief background lookup first to understand a term or niche before deciding whether anything is actually missing.

- **In Web Chat (when `okou chat form` is enabled)**: Send a short, **dynamic** form (2–4 fields max) via `okou chat form --message ... --title ... --schema ... --json` (see `okou chat form --help`) covering **only** the missing details that matter for this request. Use a flat JSON Schema (`string`, `enum`, `array` of `enum`, `boolean`, `number`, `integer`) with `title` labels and sensible `default` values tailored dynamically to the user's specific industry and goal — never copy a fixed template, and follow each playbook's "Do NOT ask" guardrails. Return `actionUrl` verbatim on its own line (separated by blank lines) and end the turn. The user's submitted answers arrive directly in the next chat message.
- **Fallback (when `okou chat form` is unavailable/disabled or on non-web channels)**: Ask one concise clarifying question in a normal chat reply and end the turn.
- Keep unspecified details open rather than adding extra restrictions the user did not ask for.

## Choose how to run

Choose based on the user's goal and expected breadth of results, not a fixed headcount.

- **Single agent**: for a focused search or a small set of people, including named-person lookups and verifying or enriching a given list. Follow [How to work](#how-to-work). Also use this mode when subagents are unavailable.
- **Team search**: when the user expects a larger set of matching people or broader coverage, and subagents are available (check with `okou subagent list`). Two finders search different routes at the same time, and profilers add profiles as people are found.

Both follow How to work, Tools, Profiles, Contacts and Deliver below.

## Team search

You coordinate. Use a fresh sourcing folder `R` (separate from the campaign progress folder `D`). Keep campaign progress with the coordinator. A script handles team handoffs through files. Include the user's clarified criteria when writing `request.md`.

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
5. **Hand off to [Contacts](#contacts).** Keep every confirmed person in `people.md` unless the user set a count. Continue through [delivery and the next decision](#shortlist-and-outreach-checklist).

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
| Find work emails | `scripts/work_emails.py` | For selected people, follow [Contacts](#contacts). The script runs an initial batch followed by up to two targeted individual follow-ups (the second requires a public LinkedIn URL). Each step only sees people still missing a verified match. |

## Profiles

Research the profile details that matter for this request and this person instead of filling a fixed template, for example their role and scope, the specific work they did, its outcomes, and the context they worked in. Use the details on the pages you have read, and prefer the person's own account, such as an interview, talk, post or pull-request description, when one is available. Write the specifics, with links, rather than labels: steps, prices, timelines, test methods and results, modules or transactions handled, and who they worked with. Separate personal contributions from team or company results, keep current and past roles distinct, and mark what is unconfirmed. Missing profile details do not remove a person who meets the requirements.

## Contacts

Delivering an email is best-effort: by default, try to find a verified professional email for each confirmed person, and keep the person even when none is found. Start with published professional contacts on current personal or employer pages, papers or platform bios. Link the source and label shared, press and agency channels as indirect (a verified official agency or booking email for this person is fine unless the user asks for a direct address). Never guess an address or seek private phones or personal email.

1. Check published addresses once per batch with `python3 check_emails.py people.md --fix > checks.json` (use the scripts folder and actual profile file). Review `statuses`. Only `valid` for the right person at their current employer settles a direct work email (or a `valid` official agency/booking email when that is their designated contact). A receiving domain, `accept_all`, `unknown` or an unchecked address is unverified. The script removes invalid addresses.
2. For each selected person still missing a verified email who has a confirmed public name and current employer domain (within the user's budget and unless the user opted out of email lookup), run the [work email waterfall](references/tool-evidence.md#work-email-waterfall) once with `python3 work_emails.py selected.json checks.json`. Reuse verified results. Never upload private lists, messages or notes.
3. Update each contact line with the best verified address and source after checking identity and current role. Keep unverified public addresses clearly labeled and separate from usable recipients. For unresolved people, include another published channel (such as a booking form, LinkedIn profile or business phone) when available and note what is missing. Actual outreach requires separate user authorization.

## Deliver

- Use the format the user asks for. Otherwise start with a table of every recommended person, ordered by relevance to the user's goal (rank, name with role and organization, why they match in one sentence with a link, preferences met and evidence, contact), then give a numbered list in the same order, one entry per person with labeled lines: role and organization, evidence for each requirement, profile, sources, and contact. The table summarizes the entries and does not replace them; put a long list in an attached Markdown file. In Team search the script writes both.
- List unconfirmed leads separately with what is missing, and note the coverage reached and the remaining gaps.
- When working on your own, follow Contacts on `people.md` before delivering. Use this skill’s `scripts/` folder or download the scripts as in Team search step 1. Then check that everyone confirmed in `people.md` is in the list, the counts match, and each key claim has a working link.
- Once the shortlist is settled, include a private, read-only [People artifact](references/people-artifact.md) with the list, before any outreach options. Use the same people and evidence. Skip it for a quick individual lookup or when the user specifies a different format only. If rendering is unavailable, deliver the results anyway.
- Before returning the page or attachment, [check the next step](#shortlist-and-outreach-checklist). Include the concrete proposal and timing choice, strategy previews or personalized copy already due. Skip generic menus. If no one qualifies, explain the gap and suggest a specific search adjustment.
- Keep [saving to Google Sheets or CSV](references/save-results.md) and [continuous search](references/continuous-search.md#offer-once) independent. Mention them briefly when useful. Only start either on request.

## Finish the turn

**Run the progress check again before replying.** Mark only the items verified or confirmed out of scope. For example, after saving the workflow and verifying the page:

```bash
python3 "$S/scripts/next_step.py" "$D" drafts-ready --done workflow page
```

This leaves the activation question and review link due **in the same reply**. For each remaining item, include the deliverable, perform the authorized action now or name the actual blocker. Replace offers to do settled work later with the work itself. Stop at the first open decision. Leave failed operations pending without looping.
