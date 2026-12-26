# Progress

**Current phase:** 2 (not started)

| Phase | Status | Notes |
| --- | --- | --- |
| 1. Foundation | Done | 26 tests pass on PostgreSQL 18, both apps start, migration `0001` applied to the main Neon database |
| 2. Login, outlets, employees | Not started | |
| 3. Attendance | Not started | |
| 4. First deployment | Not started | Needs a check on a real phone |
| 5. Requests and leave | Not started | |
| 6. Salary and dashboard | Not started | |
| 7. Jobs and Google Sheets | Not started | |
| 8. Final check | Not started | |

## Next step
Settle the Phase 2 questions below, one at a time, then plan Phase 2 in plan mode.

## Known problems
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
- Wafflesome to confirm the items in SRS section 10.3.
- Accounts: Cloudinary, Google service account with a blank Sheet, hosting.
