# Wafflesome attendance system: technical design

Companion to SRS v1.1.

## Scope and key choices

One React app, one FastAPI service and one PostgreSQL database cover the whole of SRS v1.1, which keeps the build small enough for two days.

| Choice | Decision | Reason |
| --- | --- | --- |
| Shape | Single backend, no microservices | About 80 users; one service is faster to build and deploy |
| Live updates | Dashboard polls every 30 seconds, only while its browser tab is visible | WebSockets add work without a visible benefit at this size; a hidden tab should not keep the database awake |
| Background work | One jobs endpoint called by a scheduler every 30 minutes | Lets Neon and idle hosts sleep between runs |
| Monthly totals | Calculated live; stored only when a month is finalized | No stale totals after a correction |
| Outlets | Table starts empty; admin enters every outlet | No seed data or hardcoded coordinates anywhere |
| First admin | Created by a command during setup | No public route can create an admin |

## System architecture

The browser never talks to the database, Cloudinary or Google directly, so every rule and secret stays in the backend.

```text
Employee app (phone browser)      Admin panel (same React app)
              \                        /
               HTTPS, JSON, access token
                          |
                   FastAPI backend
        Routers -> Services | Jobs (every 30 min)
              /           |            \
     PostgreSQL       Cloudinary      Google Sheets
  (source of truth) (private photos) (one-way copy)
```

Employee app (phone browser) · React, TypeScript, Tailwind · Camera, GPS, attendance, leave, requests\
Admin panel (desktop or phone) · Same React app, admin routes · Outlet entry, approvals, dashboard, salary\
HTTPS, JSON, access token\
FastAPI backend\
Routers · Validate input · Check login and role\
Services · Radius, hours, leave, salary · One transaction per action · Write audit log and alerts\
Jobs, every 30 minutes · Mark missed checkouts · Delete media after 45 days · Retry Google Sheets sync\
PostgreSQL · Source of truth · Constraints block bad data\
Cloudinary · Private check-in photos · Opened by short-lived links\
Google Sheets · One-way reporting copy · No photos or coordinates

**Check-in, step by step**

1. The app opens the camera inside the page, takes the photo, and reads GPS. There is no gallery picker.
2. It sends the photo and coordinates to the backend in one request.
3. The backend finds the outlet for that date and measures the distance to it. For staff an admin allows at any outlet, it takes the nearest active outlet whose radius they are inside.
4. If the distance is within the radius, it uploads the photo and saves the session with the server’s time.
5. If saving fails, it deletes the uploaded photo.

**Google Sheets sync.** Each change adds a row to `sheet_sync_jobs` in the same transaction. Once that commits, the backend tries to send the row right away, without making the request wait for Google. The job sends whatever is still pending, retries failures up to 5 times, and shows remaining failures to the admin. A Google outage therefore never blocks attendance.

**Login.** Access tokens last 15 minutes. The refresh token sits in an httpOnly cookie for 7 days. Account status is checked on every request, so a suspension takes effect at once. The frontend host should forward `/api` to the backend, because browsers may block cookies between two different sites.

## Database schema

The database has 16 tables. Outlet, shift and salary are stored with dates, so an old month always uses the values that applied at the time.

Every daily record belongs to one employee and one outlet. See `schema.sql` for all foreign keys.

Arrows point to the table being referenced\
users · Login for employees, admins\
employee\_profiles · One per approved employee: code, joining date, approver\
Dated settings · outlet\_assignments · employee\_shift\_policies · salaries\
Attendance · attendance\_sessions · attendance\_corrections\
Leave and salary · leave\_requests · leave\_days · monthly\_summaries\
shift\_policies · Required hours, red limit\
outlets · Entered by admin: name, address, latitude, longitude, radius\
Support tables · app\_settings, notifications, audit\_logs, sheet\_sync\_jobs

