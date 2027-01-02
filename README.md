# Wafflesome attendance

> Attendance, leave and salary estimates for a chain of cafes: staff check in from their own phone at the outlet, admins see every outlet in one place.

![Status](https://img.shields.io/badge/status-prototype-orange)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-7-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white)

**This is a prototype.** It runs on free plans and test data. See [Paid services for real use](#paid-services-for-real-use) before staff depend on it.

---

## Features

### For employees
- Register with a phone number and password; an admin approves the account.
- Check in with a live camera photo and location, check out with location.
- See daily status, worked hours, short time, overtime and the month's estimated pay.
- Ask for leave, see the paid and unpaid split first, and cancel before it starts.
- Ask to fix a missed check-in or checkout.
- In-app alerts.

### For admins
- Add outlets with their own location and check-in radius. None are built in.
- Approve staff; set outlet, shift and salary; transfer or add temporary cover.
- View attendance with check-in photos.
- Approve or reject leave and missed entries, with a limit of people on leave per outlet per day.
- Dashboard, performance table, best performer and overtime leaderboard.
- Estimated payroll, finalize and reopen a month, CSV download.
- Change the rules (cutoff, leave limits, salary divisor, retention), read the audit log.

### In the background
- Missed checkouts are marked and admins alerted.
- Photos and locations are deleted after 45 days.
- Records are copied one way to a Google Sheet, with retry for failures.

---

## Architecture

```
          Phone or computer browser
                     |
                     | HTTPS
                     v
     +-------------------------------+
     |  Static site (React)          |
     |  forwards /api/*              |
     +---------------+---------------+
                     |
                     v
     +-------------------------------+      POST /api/v1/internal/jobs/run
     |  API (FastAPI)                | <--- scheduler, every 30 minutes
     +-------+-----------+-----------+
             |           |           |
             v           v           v
       PostgreSQL    Cloudinary   Google Sheets
       (Neon)        (private     (one-way copy)
                      photos)
```

---

## How It Works

1. An admin adds a shift and an outlet with its latitude, longitude and radius.
2. An employee registers. Until approved they can only see that they are waiting.
3. The admin approves them with an outlet, joining date, salary and, if needed, their own shift.
4. **Check-in** needs a live photo and a location inside the outlet's radius, accurate to 50 m or better.
5. **Checkout** needs the location only. There is one check-in and one checkout per attendance day, which runs from 5 AM to 5 AM India time.
6. A session still open after 14 hours becomes *incomplete*. It counts no hours, is not an absence, and does not block the next check-in.
7. Leave: four paid days a month, then unpaid. Approving more than two people on leave at an outlet needs a reason.
8. **Estimated pay** is the salary for the days employed, less salary ÷ 26 for each absent or unpaid leave day and the missed share of each short day, never below zero. Overtime is shown but never changes pay.
9. Once a month ends, the admin finalizes it. Changes are then refused until it is reopened, and both versions are kept.
10. After each change the Google Sheet is updated; the scheduled job retries anything that failed.

The rules in full are in [docs/SRS.md](docs/SRS.md) and [docs/DECISIONS.md](docs/DECISIONS.md).

---

## Tech stack

| Layer | Used |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic 2, pytest, `uv` |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4 |
| Database | PostgreSQL 18 on Neon |
| Photos | Cloudinary, private files opened through expiring links |
| Reporting copy | Google Sheets API |
| Hosting | Render; GitHub Actions runs the job during the prototype |

---

## Run it on your computer

You need [uv](https://docs.astral.sh/uv/), Node 22, and a PostgreSQL database on Neon with a second, separate branch for tests.

1. Copy `.env.example` to `.env` and fill it in.
2. Prepare the database and the first admin:
   ```bash
   cd backend
   uv sync
   uv run alembic upgrade head
   uv run python -m app.cli create-admin
   ```
3. Run the backend (in `backend/`):
   ```bash
   uv run uvicorn app.main:app --reload
   ```
4. Run the frontend (in a second terminal):
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
5. Open http://localhost:5173.

| Task | Command |
| --- | --- |
| Test the backend | `cd backend`, then `uv run pytest` |
| Check the frontend | `cd frontend`, then `npm run build` |

Tests wipe the database named by `TEST_DATABASE_URL`, and refuse to run if it shares a host with the app's database. The frontend has no automated tests.

To put it online, follow [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## Environment variables

Secrets live only in `.env` (or the host's settings) and are never committed.

| Variable | What it is |
| --- | --- |
| `DATABASE_URL` | Neon **pooled** connection, used by the app |
| `DATABASE_URL_UNPOOLED` | Neon **direct** connection, used by migrations |
| `TEST_DATABASE_URL` | A separate Neon branch, used only by tests |
| `JWT_SECRET` | Signs sign-in tokens |
| `CLOUDINARY_URL` | Photo storage; without it only check-in fails |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | The service account key file; optional |
| `GOOGLE_SHEET_ID` | The Sheet to copy into; one Sheet per database |
| `JOBS_SECRET` | At least 32 characters; the scheduler sends it |
| `APP_ENV` | `production` on the server, which turns the API docs pages off |

---

## Project files

| Path | Responsibility |
| --- | --- |
| `backend/app/routers/` | HTTP routes, kept thin |
| `backend/app/services/` | The business rules |
| `backend/app/models/`, `schemas/` | Database models and request or response shapes |
| `backend/app/core/` | Settings, sign-in, database session, errors |
| `backend/alembic/` | Database migrations |
| `backend/tests/` | Tests against real PostgreSQL |
| `frontend/src/admin/`, `employee/` | The two sets of screens |
| `frontend/src/components/`, `api/` | Shared parts and the API client |
| `render.yaml` | The two Render services |
| `.github/workflows/jobs.yml` | The prototype's scheduler |
| `docs/` | Requirements, design, schema, decisions, progress, deployment, acceptance |

---

## Key design decisions

| Decision | Why |
| --- | --- |
| No OTP: phone and password, approved by an admin | Simple for a small, known team |
| Server time, never the phone's | A phone clock can be changed |
| Open months are calculated live; only finalized months are stored | No stale totals |
| Sheet rows are queued and sent after the response | A Google outage never blocks attendance |
| The job runs every 30 minutes, and check-in applies the cutoff itself | The database and server can sleep, and a late job blocks nobody |
| The site and `/api` share one address | The sign-in cookie works without cross-site settings |
| Money and rules are checked in the backend | The screens cannot be relied on |

---

## Paid services for real use

Nothing paid is needed for the prototype. When the app is **actually deployed for staff**, budget for the following. Prices and limits were read from the providers' pages on 28 December 2026; check them again before buying.

### Needed

| Service | Cost | Why |
| --- | --- | --- |
| [Render](https://render.com/pricing) web service, smallest paid size (512 MB) | $7 a month | The free one sleeps after 15 idle minutes, takes about a minute to wake, and Render says [not to use it in production](https://render.com/docs/free) |
| [Render cron job](https://render.com/docs/cronjobs), every 30 minutes | At least $1 a month, billed by running time | Replaces GitHub Actions, which started only one scheduled run in the first 6 hours of testing (it failed), and switches schedules off in a public repository after 60 quiet days |

That is about **$8 a month**.

### Decide then

| Service | Free allowance | When to pay |
| --- | --- | --- |
| [Neon](https://neon.com/pricing) (database) | 100 compute hours and 1 GB per project; history can be restored for only 6 hours | Pay as you go ($0.106 per compute hour, $0.35 per GB a month) if usage nears the limit, or to restore up to 7 days back. **Worth it once real salary records are in it.** An admin screen left open all day keeps the database awake, so watch the usage page |

### Stays free at this size

| Service | Allowance |
| --- | --- |
| Render static site | Free |
| [Cloudinary](https://cloudinary.com/pricing) | 25 credits a month; one covers 1 GB of storage or of image traffic |
| [Google Sheets API](https://developers.google.com/workspace/sheets/api/limits) | No charge; 60 writes a minute per account |

The switching steps (paid plan, the real database, a new Sheet, the cron job) are under **Before staff use it** in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Start on the first day of a month: earlier days otherwise count as absent for anyone with an earlier joining date.
