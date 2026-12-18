---
name: people-search
description: >-
  Find people who meet the user's requirements across the requested scope, or enrich an existing list. Use complementary sources to expand coverage, support each match with evidence, and develop task-relevant profiles and public professional contacts for comparison and outreach.
---

# People Search

Find the people who meet the user's requirements, as many as public evidence supports. Show the evidence for each person, and add the profile details and public contacts the user needs to compare and reach them.

## Clarify only when key info is missing

Read the request and relevant earlier messages first. **Start searching immediately without asking** if the user already gave enough direction to find the right people, asked to run right away, or gave specific names / an existing list to verify or enrich.

Only pause to clarify when missing information would send the search in the wrong direction or materially change who to look for. Pick the matching vertical playbook under `scenarios/` when applicable:

| Use case | Scenario playbook | What it guides |
| --- | --- | --- |
| Customer prospecting / B2B leads | [b2b-prospecting.md](scenarios/b2b-prospecting.md) | Missing-info checks, role fallback by company size, qualification rules |
| Finding creators / KOLs | [creator-sourcing.md](scenarios/creator-sourcing.md) | Missing-info checks, breakout/outlier scoring, content-first verification |
| Hiring / talent sourcing | [talent-sourcing.md](scenarios/talent-sourcing.md) | Candidate sourcing vs JD recruiter/HM lookup, work-first checks, fairness rules |
| Finding investors / founders | [investor-sourcing.md](scenarios/investor-sourcing.md) | Investor vs early-founder checks, active deployment verification |
| Local businesses / SMB leads | [local-leads.md](scenarios/local-leads.md) | Local targeting checks, website/review gap verification, owner attribution |
| Outreach drafting (post-review) | [outreach-drafting.md](scenarios/outreach-drafting.md) | Strictly scoped to `isSelected` rows, <120 words, evidence-grounded, draft-only |

If needed, do a brief background lookup first to understand a term or niche before deciding whether anything is actually missing.

- **When `okou people` is available (preferred in Web Chat)**: Send a short, **dynamic** form (2–4 fields max) via `okou people form create --stdin` covering **only** the missing details that matter for this request. Design the fields, option ranges, and `defaultValue` dynamically for the user's specific industry and goal — never copy a fixed template, and follow each playbook's "Do NOT ask" guardrails. Return `formUrl` on its own line (separated by blank lines) and end the turn. On the user's next turn, read the submitted answers with `okou people form get <formId> --json` and proceed.
- **Fallback (non-web channels)**: Ask one concise clarifying question in a normal chat reply and end the turn.
- Keep unspecified details open rather than adding extra restrictions the user did not ask for.

## Choose how to run

Choose based on the user's goal and expected breadth of results, not a fixed headcount.