| Table | Key columns | Purpose |
| --- | --- | --- |
| `users` | phone, password\_hash, role, status, token\_version, failed\_login\_count, locked\_until, must\_change\_password | Login for employees and admins |
| `employee_profiles` | user\_id, employee\_code, joining\_date, left\_on | Created when an admin approves an account |
| `outlets` | name, address, latitude, longitude, radius\_m, shift\_policy\_id, is\_active, created\_by | Entered by admin; empty at launch |
| `shift_policies` | name, required\_minutes, red\_below\_pct, is\_default | 8-hour, 10-hour and other shifts |
| `outlet_assignments` | employee\_id, outlet\_id, is\_temporary, start\_date, end\_date | Home outlet history and temporary cover |
| `employee_shift_policies` | employee\_id, shift\_policy\_id, start\_date, end\_date | Shift set for one employee |
| `salaries` | employee\_id, monthly\_amount, effective\_from, reason | Salary history |
| `attendance_sessions` | employee\_id, outlet\_id, attendance\_date, status, check\_in\_at, check\_out\_at, worked\_minutes, required\_minutes | One row per employee per attendance day |
| `attendance_corrections` | type, session\_id, requested\_in\_at, requested\_out\_at, reason, status, decided\_by | Missed check-in and checkout requests |
| `face_photos` | employee\_id, photo\_id, status, consent\_version, consented\_at, decided\_by | The photo check-ins are to be compared with. One waiting or approved per employee |
| `face_tries` | employee\_id, attendance\_date, tries, first\_at | Check-in photos that did not match that day |
| `leave_requests` | start\_date, end\_date, status, override\_reason, decided\_by | What the employee asked for |
| `leave_days` | employee\_id, leave\_date, outlet\_id, is\_paid | One row per approved leave day |
| `monthly_summaries` | month, version, day counts, minutes, deduction, payable, reopen\_reason | Finalized months, with every version kept |
| `notifications` | recipient\_id, type, message, read\_at | In-app alerts |
| `audit_logs` | actor\_id, action, entity, before\_data, after\_data, reason | Append-only history |
| `sheet_sync_jobs` | tab, record\_key, status, attempts, last\_error | Queue for Google Sheets |
| `app_settings` | cutoff, day start, leave limits, divisor, retention | One row of company-wide settings |

The full SQL is in `schema.sql`. It needs the `btree_gist` extension, which blocks overlapping date ranges.

## Business rules

Rules that two people could break at the same moment are enforced by the database or a row lock, not only by code.

| Rule | How it works | Enforced by |
| --- | --- | --- |
| Attendance day is 5 AM to 5 AM | Date of (check-in time in Asia/Kolkata minus 5 hours) | Service |
| One check-in per day | Unique employee and attendance date | Database |
| Location | Reading accurate to 50 m or better, and no farther from the outlet than its radius | Service |
| Missed checkout | An open session older than 14 hours becomes `incomplete`. This runs in the job and again at check-in, so a late job never blocks anyone | Service |
| Outlet for the day | Temporary assignment first, then home outlet | Service |
| Any outlet | With `employee_profiles.any_outlet`, check-in and checkout count at any active outlet. The session keeps both outlets; shift and leave follow the outlet for the day | Service |
| Face check | After the location and before the upload, the photo is compared with the approved face photo. Two more tries, counted on the server, then accepted with an alert. No answer from Amazon, or no approved photo, is "not checked". `outlets.face_check` is `off`, `record` (one comparison, no retry, no alert) or `on`. Nothing is compared until both AWS keys are set. The limit is `app_settings.face_match_pct` | Service |
| Shift for the day | Employee setting, then outlet, then default. Copied onto the session at check-in | Service |
| Daily colour | Red under 75% of required minutes, orange under 100%, green from 100% | Service |
| Absent | A finished day from the joining date onwards with no session and no approved leave | Service |
| Incomplete day | Zero hours and not a full shift, but not absent, so no deduction | Service |
| Two on leave per outlet per day | Lock the outlet row, count `leave_days`, then insert. A third needs `override_reason` | Row lock and service |
| Paid or unpaid leave | The first 4 approved days in a calendar month are paid. Recalculated when leave is approved or cancelled | Service |
| No overlapping leave or assignments | Exclusion constraints on date ranges | Database |
| Salary estimate | Salary earned is each employed day's salary ÷ days in the month. Deduction is each absent or unpaid day's salary ÷ 26, plus each short day's salary ÷ 26 × minutes short ÷ its shift minutes, at most the salary earned. `short_deduction` is the short time part. Payable is the difference | Service; the database keeps the deduction in range and computes payable |
| Finalized month | Leave and missed entry requests for it, and joining or last working dates that reach into it, are refused until an admin reopens it with a reason | Settings row lock and service |
| Photos and GPS | Photo deleted and coordinates cleared after 45 days | Job |
| Audit log | Updates and deletes are refused | Database trigger |

