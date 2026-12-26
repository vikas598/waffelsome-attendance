# Progress

**Current phase:** 1 (built, not finished: waiting on the PostgreSQL version)

| Phase | Status | Notes |
| --- | --- | --- |
| 1. Foundation | Waiting | Code done and both apps start. Migration not yet applied to the main Neon database |
| 2. Login, outlets, employees | Not started | |
| 3. Attendance | Not started | |
| 4. First deployment | Not started | Needs a check on a real phone |
| 5. Requests and leave | Not started | |
| 6. Salary and dashboard | Not started | |
| 7. Jobs and Google Sheets | Not started | |
| 8. Final check | Not started | |

## Next step
Settle the PostgreSQL version (below), run `cd backend && uv run pytest`, then `cd backend && uv run alembic upgrade head`. Then plan Phase 2.

## Known problems
- The Neon databases run PostgreSQL 18, but the project specifies 16. `test_database_server_is_postgres_16` fails for this reason; the other tests pass, including the schema comparison on 18.
- Starlette warns that `TestClient` with `httpx` is deprecated in favour of `httpx2`. Changing the dependency needs approval.

## Open questions to settle before each phase
Ask one at a time.

- Phase 2: the SRS requires login attempt limits, but the schema has nowhere to record attempts.
- Phase 2: a shift set for every employee at approval would mean an outlet's shift never applies; a new install also has no default shift.
- Phase 2: phone number normalisation (`+91`), password rules, employee code format, forced change of a temporary password.
- Phase 3: when is a GPS reading too inaccurate to accept? Can someone check in on an approved leave day?
- Phase 3 and 6: does an incomplete day show a full shift of short time?
- Phase 3: `DESIGN.md` allows postponing temporary assignments, but the SRS requires them.
- Phase 5: past-dated leave, cancelling approved leave, and which outlet's limit applies after a transfer or temporary assignment.
- Phase 6: salary for mid-month joiners (as written they get the full month), leavers and salary changes.
- Phase 6: suspended days would count as absent, and no suspension history is stored.
- Phase 6: `monthly_summaries` has no required shift or required time column, though the SRS lists them.
- Phase 6: the SRS asks for date-range filtering, but the performance endpoint takes only a month. Also: transferred employees' totals, finalizing with pending requests, best-performer ties.

## Waiting on a person
- Choose the PostgreSQL version: a Neon project on 16, or change the project to 18.
- Wafflesome to confirm the items in SRS section 10.3.
- Accounts: Cloudinary, Google service account with a blank Sheet, hosting.
