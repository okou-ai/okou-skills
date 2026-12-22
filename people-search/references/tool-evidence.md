# Tool Reference

Use this reference for platform-specific tools, parameters, or saved jobs. Use only enabled Okou-managed data tools and inputs exposed by the current `okou data describe <tool>` schema; do not import provider-native parameters into a managed-tool request.

## Platform tools

| Platform | Discover and read content | Additional information |
| --- | --- | --- |
| YouTube | `youtube_search` (`type: "channel"` returns channels), `youtube_videos` | `youtube_channel_stats`, `youtube_stats`, `youtube_transcript`. |
| TikTok | `tiktok_search`, `tiktok_hashtag_search`, `tiktok_channel_videos` | `tiktok_channel_stats`, `tiktok_stats`, `tiktok_transcript`. |
| Instagram | `creator_search` for indexed accounts; `instagram_reels_search`, `instagram_channel_posts`, `instagram_channel_reels` for content | Search accounts by `handle`, `name`, or `bio`; this is not cross-platform creator search. Read metrics or speech with `instagram_channel_stats`, `instagram_stats`, `instagram_transcript`. |
| Podcasts | `podcast_search` | Search show metadata by name, with optional language and topic. Verify hosts or guests in named episode or show sources; no transcripts are returned. |
| LinkedIn | `linkedin_profile`, `linkedin_company`, `linkedin_post`, `linkedin_company_posts` | `linkedin_transcript` when available. |
| X/Twitter | General social-data route; for known URLs, `twitter_profile`, `twitter_tweets`, `twitter_tweet`, `twitter_thread` | `twitter_transcript` when available. |
| Facebook | General social-data route | `facebook_stats`, `facebook_channel_stats`, `facebook_transcript`. |
| Xiaohongshu, Douyin, Weibo, WeChat Official Accounts, Threads | `social_data_quote` → `social_data_create`, with the search or reading operation for the selected platform | Supported operations vary by platform; check the current description. |

General social-data search example: `{"platform":"xiaohongshu","operation":"search","query":"<topic>","limit":10}`. Use `query` for search and `url` to read known content. Do not assume all platforms support the same operations.

## Professional profiles and email

- `people_search_structured` requires at least one of `titles`, `companyNames`, `companyDomains`, `countries`, or `skills`. Filters use exact matches after lowercase normalization, with OR within one field and AND across fields. Title and employer filters concern current employment; country concerns the person's profile location, not company headquarters, and uses full country names rather than country codes. Requested fields include work history and education, but these are not exposed as search filters; there is no semantic `query` input.
- For another structured-search page, repeat the same filters and pass the returned `scroll_token` as `scrollToken`. Every returned record is chargeable; each explicit next-page request buys another page.
- `contact_search` previews may mask names; `has_email` does not mean an email has been retrieved. Explicitly use a selected ID with `contact_enrich` when a full profile is needed; do not silently enrich every discovered result.
- Extract professional contacts from the pages already read. Check published addresses before looking for another one. An address on a paper can belong to a previous employer.

For a specific request, choose one paid lookup and read `result.body.output` on completion. These lookups run separately from the work email waterfall.

- For a company inbox, use `company_email_search` with `domain`. The default `emailType` is `generic`. Use `personal` for employee work addresses or `any` for both. Up to 20 addresses can appear. Only `valid_emails` are verified. Never assign an inbox to a named person without evidence.
- For a department lead, use `decision_maker_search` with `domain` and one to five `departments` in preference order, for example `["engineering","ceo"]`. Check the matched person and role before using `valid_email`.
- To identify the person behind a public business address, use `email_reverse_lookup` with `email`. Check `person_status` and corroborate the returned profile.

For published addresses, `check_emails.py` runs `email_verify` after DNS checks. Only a completed `accept_all` or `unknown` gets one `email_recheck` when available. A risky, failed or unfinished recheck keeps the original verdict. Never recheck a verified address.

## Work email waterfall

Run this by default for selected, confirmed people still missing a verified email (skip anyone who already has a verified direct email, or a verified official agency/booking email unless the user asked for a direct address). Prepare a local `selected.json` with public full name, confirmed current employer domain, any published work addresses for that person from `checks.json`, and optional public `linkedinUrl` (`https://www.linkedin.com/in/...`) when already known from public sources. Use an empty list for a missing address. Resolve namesakes first. Skip ambiguous matches and unconfirmed domains.

```json
[{"name":"Alex Chen","domain":"example.org","emails":["alex@example.org"],"linkedinUrl":"https://www.linkedin.com/in/alex-chen"},
 {"name":"Sam Lee","domain":"example.com","emails":[]}]
```

`python3 work_emails.py selected.json checks.json` deduplicates name and employer, reuses verified addresses and sends only public names, domains and optional public LinkedIn profile URLs. Each step can cost credits. Only a completed miss, catch-all, unknown, invalid or mismatched result advances to the next step. Stop for that person on a verified match, blocked result, error or pending job. Older catalogs skip unsupported steps.

1. Run `work_email_batch` for up to 100 people at a time.
2. When available, call `work_email_lookup` once for each unresolved person with name, domain and optional `linkedinUrl`.
3. For remaining unresolved people, call `contact_enrich` with `fields: ["work-email"]`, `fallbackFrom: "work_email_batch"` and `linkedinUrl` when known.
4. Only for people still unresolved with a known public `linkedinUrl`, call `contact_enrich` once more with `fields: ["work-email"]`, `fallbackFrom: "contact_enrich"` and `linkedinUrl` when supported. Do not restart the sequence.

For a standalone lookup with only a public profile, `work_email_lookup` also accepts `linkedinUrl` alone. Confirm the current employer separately before attributing that address. Keep the confirmed domain in every waterfall lookup.

Use `email` and `source` from the output after confirming the match. A missing email stays unresolved. Avoid a second paid verification of a verified lookup. The script waits up to ten minutes per batch and returns earlier on completion. If an operation is pending or a read fails, use `company_contact_get` with its saved `jobId` and `--refresh` only on the reader. Never repeat a paid submission after an uncertain response. Report missing tools or errors and use a public alternative channel.

## Public web search and page extraction

- `web_search` accepts `query`, optional `limit` (default 5, maximum 10), `recency` (`hour`, `day`, `week`, `month`, or `year`), and `domains` (up to 20 allowed domains or subdomains, without protocols or paths). It searches public pages for both people and supporting sources, not a structured professional-record database. No pagination or provider-native search-mode controls are exposed.
- `web_contents` accepts only `urls`, reading full text and source metadata for 1–20 distinct public URLs per batch. Do not pass provider-native content, summary, or freshness options that its schema does not expose. Check the status and content returned for each URL.

## Saved jobs

| Submitted task | Read the result |
| --- | --- |
| Professional profile, contact, or company job that is still submitted | `company_contact_get` with `jobId`. |
| `web_contents` job that is still submitted | `web_contents_get` with `jobId`. |
| Platform tool (`linkedin_*`, `twitter_*`, `facebook_*`, `instagram_*`, `tiktok_*`, `youtube_*`) still pending after its wait | `social_lookup_get` with `jobId`. |
| `social_data_create` | `social_data_get` with `jobId`. |

Read the existing job while it is running rather than resubmitting; add `--refresh` when reading it again with `okou data call`. Check the actual returned content and errors. If a source fails or is inaccessible, try another suitable source; explain any gap that remains.

`compact.py` downloads linked JSON results and saves them beside the original response for later list and detail views. A failed download is reported as an error, not an empty result; it does not resubmit the paid query.
