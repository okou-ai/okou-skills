---
name: people-search
description: >-
  Find people who meet the user's requirements across the requested scope, or enrich an existing list. Use complementary sources to expand coverage, support each match with evidence, and develop task-relevant profiles and public professional contacts for comparison and outreach.
---

# People Search

Find the people who meet the user's requirements, as many as public evidence supports. Show the supporting evidence and useful profile details. By default, look for a verified professional email and other relevant public ways to reach each selected person, even when the user has not mentioned outreach.

## Clarify before searching

Before choosing how to run, read the request and relevant earlier messages for the user's goal, hard requirements and preferences. For discovery, use the relevant fields below to spot important gaps. For named lookups or work on an existing list, focus on the people and scope the user specified.

| Use case | Fields to consider |
| --- | --- |
| Hiring | Role and seniority, required skills, relevant experience, on-site location or remote requirements |
| Customer prospecting | Target industry, company size and region, contact role, relevant business signals |
| Finding creators | Platform, content niche, audience region, follower count or engagement |
| Finding experts or interviewees | Specialty, hands-on project experience, professional background, working language |
| Finding investors or partners | Sector, investment stage or partnership type, region, relevant deals or projects |

Ask only if a missing detail matters to the user's goal, is unresolved in context, and different answers would substantially change who qualifies or where to look. If needed, do a brief background lookup to understand a term or the scope.

For the most consequential gap, ask one question in a normal chat reply and end the turn before searching for candidates or starting finders. On the user's next reply, apply the answer and proceed. Proceed directly if the request is clear enough or the user asks to use the available criteria. Keep unspecified or unrestricted fields open. Use hard requirements to qualify people and preferences to rank them.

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
3. Run `for i in $(seq 1 30); do python3 "$D/tick.py" && break; sleep 20; done` and repeat it until the script prints `DONE`. The script starts the finders, gives every 6–8 newly found people to a profiler as soon as a slot is free (at most 3 agents run at a time), asks any agent that runs longer than 20 minutes to write what it has and stops it 5 minutes later, wraps up after 80 minutes in total, and writes `$D/people-final.md`. While the script runs, leave the task files, search and agents alone. After `DONE`, follow [Contacts](#contacts) once on the final selection, including entries filled from finder records. Reuse any completed checks. Change only contact lines and corresponding table cells.
4. For interactive delivery, reply with the count, table and one or two lines on coverage. Attach the completed `$D/people-final.md`. If the user asked for a number, show that many rows and mention how many more the attachment holds. Keep the finders' decisions, order and evidence. Follow [Deliver](#deliver) for the requested format and next steps.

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
| Find work emails | `scripts/work_emails.py` | For selected people, follow [Contacts](#contacts). The script runs an initial batch followed by up to two targeted individual follow-ups (the second requires a public LinkedIn URL). Each step only sees people who still need a usable address. |

## Profiles

Research the profile details that matter for this request and this person instead of filling a fixed template, for example their role and scope, the specific work they did, its outcomes, and the context they worked in. Use the details on the pages you have read, and prefer the person's own account, such as an interview, talk, post or pull-request description, when one is available. Write the specifics, with links, rather than labels: steps, prices, timelines, test methods and results, modules or transactions handled, and who they worked with. Separate personal contributions from team or company results, keep current and past roles distinct, and mark what is unconfirmed. Missing profile details do not remove a person who meets the requirements.

## Contacts

Check every selected person on the first list and each batch of additions, including scheduled searches. Deduplicate and apply exclusions first. Respect the user's requested channels, restrictions and budget. Keep qualifying people without email. Never guess addresses, seek private contact details or send private lists, notes or messages to data tools.

1. **Find public contacts.** Check current bios, personal and employer pages, publications and media kits. For creators, check linked accounts and official booking contacts. Before running the email check, look for [other relevant public channels](references/tool-evidence.md#other-public-contact-channels) even when an email is available. For unresolved people, also try to confirm the public full name, current employer domain and personal LinkedIn profile.
2. **Verify and fill gaps.** Prepare [contacts.json](references/tool-evidence.md#work-email-waterfall) in delivery order, including people missing an email or a lookup field. Run `python3 "$S/scripts/work_emails.py" --shortlist "$N" contacts.json > emails.json` once from the private task folder. Use the skill directory `S`, or `$D/work_emails.py` in a flat team folder, and the actual selection count `N`. An official, verified agency address for this person and purpose is sufficient. Add `--direct-only` only if the user requires the individual's own email. General inboxes, unverified contacts and non-email channels leave the email search open.
3. **Reconcile before delivery.** Match every ID to a result. Review ownership and current role, remove invalid addresses and report individual and agency email coverage separately. Lead with the best contact for the user's goal. Retain relevant alternatives and sources in the profile. Label who receives each inquiry (individual, representative, team or unknown) and what remains unconfirmed. Explain gaps, pending checks or restrictions. On interruption recover saved jobs and only complete unattempted checks. Outreach requires separate authorization.

## Deliver

- Use the format the user asks for. Otherwise start with a table of every recommended person, ordered by relevance to the user's goal (rank, name with role and organization, why they match in one sentence with a link, preferences met and evidence, contact), then give a numbered list in the same order, one entry per person with labeled lines: role and organization, evidence for each requirement, profile, sources, and contact. The table summarizes the entries and does not replace them; put a long list in an attached Markdown file. In Team search the script writes both.
- List unconfirmed leads separately with what is missing, and note the coverage reached and the remaining gaps.
- When working on your own, follow Contacts on `people.md` before delivering. Use this skill’s `scripts/` folder or download the scripts as in Team search step 1. Then check that everyone confirmed in `people.md` is in the list, the counts match, and each key claim has a working link.
- After delivering a list of people, offer once to manage it as a Google Sheet in the user's Google Drive or as a CSV file. Only when the user replies that they want this, follow [Save results](references/save-results.md).
