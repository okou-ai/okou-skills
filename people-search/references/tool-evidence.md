# Tool Reference

Use only enabled Okou-managed data tools and parameters exposed by `okou data describe <tool>`. Do not pass provider-native parameters absent from the schema.

## Platform tools

| Platform | Discover & read | Stats & transcripts |
| --- | --- | --- |
| YouTube | `youtube_search` (`type: "channel"` for channels), `youtube_videos` | `youtube_channel_stats`, `youtube_stats`, `youtube_transcript` |
| TikTok | `tiktok_search`, `tiktok_hashtag_search`, `tiktok_channel_videos` | `tiktok_channel_stats`, `tiktok_stats`, `tiktok_transcript` |
| Instagram | `creator_search` (Instagram accounts by `handle`/`name`/`bio`, not cross-platform), `instagram_reels_search`, `instagram_channel_posts`, `instagram_channel_reels` | `instagram_channel_stats`, `instagram_stats`, `instagram_transcript` |
| Podcasts | `podcast_search` (metadata only; verify hosts/guests in episode sources) | — |
| LinkedIn | `linkedin_profile`, `linkedin_company`, `linkedin_post`, `linkedin_company_posts`. For member posts and comments see [social data](#social-data). | `linkedin_transcript` |
| Threads | [Social data](#social-data) for post or account search, profiles, posts and comments | Check the returned fields |
| X / Twitter | General social route; known URLs: `twitter_profile`, `twitter_tweets`, `twitter_tweet`, `twitter_thread` | `twitter_transcript` |
| Facebook | General social route | `facebook_stats`, `facebook_channel_stats`, `facebook_transcript` |
| Xiaohongshu, Douyin, Weibo, WeChat OA | [Social data](#social-data), e.g. `{"platform":"xiaohongshu","operation":"search","query":"<topic>","limit":10}` | Check `okou data describe` per platform |

### Social data

Quote with `social_data_quote`. If within scope and budget, pass the same input once to `social_data_create`. Supply a public HTTPS `url` for known content.

- **Threads.** Search posts with `{"platform":"threads","operation":"search","query":"<topic>","limit":10}`. Add `"type":"account"` to find accounts instead. Omit `sort` and `date`. Filter locally by `posted_at`. Use `inspect` for profiles or posts, `posts` for a profile and `comments` for a post.
- **LinkedIn.** There is no keyword `search` here. Discover URLs via `web_search` or people search. Use `inspect` for members, companies or posts and `posts` for members or companies. For comments, pass `{"platform":"linkedin","operation":"comments","url":"<public post URL>","limit":10}` with `/posts/…` or `/feed/update/urn:li:activity:…`. Skip `/pulse/` articles and omit `sort` for comments.
- **Evidence.** Keep names, handles and profile URLs (e.g. `author_name`, `author_username`, `author_url`) separate from post links and dates. Read the original text in the saved result. Verify the author's role and fit before enrichment.
- **Next page.** If more matches are needed, the page yields useful leads and `collection.continuationAvailable` is true, use the latest successful page's `jobId` for `social_data_quote_continuation` then `social_data_continue` within budget. Each page costs extra. Read the new job and deduplicate.

## Professional profiles and email

- **`people_search_structured`**: requires at least one of `titles`, `companyNames`, `companyDomains`, `countries` (full country names, profile location), or `skills`. Exact matches (OR within a field, AND across fields), current employment only, no semantic `query`. Paginate with `scrollToken`; every returned record is billable.
- **`contact_search`**: returns masked previews (`has_email` does not reveal the address). Enrich only selected IDs via `contact_enrich`.
- **Single-purpose paid lookups** (outside the waterfall; read `result.body.output`):
  - `company_email_search` (`domain`, `emailType`: `generic`/`personal`/`any`) — only `valid_emails` are verified; never assign a generic inbox to a named person without evidence.
  - `decision_maker_search` (`domain`, `departments`) — verify matched person and role before using `valid_email`.
  - `email_reverse_lookup` (`email`) — verify `person_status` and corroborate the profile.
- **Web search/extraction**: `web_search` supports `query`, `limit` (max 10), `recency`, and `domains` (up to 20); `web_contents` accepts only `urls` (1–20 per batch).

## Work email waterfall

Run by default for selected, confirmed people still missing a verified email (skip anyone who already has a verified usable email). Check published emails first with `check_emails.py` (handles DNS + `email_verify` + one `email_recheck` on `accept_all`/`unknown`).

Prepare `$D/selected.json` with public name, confirmed employer domain, checked addresses and a confirmed public LinkedIn profile when available. For [missing domains](#review-missing-contacts), skip the batch for that person.

```json
[
  {"name": "Alex Chen", "domain": "example.org", "emails": ["alex@example.org"], "linkedinUrl": "https://www.linkedin.com/in/alex-chen"},
  {"name": "Sam Lee", "domain": "example.com", "emails": []}
]
```

Run once:

```bash
python3 "$S/scripts/work_emails.py" "$D/selected.json" "$D/checks.json"
```

The script deduplicates people and runs `work_email_batch` → `work_email_lookup` → `contact_enrich` fallbacks. Allow up to 10 minutes for the batch. On a batch `mismatch` with a confirmed profile, the single lookup uses only `linkedinUrl`. A valid result here sets `reviewEmail` and `lookup: needs_review`, pausing purchases for this person.

### Review missing contacts

Skip verified contacts, opt-outs and blocked rows. For errors or pending results, see [saved jobs](#saved-jobs).

- **Profile match.** If the employer domain is unknown, try `work_email_lookup` once with only a confirmed public `linkedinUrl`. For this result or `reviewEmail`, require `valid` and independent evidence linking the person, current employer and email domain before using the address. Withhold stale or unconfirmed matches.
- **Completed miss or inconclusive result.** Check the person's profile, staff directory or agency page. Verify only newly published addresses with `check_emails.py`. If evidence confirms a different staff email domain, try one targeted `work_email_lookup` with the name and new domain within budget. Require `valid` and confirmed identity. Stop without fresh evidence. Never rerun the list.

## Saved jobs

| Pending task | Reader (`okou data call ... --refresh`) |
| --- | --- |
| Profile / contact / company / email job | `company_contact_get` with `jobId` |
| `web_contents` job | `web_contents_get` with `jobId` |
| Platform lookup (`linkedin_*`, `twitter_*`, `facebook_*`, `instagram_*`, `tiktok_*`, `youtube_*`) | `social_lookup_get` with `jobId` |
| `social_data_create`, `social_data_continue` | `social_data_get` with the returned `jobId` |

The CLI retries transient connection and marked read-only failures. Refresh pending jobs through their readers. If only a social request ID survived, check `social_data_list` with `requestIds`. Never replay a paid submission after an error or uncertain outcome. Continue independent searches. Check the result for success even when the job is `done`. `compact.py` caches linked JSON and reports download failures without resubmitting.
