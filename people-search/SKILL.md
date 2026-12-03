---
name: people-search
description: >-
  Find people who meet the user's requirements across the requested scope, or enrich an existing list. Use complementary sources to expand coverage, support each match with evidence, and develop task-relevant profiles and public professional contacts for comparison and outreach.
---

# People Search

Find the people who meet the user's requirements, as many as public evidence supports. Show the evidence for each person, and add the profile details and public contacts the user needs to compare and reach them.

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
- **Team search**: when the user expects a larger set of matching people or broader coverage, and subagents are available (check with `okou subagent list`). Two finders search different routes at the same time while profilers write profiles for everyone confirmed; the first list is posted as soon as it is ready, and a web page with the table and a CSV download updates in place until the end.

Both follow How to work, Tools, Profiles, Contacts and Deliver below. Both deliver in two steps without waiting for the user: first the people, why they match and their public contacts, then profiles for everyone who meets the requirements.

## Team search

You coordinate. A script makes every handoff through files in a task folder, so no agent asks or confirms anything with another. Include the user's clarified criteria when writing `request.md`.

1. Create the task folder and fetch the files the team uses (if this skill's folder is available locally, copy the same files from it instead):

   ```bash
   D=/home/user/workspace/people-search/$(date -u +%Y%m%d-%H%M%S); mkdir -p "$D/references"
   B=https://raw.githubusercontent.com/okou-ai/okou-skills/main/people-search
   for f in SKILL.md references/tool-evidence.md scripts/tick.py scripts/compact.py; do curl -fsSL "$B/$f" -o "$D/${f#scripts/}"; done
   ```

   Save the user's request verbatim to `$D/request.md`. If the user asked for a number of people, write only that number to `$D/target.txt`. When the user asks for more people after a delivery, list the people already delivered in `$D/exclude.md`.
2. Choose two complementary starting routes with the route guide below and write them to `$D/routes.md` as two lines: `Finder 1: <route>` and `Finder 2: <route>`. Make each route concrete for this request: name the platforms, kinds of organizations, records or publications, languages and regions to start from.
3. Write the hard requirements to `$D/checks.json`, so each search result shows the finders which requirements it meets:

   ```json
   {"fields": [{"label": "Based in the UK", "field": "location", "any": ["United Kingdom", "UK", "England", "London"]}],
    "requirements": [{"label": "Beauty content", "terms": "makeup|beauty|skincare|cosmetics"}]}
   ```

   Under `requirements`, give each hard requirement a short label and the words that show it, in the languages of the likely sources: single words, stems and place names that pages use, such as `UK|Britain|British|London|England`, not phrases such as `UK customers`. When a requirement combines two conditions, such as a stage and a sector, give one `a|b` group per condition as a list, for example `"terms": ["seed|pre-seed|first check", "developer tools|devtools|open source"]`: every group must appear in the same passage, so use at most two groups. When a requirement is about the person's employer or its service rather than the person, such as a brand that repairs clothes for UK customers, add `"about": "organization"`: a page about the organization then shows it without naming the person. Use `fields` only for a requirement that a profile field states (`location`, `title`, `company` or `language`) and list every spelling sources use: a result whose field contradicts all of them is hidden from the finders, so leave the field check out when the field may be worded differently.
4. Run `for i in $(seq 1 30); do python3 "$D/tick.py" && break; sleep 20; done` and repeat it until the script prints `DONE`. The script starts the finders, stops them when the requested number is reached, at 20 minutes or when both have covered their routes, and has up to 3 profilers write profiles for everyone confirmed while the search goes on. Until `DONE`, do not search, read pages, agent output or the files in `$D`, edit them, or message the agents.
5. When the script prints `FIRST` (at the requested number, or after 10 minutes once at least 5 people are found), post the count, the table and the page link exactly as printed as a progress update: say the search and the profiles continue and the page updates in place. Do not ask anything; run the loop again right away.
6. When it prints `DONE`, reply with the count, the table and the page link as printed, and attach `$D/people-final.md` unchanged; it holds each profile, the leads and the finders' coverage notes. If the user asked for a number, show that many rows and say how many more the attachment holds. The finders settled who qualifies: do not re-check, drop, reorder or rewrite anyone. Name the directions the coverage notes say were not reached, and end with the offer to manage the list from [Deliver](#deliver).
7. When the user asks for more people, start a new folder: list everyone delivered in `exclude.md`, and begin the routes from the directions the coverage notes say were not reached.

After the delivery, answer questions about the delivered people directly.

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
4. **Keep going.** Use what you learn, such as co-authors, teammates and related organizations, to open new directions. Paid search tools bill per returned record, so request about 10 records first and page further only while the results stay relevant. Continue until every direction is covered or new searches mostly return people already in `people.md`, within the user's count, time and cost limits.
5. **Deliver from `people.md` in two steps.** Once you have the requested number, or about 5–10 people for an open request, post them as a progress update with role, organization, why they match with links, and their public contacts. Keep going without waiting for a reply: finish the search, write profiles for everyone confirmed, then deliver the final list. Keep every confirmed person unless the user set a count.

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

Take published professional contacts first: emails or phone numbers on papers, personal or team pages, GitHub and company pages, or business contacts in platform bios. Record the source, and label shared, press or agency channels as indirect. Look up a work email with `contact_enrich` only when the user asks for email addresses and the person has no public one. Never guess an email or look for personal phone numbers or emails; write "No public contact found" when there is none.

## Deliver

- First post the people with their public contacts as a progress update: a table with rank, name with role and organization, why they match in one sentence with a link, and contact. Keep working, then deliver the profiled list as below.
- Use the format the user asks for. Otherwise start with a table of every recommended person, ordered by relevance to the user's goal (rank, name with role and organization, why they match in one sentence with a link, contact), then give a numbered list in the same order, one entry per person with labeled lines: role and organization, evidence for each requirement, profile, sources, and contact. The table summarizes the entries and does not replace them; put a long list in an attached Markdown file. In Team search the script writes both, and publishes the table with a CSV download as a web page that updates in place.
- List unconfirmed leads separately with what is missing, and note the coverage reached and the remaining gaps.
- When working on your own, before delivering, check that everyone confirmed in `people.md` is in the list, the counts match, and each key claim has a working link.
- After the final delivery, offer once to manage it as a Google Sheet in the user's Google Drive, or as a CSV file when there is no page. Only when the user replies that they want this, follow [Save results](references/save-results.md).