## API endpoints

All paths start with `/api/v1`. Employee routes take the employee from the token, never from the URL, so nobody can request another person’s records.

### Login and account

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/auth/register` | Name, phone, password; creates a pending account |
| POST | `/auth/login` | Returns an access token and sets the refresh cookie |
| POST | `/auth/refresh` | New access token |
| POST | `/auth/logout` | Clears the refresh cookie and ends every session of the account |
| POST | `/auth/change-password` | Needs the current password |
| GET | `/me` | Profile, role and account status |

### Employee

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/me/today` | Outlet, shift, current session, allowed action |
| POST | `/me/attendance/check-in` | Photo, latitude, longitude, accuracy (multipart) |
| PUT | `/me/photo` | Add or replace your own profile photo (multipart) |
| GET, PUT | `/me/face-photo` | Your face photo and its status, or send one with `consent_version` (multipart) |
| GET | `/me/profile` | Your outlet, shift and joining date |
| POST | `/me/attendance/check-out` | Latitude, longitude, accuracy |
| GET | `/me/attendance?month=2026-12` | Daily history with colours |
| GET | `/me/attendance/calendar?month=2026-12` | The month's paid leave, unpaid leave and absent dates, and today's date |
| GET | `/me/summary?month=2026-12` | Hours, leave, absences, estimated deduction and its short time part |
| GET, POST | `/me/corrections` | List or submit missed check-in and checkout requests |
| GET, POST | `/me/leaves` | List or submit leave requests |
| GET | `/me/leaves/preview?start=&end=` | Paid and unpaid split before submitting |
| POST | `/me/leaves/{id}/cancel` | Cancel own leave before it starts |
| GET | `/notifications` | Own unread alerts, for both roles, with the ids and dates each is about |
| POST | `/notifications/{id}/read` | Mark as read, which takes it off the list |

### Admin: outlets and employees

| Method | Path | Purpose |
| --- | --- | --- |
| GET, POST | `/admin/outlets` | List outlets, or add one with address, coordinates and radius |
| GET, PATCH | `/admin/outlets/{id}` | View, edit, activate or deactivate |
| GET, POST | `/admin/shift-policies` | List or add shift policies |
| PATCH | `/admin/shift-policies/{id}` | Edit a policy; past sessions keep their values |
| GET | `/admin/employees?status=pending` | List and filter employees |
| GET, PATCH | `/admin/employees/{id}` | View or edit details |
| POST | `/admin/employees/{id}/approve` | Outlet, joining date, shift and salary together |
| POST | `/admin/employees/{id}/reject` | Reject with a reason |
| POST | `/admin/employees/{id}/status` | Suspend, reactivate or deactivate |
| POST | `/admin/employees/{id}/reset-password` | Set a temporary password |
| POST | `/admin/employees/{id}/transfer` | New home outlet from a date |
| POST | `/admin/employees/{id}/temporary-assignments` | Cover another outlet for given dates |
| DELETE | `/admin/temporary-assignments/{id}` | Remove an assignment that has not started |
| POST | `/admin/employees/{id}/any-outlet` | Allow check-in and checkout at any active outlet, or stop it |
| POST | `/admin/employees/{id}/shift-policy` | Change shift from a date |
| POST | `/admin/employees/{id}/salary` | Change salary from a date, with a reason |
| GET, POST | `/admin/admins` | List or add admins |

