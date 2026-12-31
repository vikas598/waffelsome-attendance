# Decisions

Business decisions are in SRS section 10. This file records technical choices. Add new rows at the bottom.

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-12-26 | One FastAPI service, one React app | About 80 users and a two-day build |
| 2026-12-26 | Dashboard polls every 30 seconds, only while its tab is visible; no WebSockets | Enough at this size; a hidden tab should not keep the database awake |
| 2026-12-26 | Background work runs through `/internal/jobs/run`, called every 30 minutes | Lets Neon and idle hosts sleep; check-in applies the cutoff itself, so a late job blocks no one |
| 2026-12-26 | Open months are calculated live; only finalized months are stored | Avoids stale totals |
| 2026-12-26 | Google Sheets sync uses a queue table, tried right after each change and retried by the job | An outage never blocks attendance |
| 2026-12-26 | First admin is created by a command | No public route can create an admin |
| 2026-12-26 | PostgreSQL 18 on Neon instead of Docker, with a separate branch for tests | No local database to run; tests stay away from real data. The Neon project was created on 18 (first planned: 16) and `schema.sql` matches on it |
| 2026-12-26 | `uv` project in `backend/` on Python 3.12; one `.env` at the repository root | Matches the structure in `DESIGN.md` |
| 2026-12-26 | psycopg 3 with prepared statements off; pool of 3 plus 2 overflow | No session state behind Neon's pooler; Neon sleeps when idle |
| 2026-12-26 | The first migration runs a frozen copy of `schema.sql` and cannot be downgraded | The database matches the tested SQL exactly; a downgrade would drop every table |
| 2026-12-26 | Models mirror columns, keys and indexes; CHECK and exclusion constraints live only in SQL | One definition of each constraint |
| 2026-12-26 | Errors without a specific code use `VALIDATION_ERROR`, `INTERNAL_SERVER_ERROR` or the HTTP status name | Every error has the same shape; submitted values are never echoed |
| 2026-12-26 | 5 wrong passwords lock that account for 15 minutes, tracked in new columns on `users` through a new migration | SRS section 7 requires login attempt limits; this survives restarts. Accepted: it does not limit unregistered numbers |
| 2026-12-26 | Shift is optional at approval. Blank uses the outlet's shift, else the default shift policy, which the admin creates first. No default is seeded | An employee-level shift on everyone would stop outlet shifts from ever applying |
| 2026-12-26 | Indian phone numbers only: 10 digits, or `+91` and 10 digits, stored as `+91` form. Other countries are refused | Staff type their number as they normally would |
| 2026-12-26 | Passwords need at least 8 characters, including one letter and one number | The SRS sets no rule; chosen by the project owner |
| 2026-12-26 | Employee codes are numbered automatically at approval: `WF001`, `WF002`, and so on. Never edited or reused | Nothing extra on the approval form and no duplicates |
| 2026-12-26 | A password reset by an admin must be changed at next login | The admin knows the temporary password, so it should not stay usable |
| 2026-12-26 | Any account can log in to see its status; only active employees use employee routes. A wrong phone and a wrong password give the same error | People need to know why they are waiting; errors should not reveal who is registered |
| 2026-12-26 | The admin types the temporary password. An admin added by an admin must change theirs; the first admin need not | The first admin chose their own password at the setup command |
| 2026-12-26 | "Edit employee" changes name and phone only | Outlet, shift and salary have their own dated actions |
| 2026-12-26 | Deactivating records today as the leaving date. Reactivating clears it and is refused if the number is now used elsewhere. A rejected account stays rejected | Keeps one live account per number and an honest history |
| 2026-12-26 | Transfers, shift changes, salary changes and temporary cover start today or later; only the joining date may be in the past. "Today" is the 5 AM attendance day | Past days must not change silently |
| 2026-12-26 | A new transfer, shift or salary change replaces anything scheduled from that date on. Temporary cover never replaces: overlapping cover is refused | A later, separate cover should not disappear because an earlier one was added |
| 2026-12-26 | The first salary takes effect from the joining date, with the reason "Initial salary" | Every payable day has a salary |
| 2026-12-26 | An outlet with employees can be deactivated; the form shows how many are assigned | Closing an outlet must not be blocked by history |
| 2026-12-26 | The first shift policy becomes the default. The default can be moved, not removed | A blank shift always has a fallback |
| 2026-12-26 | Access token held in memory; refresh cookie limited to `/api/v1/auth`. Changing or resetting a password ends other sessions through `token_version` | Scripts cannot read the refresh token, and a reset takes effect at once |
| 2026-12-27 | Move the Neon database from US East (Ohio) to Singapore (`ap-southeast-1`), still on PostgreSQL 18, with a new test branch | Every query from India crossed the world. The tables are empty, so nothing has to be copied |
| 2026-12-27 | Check-in and checkout are refused when the GPS accuracy is worse than 50 m, and the person is asked to retry. The distance to the outlet is measured from the reported point | Chosen by the project owner: a rough reading proves little. No schema change, since accuracy is not stored |
| 2026-12-27 | Check-in is allowed on an approved leave day, and that day's leave is removed in the same transaction, so it is not used up | Someone who came to work should not lose paid leave or pay, or wait for an admin |
| 2026-12-27 | An incomplete day adds no short time or overtime until a correction is approved | The person did come in and the day is already flagged; a full shift short would overstate it |
| 2026-12-27 | The radius includes its edge, and checkout is measured against the outlet where the session started | One clear limit; a cover day is checked out at the cover outlet |
| 2026-12-27 | An unfinished session younger than 14 hours blocks a new check-in, even on a new attendance day | SRS section 4.4 prevents a second open session |
| 2026-12-27 | A session turns incomplete at the next check-in or checkout attempt (and by the job in Phase 7), with one admin alert. Reads show it as incomplete before that | One status change, so no duplicate alerts; viewing changes nothing |
| 2026-12-27 | No check-in before the joining date or at an inactive outlet; temporary cover never falls back to the home outlet | The admin should fix the assignment |
| 2026-12-27 | A returned leave day is written to the audit log and alerts the admins | Approved leave should not change silently |
| 2026-12-27 | Photos are uploaded to Cloudinary as `authenticated` files, after the database connection is released, and deleted if the save fails. JPEG up to 5 MB | Private; the small pool is not held during a slow upload |
| 2026-12-27 | The app starts without `CLOUDINARY_URL`; only check-in fails | Admin work does not depend on photo storage |
| 2026-12-27 | History lists only days with a session. Absent and leave days come with the Phase 6 summaries | Which days count as absent is still open for Phase 6 |
| 2026-12-27 | Host on Render: the backend as a web service in Singapore, the frontend as a static site that forwards `/api`. Free plan while testing; move to the $7 plan before staff use it | Free to try and near the database. Vercel's free plan does not allow business use |
| 2026-12-27 | The first deployment uses a Neon branch named `trial`; the main database is connected only before staff use | Outlets cannot be deleted, so test data must not reach the real records |
| 2026-12-27 | Code changes do not deploy on a push; a person presses Deploy. Changes to `render.yaml` are applied by Render's Blueprint Auto Sync, which is on | A push must not change what staff are using. Turn Auto Sync off if settings should wait for a person too |
| 2026-12-27 | The API documentation pages are off when `APP_ENV` is `production` | They list every route |
| 2026-12-27 | `FRONTEND_ORIGIN` is dropped | The site and `/api` share one address, so nothing reads it |
| 2026-12-27 | Migrations on the deployed database are run from a developer's computer | Render's free plan has no step for them |
| 2026-12-27 | The GitHub repository stays public | The owner's choice. No secrets are committed |
| 2026-12-27 | Leave may be requested for dates up to 7 days before today's attendance day. A fixed value in code | Covers sudden sickness, without letting old absences be turned into leave at month end. No schema change |
| 2026-12-27 | The paid leave days are the earliest approved leave dates in the calendar month, recalculated whenever leave is approved, cancelled or returned. So a freed paid day makes a later unpaid day paid | Nobody loses pay while holding fewer paid days than the monthly allowance |
| 2026-12-27 | Approved leave counts at the outlet the employee is assigned to on each date. A later transfer or cover moves it, and the admin is warned if the new outlet goes over the limit; the move is not blocked | The limit is about who is missing from an outlet on that day |
| 2026-12-27 | A missed check-in or checkout request may be for an attendance day up to 7 days before today's. A fixed value in code | The same window as leave; times are still remembered and can be checked |
| 2026-12-27 | A leave request covers at most 31 days, none before the joining date or on a day already worked. A day worked while the request waits is left out at approval | Leave is for days not worked |
| 2026-12-27 | The preview's unpaid count is the extra unpaid days the request would add. The unpaid label goes on the latest dates of the month | It shows what asking costs, even when the label lands on days approved earlier |
| 2026-12-27 | A pending leave request can be cancelled even after its dates have passed | Nothing has been approved yet |
| 2026-12-27 | Suspended and deactivated staff do not take one of an outlet's two leave places | They are not expected at work |
| 2026-12-27 | A missed check-in for a past day needs both times; for today the arrival time is enough. A checkout must be after the check-in, not in the future and within 24 hours. No 14-hour wait | A past day must end up complete |
| 2026-12-27 | Times in missed entry requests are clock times in the company's time zone, placed within the attendance day by the server | A phone set to another zone cannot shift them |
| 2026-12-27 | The admin approves or rejects a missed entry with an optional note and cannot edit its times | A wrong time is rejected and sent again, so the record matches what the employee asked for |
| 2026-12-27 | Admins are also told when an employee cancels approved leave | It changes who is expected at the outlet |
| 2026-12-27 | The admin attendance screen is built before Phase 6, although no build phase names it. It is read only | The SRS asks for daily attendance and correction history, and the dashboard will need somewhere to lead |
| 2026-12-27 | It lists days with a check-in only. Absent and on-leave totals come with the Phase 6 dashboard | Absence is worked out from several records, which Phase 6 builds |
| 2026-12-27 | It shows the distance from the outlet, with no map and no coordinates | A check-in is only accepted inside the radius, and coordinates are not needed to review it |
| 2026-12-27 | A check-in photo opens through Cloudinary's expiring download link, good for 5 minutes. Viewing is not written to the audit log | Restricts access to photos as the SRS asks; it does not list viewing as an audited action |
| 2026-12-27 | Someone who joins mid-month is paid salary × days from the joining date to month end ÷ days in the month. Absent and unpaid leave days are still deducted at salary ÷ 26, and payable is never below zero. A new migration adds what the monthly summary needs for this | A late joiner should not get the full month. Project owner approved the schema change |
| 2026-12-27 | A salary change mid-month splits that month by days: each salary covers its own days, and an absent or unpaid leave day is deducted at the salary in force on that day ÷ 26 | Matches how joiners are paid, and the date the admin enters means what it says |
| 2026-12-27 | When deactivating, the admin enters the last working day. It defaults to today and may be in the past, an exception to the 'today or later' rule for dated changes. Salary is pro-rated by days up to it, and later days are not absent | Someone deactivated late is still paid only for the time they were there. Stored in the existing `left_on` column |
| 2026-12-27 | Suspended days count as absent and are deducted. No suspension history is stored | A suspended employee does no work, and it needs no schema change |
| 2026-12-27 | Staff who leave and come back register again as a new employee. Reactivate is only for undoing a mistaken deactivation, and the screen should say so | Each period is pro-rated correctly with no new table; a deactivated account's phone number can already be used again |
| 2026-12-27 | A month cannot be finalized while a leave or missed entry request for it is still waiting; the app lists them | Nobody is underpaid because a request was overlooked, and a finalized month refuses approvals anyway |
| 2026-12-27 | Outlet totals count each day at the outlet where the employee checked in, so a transfer or cover splits a month between outlets. Salary is per employee and unaffected | Each outlet's figures show what happened there; every attendance session already records its outlet |
| 2026-12-27 | The monthly summary also stores required time: the total shift time of completed days, so worked + short − overtime = required. Added in the Phase 6 migration | The SRS lists it for each month and for the Google Sheet. Project owner approved the column |
| 2026-12-27 | The dashboard, performance table and leaderboard work a whole month at a time. Other date ranges are looked at on the Attendance screen | Matches how salary works and the endpoints in DESIGN.md |
| 2026-12-27 | Employees who tie for best performer are all shown | The SRS measures completing shifts; overtime has its own leaderboard |
| 2026-12-27 | In a month that has not ended, figures are shown "so far": absence counts only for days that have ended, and approved unpaid leave later in the month counts already | A day is not absent until it is over |
| 2026-12-27 | Money is rounded to paise once, after the month's days are added up | Avoids a paisa of drift from rounding each day |
| 2026-12-27 | Best performer is full-shift days ÷ expected days, over ended days. Only those expected on at least half of them take part, and nobody is named if nobody completed a full shift | A new joiner with 2 days out of 2 should not win |
| 2026-12-27 | Finalize and reopen act on the whole month for everyone. It must have ended, have no waiting requests and nobody still checked in for it | One state per month is easy to explain |
| 2026-12-27 | Reactivating is refused if a month after the leaving date is finalized | That month was worked out without the employee |
| 2026-12-27 | No alerts are sent when a month is finalized or reopened. Both are audited and queued for the Google Sheet | The SRS does not ask for alerts |
| 2026-12-27 | The dashboard says "Not in yet" rather than "absent" for today | The day has not ended |
| 2026-12-28 | The Google Sheet has five tabs: Employees, Outlets, Daily Attendance, Leave Requests and Monthly Summary, which is written when a month is finalized or reopened. There is no Payroll Estimate or Audit tab | The SRS only suggests tabs; the app's Payroll and audit screens cover the other two, with less to sync and fewer copies of salary details |
| 2026-12-28 | While testing, a scheduled GitHub Actions workflow calls the jobs endpoint every 30 minutes. When the app is deployed for staff use, switch to a paid Render cron job | Free for testing. GitHub switches off schedules in a public repository after 60 days without activity, so it is not kept for real use |
| 2026-12-28 | A change to the paid leave limit recalculates paid and unpaid days from the current month onwards. Earlier months keep their split, finalized or not | A new rule should not quietly change past pay |
| 2026-12-28 | The Sheet holds no salary outside Monthly Summary, and no coordinates, photos or leave reasons. Each database has its own Sheet | Fewer places hold private details; record numbers in two databases would collide |
| 2026-12-28 | A month's paid leave limit is worked out from the audit log of limit changes | Keeps "from this month onwards" true when an earlier month is split again, without a new table |
| 2026-12-28 | The app takes its look from www.wafflesome.com: its red, cream and tan colours, Amatic SC page titles, Playfair Display card titles, Poppins text, and its wordmark and waffle mark, downloaded into `frontend/public/` | The project owner asked for a full restyle. Looks only: no behaviour or wording changed |
| 2026-12-28 | Fonts load from Google Fonts, as on the website, with system fonts as the fallback | No new package. Phones fetch the fonts from Google |
| 2026-12-28 | Good, warning and bad keep their own green, orange and dark red, always with words, as badges or tinted boxes. Field labels are 12px and field borders darker than the website's | The brand red is close to an error red, and the website's small labels and faint borders are hard to read on a phone |
| 2026-12-28 | Attendance is a month calendar, for staff on History and for admins once one employee is chosen. It replaces "days with a check-in only" there. With Everyone chosen the admin list by date range stays | The project owner asked for a calendar. One calendar cannot hold all staff |
| 2026-12-28 | Green is a full shift or more, orange short, red below the shift's percentage (75 by default), grey paid leave, purple unpaid leave, near-black absent. A checked-in day and a missed checkout are white with an outline. Every box also has a word | The project owner chose the colours, and near-black for absent. The words keep it readable without colour |
| 2026-12-28 | Leave and absent dates use the same rule as the salary figures, so dates before the app was used show as absent if the joining date covers them | Calendar and pay must not disagree |
| 2026-12-28 | New template: a slim top bar, a side menu on screens 1024px and wider, a bottom tab bar below that (admins get a More sheet), two columns on wide screens, and divided rows in place of separate cards. Fonts and colours unchanged | The project owner asked for a new template and chose this one from three |
| 2026-12-28 | Menu and tile icons are a few SVG paths in `components/icons.tsx`, always beside a word | No new package |
| 2026-12-28 | Employees choose leave days on a month calendar (tap the first day, then the last), in place of two date boxes. The reason box holds several lines and stays optional | The project owner asked for it; the SRS makes the reason optional |
| 2026-12-28 | Attendance calendar colours are see-through tints with dark text. Absent is a mid grey and paid leave a light grey | The project owner found the solid colours too heavy. The word in each box still names the day |
| 2026-12-28 | While something loads, the round waffle mark turns unevenly in place of the word "Loading". Buttons that wait keep their words, with a small waffle. For reduced motion it fades and does not spin | The project owner asked for a waffle that does not turn like a machine |
| 2026-12-28 | One loading waffle only, in the middle of the screen on a white plate, however many parts are loading. `Loader` marks a part as waiting and `PageWaffle` draws it | The project owner did not want two turning at once |
| 2026-12-28 | The Dashboard shows the month as charts drawn by hand: a 100-square waffle of staff days, a ring, and bars. Details open on hover, and stay on click or tap. No chart package | The project owner asked for the dashboard to be attractive and interactive. Figures are written beside every colour |
| 2026-12-28 | Charts and This month cards on the other pages use figures the server already sends. Requests, Alerts, Fix, Admins and Settings get motion only. All movement stops for people who ask for less | The project owner asked for every page to be livelier; a chart on those five would show nothing |
| 2026-12-31 | An Android app wraps the website with Capacitor 9; iPhone comes later. The built site is copied into the app, not opened from the live address | The project owner chose Android first. Capacitor advises against loading a live address in production, and the app can open without internet |
| 2026-12-31 | The app sends its requests through Android itself (`CapacitorHttp`), with Capacitor's logging off. To be proved on a phone | Meant to keep the same-site sign-in cookie working with no backend change; logs could hold passwords and coordinates |
| 2026-12-31 | The app's id is `com.wafflesome.attendance` | It cannot change once staff have installed the app |
| 2026-12-31 | The Android app is not included in phone backups | A backup could copy the sign-in cookie or a shared payroll file |
| 2026-12-31 | The phone stops at a reading accurate to 10 m, or takes the best one 10 seconds after the first acceptable one, or gives up after 25 seconds. The 50 m limit and the distance check on the server are unchanged | It used to send the first reading within 50 m, which could be 45 m off while a better one was seconds away |
| 2026-12-31 | A check-in sent more than 2 minutes after its location was read takes a new reading first | Someone could leave the photo screen open, go home and check in from there |
| 2026-12-31 | The outlet form warns, but does not refuse, when the radius is under 50 m | An accepted reading can be up to 50 m off, so people at the outlet may be refused |
| 2027-01-01 | The Android app reads location through a small plugin of its own, not the web view, and tells the server when a reading is fake. The server refuses it and alerts the admins | The web view hides fake GPS apps. The project owner asked for this; no package needed. A website cannot tell, so it is a deterrent and not proof |
| 2027-01-01 | Admins are alerted at the first fake location and at the third refusal outside the radius, once per employee and attendance day. Each day keeps at most three of each in the audit log | One or two refusals are normal with weak GPS. The audit log cannot be trimmed, so tapping again and again must not fill it |
| 2027-01-01 | Signing out ends every session of that account, on all devices | A copied token used to work for up to 7 days. No schema change |
| 2027-01-01 | Requests over 6 MB are refused, and at most 40 people can register in an hour, counted together. Fixed values in code | Stops floods without storing addresses. A flood can block registration for an hour, but not sign-in or attendance |
