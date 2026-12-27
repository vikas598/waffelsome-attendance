# Progress

**Current phase:** 6 (not started). Phase 5 is deployed. The admin attendance screen is built but not deployed.

| Phase | Status | Notes |
| --- | --- | --- |
| 1. Foundation | Done | PostgreSQL 18, both apps start, migration `0001` applied to the main Neon database |
| 2. Login, outlets, employees | Done | 92 backend tests pass, frontend builds, main screens walked through in a browser, migration `0002` applied to the main Neon database |
| 3. Attendance | Done | 153 backend tests pass, frontend builds, check-in, checkout and history walked through in a browser with a simulated camera and GPS, private upload checked on Cloudinary |
| 4. First deployment | Done | On Render, using the `trial` database. The project owner confirmed check-in and checkout on a real phone over HTTPS |
| 5. Requests and leave | Done | 196 backend tests: 195 passed in one full run, and one added with a later fix passed on its own. Frontend builds, leave, missed entries and alerts walked through in a browser. No migration. Deployed to Render on 2026-12-27 |
| 6. Salary and dashboard | Not started | |
| 7. Jobs and Google Sheets | Not started | Outlet and employee changes already queue rows in `sheet_sync_jobs` |
| 8. Final check | Not started | |

## Next step
1. Project owner: try leave, a missed entry and alerts on a real phone.
2. When the project owner asks: push, then press Manual Deploy on both Render services, for the admin attendance screen. No migration is needed.
3. Settle the Phase 6 questions below, one at a time, then plan it.
4. Project owner: delete the test photos in Cloudinary (`wafflesome/attendance`).
5. Before staff use: follow "Before staff use it" in `docs/DEPLOYMENT.md`.

## Admin attendance screen (added before Phase 6)
207 backend tests pass in one run and the frontend builds. In a browser against a throwaway database: today's list, a wider date range typed by keyboard, a photo shown from a local stand-in, a corrected day with its approver and reason, the link from an employee's page with their request history, and a phone-width layout. On the real Cloudinary account, one generated picture: the link opened it, a 15 second link was refused with 401 after 40 seconds, and the picture was then deleted.

Covered by backend tests but not clicked through: the outlet and status filters and the second page. A real check-in photo has not been opened through the screen.

## Checked in Phase 5
In a browser against a throwaway database on the test branch, with made-up people: asking for leave across two months with its preview, the outlet limit flagged and approved with a reason, cancelling approved leave, a missed check-in and a missed checkout sent and approved, the resulting hours in history, and alerts for both roles with mark all read. The employee's alerts screen was also checked at phone width.

The lock that stops two admins taking the last place was confirmed by removing it: the test then fails.

Covered by backend tests but not clicked through: rejecting, a day worked while on leave, and the warnings after a transfer or cover. None of the new screens has been tried on a real phone.

Deployed at commit `96b8ba2`. On the live site without signing in: `/leave`, `/fix`, `/alerts` and `/admin/requests` load, the health check answers, and the new `/api` routes ask for a sign-in.

## Checked in Phase 4
On the live site without signing in: `/`, `/admin` and `/history` load, the sign-in page shows, `/api` answers from the backend, a POST body and `Set-Cookie` pass through, and the two safety headers are set. Render asked for a person to approve the route change in the Blueprint sync.

On a real phone, by the project owner (2026-12-27): check-in and checkout work. Staying signed in after a page reload was not reported separately.

## Checked in Phase 3
In a browser at phone size, against a throwaway database on the test branch, with a simulated camera and GPS and in-memory photo storage: refusal outside the radius, refusal for a rough location, check-in, checkout with confirmation, today and history with each status. On the real Cloudinary account, one generated picture: no public or unsigned access, the signed link worked, then deleted.

Covered by backend tests but not clicked through: an overnight session, temporary cover, returned leave, the incomplete cutoff. A real camera and GPS were first used in Phase 4.

## Checked in Phase 2
In a browser against a throwaway database on the test branch: empty outlet list, add outlet with map preview, add shift, register, approve, suspend, salary change, transfer, temporary cover and its removal, shift change, name edit, password reset and the forced change.

Covered by backend tests but not clicked through: reject, deactivate and reactivate, adding an admin, editing an existing outlet or shift. These screens have not been tried on a real phone.

## Known problems
- The Neon project is in Singapore (`ap-southeast-1`), with migrations applied through `0002`. The full test run takes about 22 minutes from India. Host the backend near the database.
- Photos are kept until the Phase 7 deletion job exists, including any from deployment testing. A photo that cannot be deleted after a failed save is only logged.
- Phase 6 must decide what finalizing does with a session still open.
- Phase 7's job must call `close_stale_sessions` for every employee with an open session.
- The frontend has no automated tests. Adding them needs a new dependency.
- The employee count on an outlet leaves out people whose joining date or transfer is still in the future.
- Temporary cover is checked against the home outlet on its first day only, so a later transfer can overlap cover at the same outlet.
- Registration has no attempt limit. The SRS asks only for one on login.
- The request lists show at most 100 per status and the alerts list the latest 50, with no paging. The request lists also run several queries per request.
- Starlette warns that `TestClient` with `httpx` is deprecated in favour of `httpx2`. Changing the dependency needs approval.

## Open questions to settle before each phase
Ask one at a time.

- Phase 6: salary for mid-month joiners (as written they get the full month), leavers and salary changes.
- Phase 6: suspended days would count as absent, and no suspension history is stored.
- Phase 6: finalizing must add the refusal of changes to a finalized month to leave approval and cancelling, returned leave days, moved leave and missed entry approval. None of them checks it yet.
- Phase 6: `monthly_summaries` has no required shift or required time column, though the SRS lists them.
- Phase 6: the SRS asks for date-range filtering, but the performance endpoint takes only a month. Also: transferred employees' totals, finalizing with pending requests, best-performer ties.

## Waiting on a person
- Wafflesome to confirm the items in SRS section 10.3.
- Accounts: Google service account with a blank Sheet.
