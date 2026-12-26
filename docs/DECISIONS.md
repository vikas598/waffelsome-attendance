# Decisions

Business decisions are in SRS section 10. This file records technical choices. Add new rows at the bottom.

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-12-26 | One FastAPI service, one React app | About 80 users and a two-day build |
| 2026-12-26 | Dashboard polls every 30 seconds, no WebSockets | Enough at this size |
| 2026-12-26 | Background work runs through `/internal/jobs/run`, called every 5 minutes | Works on hosts that sleep when idle |
| 2026-12-26 | Open months are calculated live; only finalized months are stored | Avoids stale totals |
| 2026-12-26 | Google Sheets sync uses a queue table | An outage never blocks attendance |
| 2026-12-26 | First admin is created by a command | No public route can create an admin |
