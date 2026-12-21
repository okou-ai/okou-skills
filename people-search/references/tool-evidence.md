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

## Other public contact channels

Follow official links that fit the purpose and region. Examples include LinkedIn for a professional introduction, Instagram or TikTok for creator inquiries, a published business WhatsApp link or office number for a local business, and an official booking or partnership form. Prioritize any contact method the person recommends.

Keep the exact link, handle or published business number and its source in the profile, outside `contacts.json`. A social profile alone does not confirm that messages are open. Record WhatsApp only when explicitly advertised. Never test a channel by sending a message, calling or submitting a form.

## Work email waterfall

Run once per deduplicated selection within the user's budget. Keep discovery previews and private data out. Follow official links to resolve missing details. Use the public full name, confirmed current employer domain and canonical public LinkedIn profile when known. Never substitute a handle, platform or management company for a person's identity or employer.

Use a local `contacts.json` array in delivery order. Assign each person a unique `id`. Omit unknown fields. For a person outside the permitted scope or budget, supply only the ID and `"skip": "excluded"` or `"skip": "budget"`. Record evidence links in the profile.

| Published address | Input | When to stop |
| --- | --- | --- |
| Individual professional address for the current role | `direct` | Prefer a verified individual address, even if the agent is also verified. |
| Agent or manager explicitly designated for this person and purpose by a current official source | `agency` | A valid address settles the request by default, even when the agency represents several people. If the user explicitly requires the individual's own email, use `--direct-only`. |
| Team, general inbox or uncertain representation | `indirect` | Keep it as an alternative and continue. A mailbox name or agency domain alone cannot establish representation. |

```json
[
  {"id":"p01","name":"Alex Chen","domain":"example.org","direct":["alex@example.org"]},
  {"id":"p02","name":"Sam Lee","domain":"example.com","linkedinUrl":"https://www.linkedin.com/in/sam-lee","indirect":["info@example.com"]},
  {"id":"p03","agency":["booking@example.net"]},
  {"id":"p04","name":"Toni Jones","domain":"example.edu"}
]
```

Set `N` from the selected list or number of additions. If a `check_emails.py` report already exists, append its path after `contacts.json` to reuse earlier verdicts.

```bash
python3 "$S/scripts/work_emails.py" --shortlist "$N" contacts.json > emails.json
```

The script validates count and IDs before spending and verifies each new published address once when its domain accepts mail. Verification and lookups can cost credits. Only `valid` addresses qualify. An unresolved person needs a public name and confirmed current employer domain to enter the waterfall. Only a completed miss, catch-all, unknown, invalid, indirect or mismatched result advances. Errors and pending jobs stop that person's lookup.

1. Run `work_email_batch` for up to 100 people at a time.
2. For each unresolved person, call `contact_enrich` with `fields: ["work-email"]`, `fallbackFrom: "work_email_batch"` (and `linkedinUrl` when known).
3. For those still unresolved after step 2 who have a known public `linkedinUrl`, call `contact_enrich` once more with `fields: ["work-email"]`, `fallbackFrom: "contact_enrich"` and `linkedinUrl` when supported. People without `linkedinUrl` stop after step 2. Do not restart the sequence.

Reconcile `emails.json` by ID. Use `email` and `source` for the individual only after reviewing ownership and current role. Label `agencyEmail` as their representative. An `agency` outcome means the agent sufficed. Keep that address out of individual recipient lists, person deduplication and direct-email counts. Retain other indirect options with their status. Remove invalid addresses. Treat catch-all, unknown and unchecked results as unverified. Record `outcome` in plain language for missing inputs, exhausted sources, pending jobs or restricted checks. For `no_linkedin` the first two steps ran and the last step lacked a profile. A missing email stays unresolved. Avoid a second paid verification of a verified lookup. The script waits up to ten minutes per batch and returns earlier on completion. If an operation is pending or a read fails, use `company_contact_get` with its saved `jobId` and `--refresh` only on the reader. Never repeat a paid submission after an uncertain response. Report missing tools or errors and use a public alternative channel.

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
