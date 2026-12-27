# Progress

**Current phase:** 5 (not started). Phase 4 is done.

| Phase | Status | Notes |
| --- | --- | --- |
| 1. Foundation | Done | PostgreSQL 18, both apps start, migration `0001` applied to the main Neon database |
| 2. Login, outlets, employees | Done | 92 backend tests pass, frontend builds, main screens walked through in a browser, migration `0002` applied to the main Neon database |
| 3. Attendance | Done | 153 backend tests pass, frontend builds, check-in, checkout and history walked through in a browser with a simulated camera and GPS, private upload checked on Cloudinary |
| 4. First deployment | Done | On Render, using the `trial` database. The project owner confirmed check-in and checkout on a real phone over HTTPS |
| 5. Requests and leave | Not started | Admin alerts for new registrations are already stored; nothing shows them yet |
| 6. Salary and dashboard | Not started | |
| 7. Jobs and Google Sheets | Not started | Outlet and employee changes already queue rows in `sheet_sync_jobs` |
| 8. Final check | Not started | |

## Next step
1. Settle the Phase 5 questions below, one at a time, then plan Phase 5 in plan mode.
2. Project owner: delete the test photos in Cloudinary (`wafflesome/attendance`).
3. Before staff use: follow "Before staff use it" in `docs/DEPLOYMENT.md`.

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
- The Neon project is in Singapore (`ap-southeast-1`), with migrations applied through `0002`. The full test run takes about 11 minutes from India. Host the backend near the database.
- Admins cannot view attendance or photos yet, and no phase in `BUILD_PHASES.md` names that screen. Raise it before Phase 6.
- Photos are kept until the Phase 7 deletion job exists, including any from deployment testing. A photo that cannot be deleted after a failed save is only logged.
- Phase 6 must decide what finalizing does with a session still open.
- Phase 7's job must call `close_stale_sessions` for every employee with an open session.
- The frontend has no automated tests. Adding them needs a new dependency.
- The employee count on an outlet leaves out people whose joining date or transfer is still in the future.
- Temporary cover is checked against the home outlet on its first day only, so a later transfer can overlap cover at the same outlet.
- Registration has no attempt limit. The SRS asks only for one on login.
- Starlette warns that `TestClient` with `httpx` is deprecated in favour of `httpx2`. Changing the dependency needs approval.

## Open questions to settle before each phase
Ask one at a time.

- Phase 5: which four days in a month are paid, including after check-in returns a leave day; which outlet's limit applies after a transfer or temporary assignment; how old a missed check-in or checkout request may be. Cancelling is covered by `DESIGN.md`: an employee may cancel before the leave starts.
- Phase 6: salary for mid-month joiners (as written they get the full month), leavers and salary changes.
- Phase 6: suspended days would count as absent, and no suspension history is stored.
- Phase 6: `monthly_summaries` has no required shift or required time column, though the SRS lists them.
- Phase 6: the SRS asks for date-range filtering, but the performance endpoint takes only a month. Also: transferred employees' totals, finalizing with pending requests, best-performer ties.

## Waiting on a person
- Wafflesome to confirm the items in SRS section 10.3.
- Accounts: Google service account with a blank Sheet.
