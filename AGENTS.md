# Wafflesome attendance system

Employee attendance, leave and salary-estimate web app for multiple cafe outlets. Two-day build.

## Read first
- `docs/SRS.md`: what to build. Wins over the other files on business rules.
- `docs/DESIGN.md`: architecture, endpoints, error codes, project structure.
- `docs/schema.sql`: tested PostgreSQL schema, also verified on 18. Match its tables, constraints and names exactly.
- `docs/BUILD_PHASES.md`: build order. Work on one phase at a time.
- `docs/PROGRESS.md`: what is done, what is next, known problems. Read it at the start of every session.
- `docs/DECISIONS.md`: choices already made and why. Do not reverse one without asking.

If two files disagree, or a rule is missing, stop and ask. Ask one question at a time.

## Stack
FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, pytest. React, TypeScript, Vite, Tailwind. PostgreSQL 18 on Neon.

## Database (Neon)
- The app uses `DATABASE_URL` (Neon pooled connection).
- Alembic uses `DATABASE_URL_UNPOOLED` (Neon direct connection).
- Tests use only `TEST_DATABASE_URL`, a separate Neon branch. Tests must refuse to run if it is missing or points to the same database host as either of the other two, ignoring `-pooler` in the host name.
- Use `pool_pre_ping=True` and a small pool, because Neon sleeps when idle.
- Don't rely on session-level state such as `SET` or session advisory locks. Row locks inside a transaction are fine.

## Rules that are easy to get wrong
- The outlets table starts empty. Admin enters every outlet with its coordinates and radius. Never seed, hardcode or invent outlets outside tests.
- No OTP. Login is phone and password, with admin approval.
- Attendance day is 5 AM to 5 AM Asia/Kolkata. A 6 PM to 2 AM shift belongs to the day it started. Store timestamps in UTC.
- One check-in (photo and GPS) and one checkout (GPS only) per attendance day. Use server time, never the phone's.
- A session open for 14 hours becomes `incomplete` and must not block the next check-in. Check this at check-in too, not only in the job.
- An incomplete day counts zero hours but is not absent, so nothing is deducted.
- Each completed short day is deducted: salary / 26 x minutes short / that day's shift minutes. Each day stands alone: overtime never makes up for it.
- Overtime is displayed only. It never changes salary.
- Deduction = (absent + unpaid leave days) x salary / 26, plus the short time deduction, never more than the salary.
- Four paid leave days per calendar month, then unpaid. No weekly off.
- Two approved leaves per outlet per day. Admin may override with a reason. Lock the outlet row while counting.
- Changes to a finalized month are refused until an admin reopens it.
- Employee routes take the employee from the token, never from the URL or body.

## Code conventions
- Routers stay thin. Business rules live in `backend/app/services`.
- Each admin action, its audit log entry, notification and sheet sync job go in one transaction.
- Read limits (cutoff, divisor, leave limits) from `app_settings`, not constants.
- Test against real PostgreSQL, not SQLite: the schema uses exclusion constraints.
- Secrets only in `.env`, which is never committed. Keep `.env.example` current.

## Do
- Read the relevant files before editing them, and follow the patterns already there.
- Plan first when a change touches more than three files, then wait for approval.
- Make the smallest change that solves the task.
- Write a failing test before fixing a bug. Find the cause before changing code.
- Validate input in the backend even when the frontend already does.
- Commit after each working step with a clear message, such as `feat: add outlet creation`.

## Don't
- Don't build ahead of the current phase or add features the SRS does not ask for.
- Don't delete, skip or weaken a test to make it pass.
- Don't add a dependency, change the stack or alter the schema without asking. Schema changes need a new Alembic migration; never edit one that has been applied.
- Don't read, print, log or commit secrets. Never ask for them in chat. Tell the user which variable to set in `.env`.
- Don't log passwords, tokens, photos or GPS coordinates.
- Don't run destructive commands (dropping a database, deleting volumes, force push, hard reset) or touch the production database without approval.
- Don't push or deploy unless asked.
- Don't leave fake data, TODO stubs or silent error handling and call the work finished.
- Don't guess when a rule is unclear. Ask.

## Commands
Created in Phase 1. Correct this list if any command changes.

| Task | Command |
| --- | --- |
| Apply migrations | `cd backend && uv run alembic upgrade head` |
| Try the Amazon key for face checks | `cd backend && uv run python -m app.cli check-face-key` |
| Create the first admin | `cd backend && uv run python -m app.cli create-admin` |
| Run backend | `cd backend && uv run uvicorn app.main:app --reload` |
| Test backend | `cd backend && uv run pytest` |
| Run frontend | `cd frontend && npm run dev` |
| Check frontend | `cd frontend && npm run build` |
| Build the phone app's web files | `cd frontend && npm run build:app` |
| Copy them into the Android project (Node 24) | `cd frontend && npm run sync:app` |
| Build the test Android app (`JAVA_HOME` = Android Studio's `jbr` folder, `ANDROID_HOME` = the SDK folder) | `cd frontend/android && ./gradlew assembleDebug` |

## Definition of done for a phase
Tests pass, the app runs, and you have reported what was built, what was tested and anything left out. Never claim something works without running it.

## End of every session
Update `docs/PROGRESS.md`, and add any new choice to `docs/DECISIONS.md`. Another agent should be able to continue from these files alone.
