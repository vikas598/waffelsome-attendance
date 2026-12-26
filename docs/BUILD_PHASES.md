# Build phases

Finish and verify one phase before starting the next. Phases 1 to 4 are day 1; phases 5 to 8 are day 2.

## Phase 1: foundation
Build: repo structure from `DESIGN.md`, Neon connection (pooled for the app, direct for Alembic), a separate Neon test branch, settings, database session, SQLAlchemy models, first Alembic migration, error format, `/health`, Vite app with Tailwind and routing.
Done when: `alembic upgrade head` on an empty database gives the same tables, constraints, indexes and trigger as `docs/schema.sql`, and both apps start.

## Phase 2: login, outlets and employees
Build: register, login, refresh, logout, change password, role checks, create-admin command, admins, outlets, shift policies, employee list, approve, reject, status, reset password, transfer, shift, salary, temporary assignments, audit log writes, and the admin screens for them.
Done when: a new installation shows no outlets and prompts the admin to add one; approval is refused until an active outlet exists; invalid coordinates are rejected; a pending or suspended user cannot use employee routes; an employee gets 403 on every admin route.

## Phase 3: attendance
Build: distance check, attendance day, check-in, checkout, missed-checkout handling, Cloudinary private upload, `/me/today`, history, and the employee screens with in-page camera and GPS. No gallery picker.
Done when tests cover: inside and outside the radius; second check-in on the same day; 6 PM to 2 AM shift; check-in at 12:30 AM; month-end overnight shift; open session past 14 hours, then a new check-in; checkout outside the radius; temporary outlet; red, orange and green limits for 8 and 10 hours.

## Phase 4: first deployment
Build: production settings, deployment files, `/api` forwarding from the frontend host, step-by-step deployment notes.
Done when: check-in and checkout work on a real phone over HTTPS. A person must do this check.

## Phase 5: requests and leave
Build: missed check-in and checkout requests with approval, leave preview, submit, cancel, approve, reject, override, notifications, and their screens.
Done when tests cover: approving a request recalculates hours; fifth leave day in a month is unpaid; leave across two months; overlap refused; third leave at an outlet refused without a reason and allowed with one; two simultaneous approvals cannot both take the last place.

## Phase 6: salary and dashboard
Build: monthly summary service, salary estimates, finalize, reopen, dashboard, performance table, overtime leaderboard, best performer, CSV download, and their screens.
Done when tests cover: Rs 15,000 salary with 2 absent days gives a 1,153.85 deduction and 13,846.15 payable; a fully absent month gives zero, not a negative; overtime does not change salary; days before joining are not absent; reopening keeps both versions; changes to a finalized month are refused.

## Phase 7: jobs and Google Sheets
Build: `/internal/jobs/run` with secret header, missed-checkout alerts, 45-day photo and coordinate deletion, sheet sync with retries, sync status screen, audit log screen, settings screen.
Done when: running the job twice causes no duplicates; a Sheets failure does not affect attendance and appears to the admin; no photos or coordinates reach the sheet.

## Phase 8: final check
Build: README, final deployment.
README structure: blockquote tagline and shields.io badges at the top, `---` between sections, tables for file responsibilities, environment variables, key design decisions and tech stack, an ASCII architecture diagram, numbered "How It Works", and a feature list in subsections.
Done when: every item in SRS section 9 is checked and listed as pass or fail with evidence.