### Admin: approvals, reports and salary

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/admin/attendance?from=&to=` | Filter by outlet, employee, date, status and face result (`face=to_review`, `matched`, `not_matched`, `not_checked`). Today unless dates are given, up to 31 days, 100 rows a `page`. Never returns coordinates |
| GET | `/admin/attendance/calendar?employee_id=&month=2026-12` | The same for one employee |
| GET | `/admin/attendance/{id}/photo` | Links to the check-in photo and the face photo it was compared with. They expire after 5 minutes |
| POST | `/admin/attendance/{id}/face-review` | `same_person` true or false. Changes nothing else |
| GET | `/admin/face-photos?show=pending` | Face photos `pending` or `approved`, or the active employees with none (`missing`) |
| GET | `/admin/face-photos/results` | Counts per outlet for as long as photos are kept, and whether Amazon is connected |
| POST | `/admin/face-photos/{id}/approve` | Use this photo for face checks |
| POST | `/admin/face-photos/{id}/reject` | Delete it and ask for a new one, with a reason. Works on an approved one too |
| GET | `/admin/corrections?status=pending` | Requests with reasons. With `employee_id`, that person's requests whatever their status |
| POST | `/admin/corrections/{id}/approve` | Approve with an optional note |
| POST | `/admin/corrections/{id}/reject` | Reject with an optional note |
| GET | `/admin/leaves?status=pending` | Requests with the outlet’s leave count per day |
| POST | `/admin/leaves/{id}/approve` | Optional `override_reason` |
| POST | `/admin/leaves/{id}/reject` | Reject with an optional note |
| GET | `/admin/dashboard?month=2026-12` | Company and outlet totals, pending items, best performer |
| GET | `/admin/performance?month=&outlet_id=&sort=overtime` | Employee table and overtime leaderboard |
| GET | `/admin/payroll?month=2026-12` | Salary estimates |
| POST | `/admin/payroll/finalize` | Lock a finished month |
| POST | `/admin/payroll/reopen` | Reopen with a reason |
| GET | `/admin/reports/monthly.csv?month=2026-12` | Download the monthly summary |
| GET | `/admin/audit-logs` | Filter by actor, action and date |
| GET | `/admin/sync-jobs` | Google Sheets sync status |
| POST | `/admin/sync-jobs/{id}/retry` | Retry a failed sync |
| GET, PATCH | `/admin/settings` | Cutoff, leave limits, divisor, retention |

### System

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/internal/jobs/run` | Called by the scheduler with a secret header |
| GET | `/health` | Uptime check |

### Error codes the app must handle

Every error returns `{"code": "...", "message": "..."}`, with extra fields where useful.

| Code | Status | When |
| --- | --- | --- |
| `ACCOUNT_NOT_ACTIVE` | 403 | Pending, rejected, suspended or deactivated |
| `OUTSIDE_RADIUS` | 422 | Also returns distance and allowed radius. Admins are told at the third in an attendance day |
| `FAKE_LOCATION` | 422 | The Android app says a fake GPS app supplied the location. Admins are told once an attendance day |
| `ALREADY_CHECKED_IN` | 409 | Second check-in on the same attendance day, or a missed check-in for a day that has one or while another day is open |
| `NO_OPEN_SESSION` | 409 | Checkout without a check-in, or after the cutoff; a missed checkout for a day with no check-in or already checked out |
| `NO_ACTIVE_OUTLET` | 409 | Approval attempted before any outlet exists |
| `OUTLET_LEAVE_LIMIT` | 409 | Returns the full dates; admin can resend with a reason |
| `LEAVE_OVERLAP` | 409 | Dates overlap another pending or approved request |
| `REQUEST_ALREADY_PENDING` | 409 | A missed check-in or checkout request for that day is already waiting |
| `REQUEST_NOT_PENDING` | 409 | The request has already been decided or cancelled |
| `MONTH_FINALIZED` | 409 | Change affects a locked month, or the month is already finalized |
| `MONTH_NOT_FINALIZED` | 409 | Reopening a month that is not finalized |
| `PENDING_REQUESTS` | 409 | Finalizing while requests for the month are waiting. Returns `requests` |
| `STILL_CHECKED_IN` | 409 | Finalizing while a session from the month is still open |
| `NOT_AUTHENTICATED` | 401 | No token, or it is expired or no longer valid |
| `INVALID_CREDENTIALS` | 401, 422 | Wrong phone or password at login; wrong or reused password at change |
| `ACCOUNT_LOCKED` | 429 | Five wrong passwords. Returns `retry_after_seconds` |
| `PASSWORD_CHANGE_REQUIRED` | 403 | A temporary password has not been replaced yet |
| `FORBIDDEN` | 403 | The route belongs to the other role |
| `PHONE_IN_USE` | 409 | A pending, active or suspended account has the number |
| `OUTLET_NAME_IN_USE` | 409 | Another outlet has the name, ignoring case |
| `SHIFT_NAME_IN_USE` | 409 | Another shift policy has the name |
| `NO_SHIFT_POLICY` | 409 | Approval with no shift chosen, none on the outlet and no default |
| `INVALID_STATUS_CHANGE` | 409 | The action does not fit the account's status or current assignment |
| `INVALID_DATE` | 422 | A change that would reach into the past, cover that already started, a leave or missed entry date or time that is not allowed, a last working day out of range, a later month, or finalizing a month that has not ended or had no employees |
| `ASSIGNMENT_OVERLAP` | 409 | Temporary cover already exists on some of those dates |
| `GPS_TOO_INACCURATE` | 422 | Reading rougher than 50 m. Returns `accuracy_m` and `max_accuracy_m` |
| `NO_OUTLET_TODAY` | 409 | Before the joining date, no outlet for the day, or the outlet is not active |
| `CONSENT_REQUIRED` | 422 | A face photo sent with an older notice than the current one |
| `FACE_NOT_MATCHED` | 422 | The check-in photo does not match, or has no face or several. Has `tries_left` |
| `FACE_PHOTO_APPROVED` | 409 | An employee sending a face photo when theirs is already approved |
| `INVALID_PHOTO` | 422 | A check-in, profile or face photo is not a JPEG, or is over 5 MB |
| `BODY_TOO_LARGE` | 413 | Any request over 6 MB, refused before sign-in is checked |
| `TOO_MANY_REGISTRATIONS` | 429 | 40 people have registered within the hour |
| `PHOTO_UPLOAD_FAILED` | 503 | Photo storage is not set up or did not answer |
| `SYNC_NOT_FAILED` | 409 | Retrying a Sheet row that has not failed |
| `JOB_FAILED` | 500 | Part of the scheduled job did not finish. Returns the counts and the failed steps |

