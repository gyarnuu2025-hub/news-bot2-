# Construction AI Bot — Phase 2

Records text and photo/document captions from Telegram groups, provides the
admin-only `/report` and `/stats` commands from Phase 1, and adds Burmese AI
summaries:

- `/summary` creates today's AI summary on demand (admin only), using
  `AI_PROVIDER` (default `groq`).
- `/summary_groq` and `/summary_gemini` test one provider explicitly.
- `/summary_compare` sends Groq and Gemini summaries from the same snapshot
  so their Burmese quality can be compared. Both API keys must be set.
- The automatic 16:00 summary still uses only `AI_PROVIDER`; comparison
  commands do not change the automatic provider.
- The same summary is sent automatically every day at `SUMMARY_TIME`
  (default `16:00`, `Asia/Yangon`) to `SUMMARY_RECIPIENT_IDS`.
- If the bot restarts after the scheduled time, it sends that day's summary
  after startup instead of skipping the day.
- If the AI service is unavailable or its key is missing, the bot sends the
  original chronological report instead of sending nothing.
- Existing Phase 1 messages remain in the same database. Phase 2 only adds
  summary-delivery tracking tables; no database reset or migration is needed.

## Required Railway variables

- `BOT_TOKEN`
- `ADMIN_IDS` — comma-separated Telegram user IDs allowed to use admin commands
- AI keys for the providers you want to use:
  - `GROQ_API_KEY` for Groq
  - `GEMINI_API_KEY` for Gemini
  - Set both keys to use `/summary_compare`.

Never put real tokens or API keys in GitHub or chat. Enter them only in
Railway Variables.

## Optional variables

- `SUMMARY_RECIPIENT_IDS` — comma-separated Telegram user IDs for the automatic
  summary. If omitted, `ADMIN_IDS` receive it. Set this to one ID if only one
  person should receive it.
- `SUMMARY_TIME=16:00`
- `TIMEZONE=Asia/Yangon`
- `DB_PATH=data/construction.db`
- `GROQ_MODEL` — overrides Groq's default model (`qwen/qwen3.8-27b`).
- `GEMINI_MODEL` — overrides Gemini's default model (`gemini-4-hydrogen`).
- `AI_MODEL` — legacy override for the provider selected by `AI_PROVIDER`.
- `AI_TIMEOUT_SECONDS=90`

On Railway, keep the persistent volume mounted at `/app/data` so the SQLite
database and summary-delivery records survive redeploys.
