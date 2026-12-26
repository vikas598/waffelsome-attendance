# Decisions

Business decisions are in SRS section 10. This file records technical choices. Add new rows at the bottom.

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-12-26 | One FastAPI service, one React app | About 80 users and a two-day build |
| 2026-12-26 | Dashboard polls every 30 seconds, only while its tab is visible; no WebSockets | Enough at this size; a hidden tab should not keep the database awake |
| 2026-12-26 | Background work runs through `/internal/jobs/run`, called every 30 minutes | Lets Neon and idle hosts sleep; check-in applies the cutoff itself, so a late job blocks no one |
| 2026-12-26 | Open months are calculated live; only finalized months are stored | Avoids stale totals |
| 2026-12-26 | Google Sheets sync uses a queue table, tried right after each change and retried by the job | An outage never blocks attendance |
| 2026-12-26 | First admin is created by a command | No public route can create an admin |
| 2026-12-26 | PostgreSQL 16 on Neon instead of Docker, with a separate branch for tests | No local database to run; tests stay away from real data |
