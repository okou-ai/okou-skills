# Tool Reference

Use only enabled Okou-managed data tools and parameters exposed by `okou data describe <tool>`. Do not pass provider-native parameters absent from the schema.

## Platform tools

| Platform | Discover & read | Stats & transcripts |
| --- | --- | --- |
| YouTube | `youtube_search` (`type: "channel"` for channels), `youtube_videos` | `youtube_channel_stats`, `youtube_stats`, `youtube_transcript` |
| TikTok | `tiktok_search`, `tiktok_hashtag_search`, `tiktok_channel_videos` | `tiktok_channel_stats`, `tiktok_stats`, `tiktok_transcript` |
| Instagram | `creator_search` (Instagram accounts by `handle`/`name`/`bio`, not cross-platform), `instagram_reels_search`, `instagram_channel_posts`, `instagram_channel_reels` | `instagram_channel_stats`, `instagram_stats`, `instagram_transcript` |
| Podcasts | `podcast_search` (metadata only; verify hosts/guests in episode sources) | — |
| LinkedIn | `linkedin_profile`, `linkedin_company`, `linkedin_post`, `linkedin_company_posts` | `linkedin_transcript` |
| X / Twitter | General social route; known URLs: `twitter_profile`, `twitter_tweets`, `twitter_tweet`, `twitter_thread` | `twitter_transcript` |
| Facebook | General social route | `facebook_stats`, `facebook_channel_stats`, `facebook_transcript` |
| Xiaohongshu, Douyin, Weibo, WeChat OA, Threads | `social_data_quote` → `social_data_create` (e.g., `{"platform":"xiaohongshu","operation":"search","query":"<topic>","limit":10}`; use `url` to read known content) | Check `okou data describe` per platform |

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

Prepare `$D/selected.json` with public full name, confirmed current employer domain, any checked published addresses from `checks.json`, and optional public `linkedinUrl`:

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

The script deduplicates identities, skips already-verified addresses, and runs the paid lookup stages in order (`work_email_batch` → `work_email_lookup` → `contact_enrich` fallbacks), stopping per person on a verified match, error, or pending job. Wait up to 10 minutes; if pending, read via `company_contact_get` with `--refresh` rather than resubmitting a paid call. Do not re-verify a verified lookup result.

## Saved jobs & compacting responses

| Pending task | Reader (`okou data call ... --refresh`) |
| --- | --- |
| Profile / contact / company / email job | `company_contact_get` with `jobId` |
| `web_contents` job | `web_contents_get` with `jobId` |
| Platform lookup (`linkedin_*`, `twitter_*`, `facebook_*`, `instagram_*`, `tiktok_*`, `youtube_*`) | `social_lookup_get` with `jobId` |
| `social_data_create` | `social_data_get` with `jobId` |

Read running jobs rather than resubmitting. `compact.py` downloads linked JSON payloads beside the response for list/item inspection and reports download failures without re-running paid queries.