- **Single agent**: for a focused search or a small set of people, including named-person lookups and verifying or enriching a given list. Follow [How to work](#how-to-work). Also use this mode when subagents are unavailable.
- **Team search**: when the user expects a larger set of matching people or broader coverage, and subagents are available (check with `okou subagent list`). Two finders search different routes at the same time, and profilers add profiles as people are found.

Both follow How to work, Tools, Profiles, Contacts and Deliver below.

## Team search

You coordinate. A script makes every handoff through files in a task folder, so no agent asks or confirms anything with another. Include the user's clarified criteria when writing `request.md`.

1. Create the task folder and fetch the files the team uses (if this skill's folder is available locally, copy the same files from it instead):

   ```bash
   D=/home/user/workspace/people-search/$(date -u +%Y%m%d-%H%M%S); mkdir -p "$D/references"
   B=https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-search
   for f in SKILL.md references/tool-evidence.md scripts/tick.py scripts/compact.py scripts/check_emails.py scripts/work_emails.py; do curl -fsSL "$B/$f" -o "$D/${f#scripts/}"; done
   ```

   Save the user's request verbatim to `$D/request.md`. When the user asks for more people after a delivery, list the people already delivered in `$D/exclude.md`.
2. Choose two complementary starting routes with the route guide below and write them to `$D/routes.md` as two lines: `Finder 1: <route>` and `Finder 2: <route>`. Make each route concrete for this request: name the platforms, kinds of organizations, records or publications, languages and regions to start from.
3. Run `for i in $(seq 1 30); do python3 "$D/tick.py" && break; sleep 20; done` and repeat it until the script prints `DONE`. The script starts the finders, gives every 6–8 newly found people to a profiler as soon as a slot is free (at most 3 agents run at a time), asks any agent that runs longer than 20 minutes to write what it has and stops it 5 minutes later, wraps up after 80 minutes in total, and writes `$D/people-final.md`. Until you have delivered, do not search, read pages, agent output or the files in `$D`, edit them, or message the agents.
4. Reply with the count and the table exactly as the script printed them, add one or two lines on coverage, and attach `$D/people-final.md` unchanged; it holds the numbered entries in the same order. If the user asked for a number, reply with that many rows from the top of the table and say how many more the attachment holds. The finders settled who qualifies: do not re-check, drop, reorder or rewrite anyone. End with the offer to manage the list from [Deliver](#deliver).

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
5. **Deliver from `people.md`.** Keep every confirmed person unless the user set a count.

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
| Find work emails | `scripts/work_emails.py` | For selected people, follow [Contacts](#contacts). The script tries a batch, individual follow-ups and a final multi-source batch. Each step only sees people still missing a verified match. |

## Profiles

Research the profile details that matter for this request and this person instead of filling a fixed template, for example their role and scope, the specific work they did, its outcomes, and the context they worked in. Use the details on the pages you have read, and prefer the person's own account, such as an interview, talk, post or pull-request description, when one is available. Write the specifics, with links, rather than labels: steps, prices, timelines, test methods and results, modules or transactions handled, and who they worked with. Separate personal contributions from team or company results, keep current and past roles distinct, and mark what is unconfirmed. Missing profile details do not remove a person who meets the requirements.

## Contacts

For each confirmed person, follow the requested channel across sources until it is supported or the options run out. Start with published professional contacts on current personal or employer pages, papers or platform bios. Link the source and label shared, press and agency channels as indirect. Never guess an address or seek private phones or personal email. Keep the person even when no contact is found.

1. Check published addresses once per batch with `python3 check_emails.py people.md --fix > checks.json` (use the scripts folder and actual profile file). Review `statuses`. Only `valid` for the right person at their current employer settles a work email. A receiving domain, `accept_all`, `unknown` or an unchecked address is unverified. The script removes invalid addresses.
2. When work email is requested or needed for outreach, use the [work email waterfall](references/tool-evidence.md#work-email-waterfall) for every selected person with a confirmed public name and current employer domain, within the user's budget. Run `python3 work_emails.py selected.json checks.json` once for your batch. Reuse verified results. Never upload private lists, messages or notes.
3. Update each contact line with its verified address and source after checking identity and current role. Keep unverified public addresses clearly labeled and separate from usable recipients. For unresolved people, look for another published channel such as a booking form or business phone. State remaining gaps. Actual outreach requires separate user authorization.

## Deliver (Persistent Dynamic People List)

- **When `okou people` is available (preferred in Web Chat)**:
  1. Create a persistent list with **scenario-appropriate dynamic columns** (never hardcoded across scenarios) via `okou people list create --stdin` (pass `sourceFormId` if created from a form, `skillSlug`, `title`, `criteriaSummary`, `columns`, and `recommendedAction`).
  2. Populate rows via `okou people list upsert <listId> --stdin` using a stable `dedupeKey` per person (e.g., canonical LinkedIn URL, handle URL, or `name|domain`), plus `whyMatch`, `whyNow`, `evidence[]`, and `fields{}` matching `columns[].key`. Start with a high-signal calibration sample (5–10 matches) when the user hasn't requested a large batch yet, or all confirmed matches when they have.
  3. Return the exact `listUrl` on its own line (separated by blank lines) along with a brief coverage summary and next-step invitation (👍/👎 to refine, or check rows to draft outreach / export CSV).
  4. **Feedback-driven refinement**: Whenever the user asks to refine or expand an existing list, ALWAYS call `okou people list get <listId> --json` first. Keep all `liked` rows, exclude `disliked` rows and apply their `feedbackReason` to adjust search criteria, then `upsert` the new matches (existing likes, dislikes, selection, and notes are preserved automatically).
  5. **Scoped outreach**: Follow [outreach-drafting.md](scenarios/outreach-drafting.md) — enrich emails and draft outreach **only** for `isSelected === true` (or explicitly named) rows.
- **Fallback (non-web channels or when requested as Markdown)**: Use the format the user asks for. Otherwise start with a table of every recommended person, ordered by relevance to the user's goal (rank, name with role and organization, why they match in one sentence with a link, preferences met and evidence, contact), then give a numbered list in the same order, one entry per person with labeled lines: role and organization, evidence for each requirement, profile, sources, and contact. The table summarizes the entries and does not replace them; put a long list in an attached Markdown file. In Team search the script writes both.
- List unconfirmed leads separately with what is missing, and note the coverage reached and the remaining gaps.
- When working on your own, follow Contacts on `people.md` before delivering. Use this skill’s `scripts/` folder or download the scripts as in Team search step 1. Then check that everyone confirmed in `people.md` is in the list, the counts match, and each key claim has a working link.
- After delivering a list of people, offer once to manage it as a Google Sheet in the user's Google Drive or as a CSV file if the user wants an external copy. Only when the user replies that they want this, follow [Save results](references/save-results.md).
