# Progress

**Current phase:** 3 (not started). Phase 2 is done.

| Phase | Status | Notes |
| --- | --- | --- |
| 1. Foundation | Done | PostgreSQL 18, both apps start, migration `0001` applied to the main Neon database |
| 2. Login, outlets, employees | Done | 92 backend tests pass, frontend builds, main screens walked through in a browser, migration `0002` applied to the main Neon database |
| 3. Attendance | Not started | Employee routes use `ActiveEmployee` from `app/core/auth.py` |
| 4. First deployment | Not started | Needs a check on a real phone |
| 5. Requests and leave | Not started | Admin alerts for new registrations are already stored; nothing shows them yet |
| 6. Salary and dashboard | Not started | |
| 7. Jobs and Google Sheets | Not started | Outlet and employee changes already queue rows in `sheet_sync_jobs` |
| 8. Final check | Not started | |

## Next step
1. Project owner: create a Neon project in Singapore on PostgreSQL 18 with a test branch, and put its three URLs in `.env`.
2. Agent: check the three hosts are in `ap-southeast-1` without printing the URLs, run the tests, then `alembic upgrade head`.
3. Project owner: set `JWT_SECRET` in `.env` (the app will not start without it), then run `create-admin` (see `AGENTS.md`). Do this after the move, so the account is in the new database.
4. Settle the Phase 3 questions below, one at a time, then plan Phase 3 in plan mode.

## Checked in Phase 2
In a browser against a throwaway database on the test branch: empty outlet list, add outlet with map preview, add shift, register, approve, suspend, salary change, transfer, temporary cover and its removal, shift change, name edit, password reset and the forced change.

Covered by backend tests but not clicked through: reject, deactivate and reactivate, adding an admin, editing an existing outlet or shift. Nothing has been tried on a real phone.

## Known problems
- The Neon project is in US East (Ohio). Tests take about 15 minutes, and each action in the app takes several seconds from India. A move to Singapore is agreed and not yet done (see "Next step"). Host the backend near the database.
- The frontend has no automated tests. Adding them needs a new dependency.
- The employee count on an outlet leaves out people whose joining date or transfer is still in the future.
- Temporary cover is checked against the home outlet on its first day only, so a later transfer can overlap cover at the same outlet.
- Registration has no attempt limit. The SRS asks only for one on login.
- Starlette warns that `TestClient` with `httpx` is deprecated in favour of `httpx2`. Changing the dependency needs approval.

## Open questions to settle before each phase
Ask one at a time.

- Phase 3: when is a GPS reading too inaccurate to accept? Can someone check in on an approved leave day?
- Phase 3 and 6: does an incomplete day show a full shift of short time?
- Phase 3: `DESIGN.md` allows postponing temporary assignments, but the SRS requires them. Assigning them is built; check-in must use them.
- Phase 5: past-dated leave, cancelling approved leave, and which outlet's limit applies after a transfer or temporary assignment.
- Phase 6: salary for mid-month joiners (as written they get the full month), leavers and salary changes.
- Phase 6: suspended days would count as absent, and no suspension history is stored.
- Phase 6: `monthly_summaries` has no required shift or required time column, though the SRS lists them.
- Phase 6: the SRS asks for date-range filtering, but the performance endpoint takes only a month. Also: transferred employees' totals, finalizing with pending requests, best-performer ties.

## Waiting on a person
- Wafflesome to confirm the items in SRS section 10.3.
- Accounts: Cloudinary, Google service account with a blank Sheet, hosting.