Invalid input returns `VALIDATION_ERROR` (422) with a `fields` list.

## Project structure

Routers stay thin; every rule lives in `services`, where it can be tested without the web layer.

```text
wafflesome/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/        config, database, security, errors
│   │   ├── models/      SQLAlchemy models
│   │   ├── schemas/     Pydantic request and response types
│   │   ├── routers/     auth, me, admin_*, internal
│   │   ├── services/    attendance, leave, payroll, outlets, audit, sync
│   │   └── cli.py       create-admin command
│   ├── alembic/
│   └── tests/
└── frontend/
    └── src/
        ├── api/         typed client and token refresh
        ├── components/
        ├── employee/    today, history, leave, requests
        └── admin/       dashboard, outlets, employees, approvals, salary
```

| Backend variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Neon pooled connection, used by the app |
| `DATABASE_URL_UNPOOLED` | Neon direct connection, used by Alembic |
| `TEST_DATABASE_URL` | Separate Neon branch, used only by tests |
| `JWT_SECRET` | Signs tokens |
| `CLOUDINARY_URL` | Photo storage |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Sheets access |
| `GOOGLE_SHEET_ID` | Target spreadsheet |
| `JOBS_SECRET` | Protects the jobs endpoint |
| `APP_ENV` | `production` on the server, which turns the API documentation pages off |

## Two-day build plan

Attendance works end to end by the evening of day 1, and Google Sheets comes last because nothing else depends on it.

**Day 1: core attendance**

- [ ] Set up the repo, database, Cloudinary, spreadsheet and hosting accounts
- [ ] Create models and the first migration from `schema.sql`
- [ ] Build login, registration, roles and the create-admin command
- [ ] Build outlet entry and shift policies
- [ ] Build employee approval, transfer and salary
- [ ] Build check-in, checkout, attendance day and missed-checkout logic, with tests
- [ ] Build the employee screens: login, today, camera check-in, history
- [ ] Deploy, then check in from a real phone at a real location

**Day 2: approvals, reports and release**

- [ ] Build correction requests and approvals
- [ ] Build leave requests, paid and unpaid split, and the outlet limit, with tests
- [ ] Build salary estimates, finalize and reopen, with tests
- [ ] Build the dashboard, performance table and leaderboard
- [ ] Build alerts and the audit log view
- [ ] Build the jobs endpoint, Google Sheets sync and 45-day deletion
- [ ] Run every acceptance test in SRS section 9 and fix failures
- [ ] Final deployment and README

**If time runs short,** postpone in this order: audit log screen (still recorded), settings screen (defaults apply), map preview on outlet entry, then temporary assignments. Do not cut tests for hours, leave or salary.

**Biggest risk:** camera and GPS need HTTPS and behave differently on real phones. Deploying on day 1 finds those problems while there is time to fix them.
