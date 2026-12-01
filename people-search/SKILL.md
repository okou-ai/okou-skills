---
name: people-search
description: >-
  Find people who meet the user's requirements across the requested scope, or enrich an existing list. Use complementary sources to expand coverage, support each match with evidence, and develop task-relevant profiles and public professional contacts for comparison and outreach.
---

# People Search

Find the people who meet the user's requirements, as many as public evidence supports. Show the evidence for each person, and add the profile details and public contacts the user needs to compare and reach them.

## Choose how to run

Choose based on the user's goal and expected breadth of results, not a fixed headcount.

- **Single agent**: for a focused search or a small set of people, including named-person lookups and verifying or enriching a given list. Follow [How to work](#how-to-work). Also use this mode when subagents are unavailable.
- **Team search**: when the user expects a larger set of matching people or broader coverage, and subagents are available (check with `okou subagent list`). Two finders search different routes at the same time, and profilers add profiles as people are found.

Both follow How to work, Tools, Profiles, Contacts and Deliver below.

## Team search

You coordinate. A script makes every handoff through files in a task folder, so no agent asks or confirms anything with another.

1. Create the task folder and fetch the files the team uses (if this skill's folder is available locally, copy the same files from it instead):

   ```bash
   D=/home/user/workspace/people-search/$(date -u +%Y%m%d-%H%M%S); mkdir -p "$D/references"
   B=https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-search
   for f in SKILL.md references/tool-evidence.md references/save-results.md scripts/tick.py scripts/compact.py; do curl -fsSL "$B/$f" -o "$D/${f#scripts/}"; done
   ```

   Save the user's request verbatim to `$D/request.md`. Initialize `$D/people.json` with the task's `title`, `scenario` (general unless its purpose is clear), the user's known IANA `time_zone` (otherwise UTC), and empty `people`, `leads` and `coverage` arrays; the script fills this same file before delivery. When the user asks for more people after a delivery, list the people already delivered in `$D/exclude.md`.
2. Choose two complementary starting routes with the route guide below and write them to `$D/routes.md` as two lines: `Finder 1: <route>` and `Finder 2: <route>`. Make each route concrete for this request: name the platforms, kinds of organizations, records or publications, languages and regions to start from.
3. Run `for i in $(seq 1 30); do python3 "$D/tick.py" && break; sleep 20; done` and repeat it until the script prints `DONE`. The script starts the finders, gives every 6–8 newly found people to a profiler as soon as a slot is free (at most 3 agents run at a time), asks any agent that runs longer than 20 minutes to write what it has and stops it 5 minutes later, wraps up after 80 minutes in total, and writes `$D/people-final.md` plus the complete structured `$D/people.json`. Until you have delivered, do not search, inspect pages, agent output or the files in `$D`, edit them, or message the agents; privately uploading the two finished files is allowed.
4. Reply with the count and the table exactly as the script printed them, add one or two lines on coverage, and attach `$D/people-final.md` unchanged; it holds the numbered entries in the same order. Also privately attach `$D/people.json` for later reuse, without inspecting or rewriting its records. If the user asked for a number, reply with that many rows from the top of the table and say how many more the attachment holds. The finders settled who qualifies: do not re-check, drop, reorder or rewrite anyone.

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

1. **Plan the search.** Read the user's goal, hard requirements, preferences, scope and count. List the directions where matching people can be found: role titles and synonyms (including other languages), target organizations, projects, publications or cases, platforms, and regions. If the user gives a list, verify and enrich those people first; when asked for more, exclude people already delivered. Ask a question only when missing details would change the search materially.
2. **Search and skim.** Work through each direction with the matching tool below. Skim titles, links and snippets first, and open full pages only for promising results.
3. **Confirm and record.** Count a person only when public evidence shows each hard requirement is met, including requirements about their organization, such as which processes its systems cover; the person's own profile counts when it describes those systems or processes in their current role. A title, keyword or project announcement alone is not enough. Keep the link, a short quote, and the profile facts from the same page. Write each confirmed person to `people.md` as soon as you have them, and anyone with a requirement still unconfirmed as a lead with what is missing. At the same time maintain a private `people.json` with the request, task scenario, user time zone and `people`, `leads` and `coverage`: keep each person's `name`, `affiliation`, `role`, `links`, `why`, `excerpt`, `sources`, stable `person_id`, full `profile` and sourced `contacts` (`kind`, `channel`, `value`, `source_url`). Update it as profiles are researched, not by reparsing the final report later.
4. **Keep going.** Use what you learn, such as co-authors, teammates and related organizations, to open new directions. Paid search tools bill per returned record, so request about 10 records first and page further only while the results stay relevant. Continue until every direction is covered or new searches mostly return people already in `people.md`, within the user's count, time and cost limits.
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
| Find a work email | `contact_enrich` with `fields: ["work-email"]` | Needs the name and verified current employer domain. Returns work emails only. |

## Profiles

Research the profile details that matter for this request and this person instead of filling a fixed template, for example their role and scope, the specific work they did, its outcomes, and the context they worked in. Use the details on the pages you have read, and prefer the person's own account, such as an interview, talk, post or pull-request description, when one is available. Write the specifics, with links, rather than labels: steps, prices, timelines, test methods and results, modules or transactions handled, and who they worked with. Separate personal contributions from team or company results, keep current and past roles distinct, and mark what is unconfirmed. Missing profile details do not remove a person who meets the requirements.

## Contacts

Take published professional contacts first: emails or phone numbers on papers, personal or team pages, GitHub and company pages, or business contacts in platform bios. Record the source, and label shared, press or agency channels as indirect. Preserve explicit contact restrictions and their sources; when they prohibit outreach for this task, record `crm["Do not contact"]: true`. A public channel is not consent. Look up a work email with `contact_enrich` only for selected people without a public one. Never guess an email or look for personal phone numbers or emails; write "No public contact found" when there is none.

## Deliver

- Use the format the user asks for. Otherwise start with a table of every recommended person, ordered by relevance to the user's goal (rank, name with role and organization, why they match in one sentence with a link, preferences met and evidence, contact), then give a numbered list in the same order, one entry per person with labeled lines: role and organization, evidence for each requirement, profile, sources, and contact. The table summarizes the entries and does not replace them; put a long list in an attached Markdown file. In Team search the script writes both.
- List unconfirmed leads separately with what is missing, and note the coverage reached and the remaining gaps.
- When working on your own, before delivering, check that everyone confirmed in `people.md` is in the report and `people.json`, in the same order, with complete profiles, sources and contact provenance. Privately attach both files; use `okou web upload-file -f people.json --visibility only-me --json` for the reusable dataset and retain its actual artifact ID.
- After normal delivery, offer once to save a multi-person list useful for follow-up as Google Sheets in Drive or CSV, unless the user already chose a format, declined, or was already offered saving. Only after the user chooses, follow [Save results](references/save-results.md) to reuse that same `people.json` and the full [English CRM workbook](templates/crm-template.xlsx). Do not search again, reconstruct the report, create a table in advance, or start outreach/synchronization.
