# Progress

**Current phase:** 8 (checked; one acceptance item fails). Everything on `main` is deployed (commit `7efcb95`, 2027-01-02). Deployed before that: the restyle, attendance calendar, new template and dashboard charts (commit `ec14f8a`, 2026-12-28).

| Phase | Status | Notes |
| --- | --- | --- |
| 1. Foundation | Done | PostgreSQL 18, both apps start, migration `0001` applied to the main Neon database |
| 2. Login, outlets, employees | Done | 92 backend tests pass, frontend builds, main screens walked through in a browser, migration `0002` applied to the main Neon database |
| 3. Attendance | Done | 153 backend tests pass, frontend builds, check-in, checkout and history walked through in a browser with a simulated camera and GPS, private upload checked on Cloudinary |
| 4. First deployment | Done | On Render, using the `trial` database. The project owner confirmed check-in and checkout on a real phone over HTTPS |
| 5. Requests and leave | Done | 196 backend tests: 195 passed in one full run, and one added with a later fix passed on its own. Frontend builds, leave, missed entries and alerts walked through in a browser. No migration. Deployed to Render on 2026-12-27 |
| 6. Salary and dashboard | Done | 243 backend tests pass in one run, frontend builds, main screens walked through in a browser, migration `0003` applied to the main Neon database. Deployed to Render on 2026-12-28 |
| 7. Jobs and Google Sheets | Done, except the schedule | Deployed on 2026-12-28. The job succeeded when run by hand from GitHub and the project owner saw the tabs in the `trial` Sheet. The one scheduled run failed (see below) |
| 8. Final check | One item fails | README and `docs/ACCEPTANCE.md` written: 16 of 17 items pass, item 15 fails because of the scheduler |

## Android app: started (2026-12-31)
Merged into `main` on 2027-01-01. Capacitor 9 wraps the built site; the same React code serves both. The owner chose Android first, iPhone later.
- Done: packages, `frontend/capacitor.config.json`, a separate app build (`npm run build:app`, into `dist-app`) that calls the live site's address from `.env.app`, the Back button and sharing the payroll CSV (`src/native.ts`), and location messages without the words "site" and "browser". Both builds pass, and the website's bundle holds none of the app code. No backend file changed, so backend tests were not run.
- Done: `frontend/android`, with camera and location permissions and with backups off. The debug app builds with Node 24 and Android Studio's own Java 25; `android/build.gradle` makes the filesystem plugin use that Java instead of asking for Java 21.
- Checked on an Android 17 emulator without signing in: the sign-in screen shows, so the live server was reached; Back goes back a screen, then leaves the app; the app opens without internet. Nothing has run on a real phone, and no signed-in screen has been tried in the app.
- Next: the owner installs `frontend/android/app/build/outputs/apk/debug/app-debug.apk` on a phone.
- Prove first on a phone: still signed in after closing the app fully (the refresh cookie is `SameSite=Strict`, sent through `CapacitorHttp`), and a check-in photo upload. If either fails, stop and agree a backend change with the owner.
- Done: the top bar clears the phone's status bar with 0.5rem to spare (`--top-space` in `index.css`), and the status bar icons are always dark, because the app is light even when the phone is in dark mode. Checked on the owner's phone. The website's spacing is unchanged where there is no such inset.
- Seen on the owner's phone: a photo check-in went through, and the sign-in survived closing and reopening the app.
- Done: the Wafflesome icon (the name with its heart, without the tagline, on white, with a one-colour version for tinted icons) and splash screen (the round waffle mark on cream), and no dark flash on phones in dark mode. The splash was checked on the emulator in dark mode. Both are installed on the owner's phone, and the owner chose this icon after trying it there.
- Done: "What was missed?" on the Fix page opens as a list under its box (`components/Dropdown.tsx`), because Android shows a plain select as a pop-up. The Back button closes it. Checked in a browser at phone size. Admin pages still use plain selects.
- Then: the outlet map in the app, signing and release notes.
- Ask the owner: SRS section 8.2 lists a native app as out of scope. It has not been edited.

## "Face matched" after check-in (2027-01-02)
Not pushed or deployed. Needs the backend, then the website. No database update.
- The check-in answer has `face_matched` only for a match at an outlet whose face check is On. Today then shows "Face matched. You are checked in." until the app is reopened. Record only stays unseen by staff.
- The owner tried a real check-in on the live site and Attendance showed "Face matched", so the Amazon keys on Render work.
- Backend tests: the full run passed 430 of 431. The one failure (Record only must say nothing about faces) was fixed, then the 14 files that check in were rerun. Neon closed the test connections once during that, which stopped six tests; they passed when run again.
- Checked in a browser with made-up data: a match, reopening, and an answer without the new field.

## The app asks for the face photo (2027-01-02)
Frontend only, not pushed or deployed. Until now it was only behind Profile > Face photo.
- An active employee without a face photo, or whose photo was refused, sees only the Face photo page and their profile until they send one (`employee/useFacePhotoNeeded.ts`, used by `EmployeeShell.tsx`). They do not wait for approval. If the app cannot find out, it opens as usual.
- This also holds back checkout for someone already at work. Only the app and website enforce it: the backend does not, and older app versions do not ask.
- Checked in a browser at phone width with made-up data. Backend tests not run, as no backend code changed.
- This asks every active employee, whatever the outlet's face check is set to. Once deployed, all of them see the notice.

## Paid backend plan (2027-01-02)
`render.yaml` now has `plan: starter` for `wafflesome-api`, as the owner is moving it to the $7 plan. The static site stays free. Once on `main`, Blueprint Auto Sync applies it. Not yet confirmed: the plan shown in Render. The backend still uses the `trial` database; the other steps under "Before staff use it" in docs/DEPLOYMENT.md are still to do.

## Employees list and employee page (2027-01-02)
Frontend only. Deployed on 2027-01-02 (`6b1acdc`): the live website matches the local build.
- The Employees page opens on Active, then Pending, Suspended, Deactivated and Rejected.
- On an employee's page, the underlined links are now buttons with icons (`Actions` in `EmployeeDetailPage.tsx`). Each opens its form below, one at a time per card.
- Checked in a browser at phone and computer width with made-up data. Backend tests not run, as no backend code changed.

## Face check, stage 5: complete except for the Amazon key (2027-01-02)
Merged into `main` and deployed on 2027-01-02, with migrations `0007` to `0009` applied to `trial`.
- Done: migration `0009`, a face check switch on each outlet (off, record only, on), Results on the Face photos page, the match level in Settings, and `app.cli check-face-key`.
- The 170 backend tests that this touches pass, 21 of them new. The owner asked not to run the whole suite; all 403 passed just before this stage. Both builds pass. A made-up picture was stored in, read from and deleted from the real Cloudinary account.
- Checked in a browser on a temporary database with a stand-in for Amazon: the switch, the note while Amazon is not connected, record only, a review, the results, the level, and the retry once on. The employee screens that came from `main` open.
- Not tried: the real Amazon service, real faces, and a real phone.
- Took in the newest `main` (alerts that open their page, full-screen camera). The face photo camera is full screen too, and both face alerts open their page. After that the 143 tests it touches pass, both builds pass, and it was checked in a browser at 360 x 640.
- To go live, in this order: migrations `0007` to `0009` on `trial`, merge and push, deploy the backend, then the website, then the new Android build. Check-in fails if the backend goes first.
- Then the owner: the AWS account, its opt-out, the two keys on Render, a legal read of the notice, and the trial. Steps: docs/DEPLOYMENT.md part 6.

## Face check, stages 3 and 4 (2027-01-02)
Same branch, `face-check`. Not merged, pushed or deployed.
- Done: migration `0008`, comparison at check-in (`services/face_checks.py`, `services/face_match.py`), two more tries, alerts, and the admin's side by side photos with Same person / Different person and a Face check filter in Attendance.
- It is off until `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` are set, and then on for everyone. Stage 5 above replaces this.
- Took in `main` (short time deduction) on 2027-01-02 and renumbered these migrations to follow its `0006`. All 403 backend tests pass together and both builds pass. Screens were not opened again after this. The check-in time now affects pay, so the 10-minute rule for retakes does too.
- Before taking in `main`: all 396 backend tests pass (all 35 files), 25 of them new. Both builds pass.
- Checked in a browser with the real backend on a temporary database and a stand-in for Amazon: two refusals with advice, the third accepted, the alert, both photos, the decision. Phone and computer width.
- Not tried: the real Amazon service, real faces, and reading a face photo back from Cloudinary.
- Migrations `0007` and `0008` must be applied to `trial` before the backend deploy, or check-in itself fails.
- Before real photos go to Amazon: docs/DEPLOYMENT.md part 6, and a legal read of the notice.

## Face check, stages 1 and 2 (2027-01-01)
On branch `face-check`, not merged, pushed or deployed. The owner approved the plan: Amazon Rekognition (`boto3`), two more tries, then accept and alert.
- Done: migration `0007` (`face_photos`), notice, live selfie and waiting state at Profile > Face photo (`employee/FacePhotoPage.tsx`), admin approval at People and places > Face photos (`admin/FacePhotosPage.tsx`), alerts, audit entries, and deletion on refusal, replacement and deactivation. The scheduled job retries a deletion that failed.
- Migration `0007` has been applied only to temporary test databases. Apply it to `trial` before the backend deploy, or employee deactivation, the job and these screens fail. The old backend works with it in place.
- All 369 backend tests pass (all 34 files), 20 of them new. Both builds pass.
- Checked in a browser with the real backend on a temporary database, since dropped, with a stand-in camera and photo store: agree, take, send, approve, ask again, the alert, the old photo gone. Phone width for the employee, computer width for the admin.
- Not tried: a real phone's camera, and a real upload to Cloudinary's `wafflesome/face` folder.

## Alerts that open their page, and a full-screen check-in camera (2027-01-02)
Deployed on 2027-01-02: the live website matches the local build, and the owner reported both services live. No migration. Alerts have not been tried on the live site yet.
- Tapping an alert opens what it is about (`alertPage` in `components/alerts.ts`), marks the request on Requests, Leave or Fix for a moment, and takes the alert off the list. A new kind of alert needs a line in `alertPage`, or tapping it only clears it.
- The backend lists only unread alerts and sends each one's `data`. Missed checkout, location and returned leave day alerts now carry the `date`; older ones open the employee's current month. Deploy the backend first.
- The check-in camera and photo review cover the screen (`components/FullScreen.tsx`), so their buttons need no scrolling. Back closes it, except while sending.
- All 358 backend tests pass. Checked in a browser at 360 x 640 with a simulated camera and made-up alerts.

## Leave page without the month waffle (2027-01-02)
The owner asked to remove the "January 2027 so far" waffle from the Leave page, as History shows the same days. It was the last month waffle, so its chart code is gone from `components/charts.tsx`. Frontend only, deployed on 2027-01-02. Backend tests were not run.

## Short time deduction and Salary page (2027-01-02)
Merged and deployed on 2027-01-02: the live website matches the local build, and the owner reported the `trial` database updated and both services deployed. The owner confirmed the Salary page is correct on their phone. Short days now cost their missed share of a day's pay (`services/payroll.py`), and employees have a Salary page. Admin Payroll and the CSV show the short time deduction apart. The Google Sheet is unchanged: its deduction column is the total.
- Migration `0006` adds `monthly_summaries.short_deduction`. The owner applied it to the `trial` database. The main one still needs it before it is used.
- Past months not finalized follow the new rule. Phones with an older app keep the old wording until updated.
- All 356 backend tests pass. Checked in a browser with made-up figures: the Salary page at phone width, a finalized month, a month not employed, History and admin Payroll. Not tried on a real phone.

## Dashboard without staff days (2027-01-01)
The project owner found the "Staff days" waffle confusing, so it is gone from the admin Dashboard. Live. No backend file changed, so backend tests were not run.

## Any outlet, if an admin allows it (2027-01-01)
Merged into `main` and deployed on 2027-01-01. An admin turns on "Can check in and out at any outlet" on an employee's page; it is off for everyone at first.
- Migration `0005` adds `employee_profiles.any_outlet` and `attendance_sessions.check_out_outlet_id`. Applied to `trial`, not to the main Neon database: apply it there before the app is connected to it. The old backend works with it in place.
- The Google Sheet still shows only the check-in outlet.
- All 349 backend tests pass, 14 of them new.
- Checked in a browser with a stand-in server: the switch on, and staying on after a failed change; the Today screen before, during and after a shift; both outlets in the admin's Attendance list. Both builds pass.
- Seen on the live site: the switch on an approved employee's page, off; employee and attendance pages load without errors.
- Not tried: a real check-in at a second outlet.

## Location refused at the outlet (2026-12-31)
Merged into `main` and deployed on 2027-01-01. The owner reported "outside the radius" in the app while standing at the outlet's coordinates.
- Found by simulation: the first reading within 50 m was sent even when a much better one followed. Fixed in `employee/location.ts`. Both builds pass; no backend file changed, so backend tests were not run.
- Checked: six reading patterns against the real file; the real check-in screen with a stand-in camera, GPS and server (a new reading after 2 minutes); and on the emulator, the app reads a set point exactly.
- Not confirmed: that this was the owner's cause. If a real phone still refuses, compare the distance in the message with the outlet's saved coordinates and radius. A distance in kilometres means wrong or swapped coordinates.

## Location only accurate to 200 m (2027-01-01)
On a real phone at the outlet, the app said the location was only accurate to about 200 m. Committed locally, not pushed or deployed.
- Found in `DeviceLocationPlugin.java`: the "fused" request used Android's balanced setting, and approximate permission was accepted silently. Now every source is asked for high accuracy (Android 12 and newer; GPS already had it), and the app needs precise location and says how to turn it on. The wait went from 25 to 45 seconds.
- Checked on the emulator: Android lists the requests as HIGH_ACCURACY, the "change to precise" question works for both answers, and no coordinates reach the log. Both builds pass. No backend file changed, so backend tests were not run.
- Measured on the owner's phone (Moto G34, Android 15) through the new app: 15 m after 3 seconds and 11 m at best, with some 100 m readings in between that the app ignores. Precise location was already allowed there, so the permission was not the cause. The owner then checked in with a photo through the app and says the location works. Still to do on it: checkout.
- The website also gets the longer wait and new wording at its next deploy.
- The owner wants to install over USB: turn on USB debugging, then `adb install -r` the debug APK.

## Security fixes (2027-01-01)
Merged into `main` and pushed on 2027-01-01 (commit `6af6b8a`). The owner deployed both services the same day. The owner asked for all five. No migration and no new package.
- **Fake GPS:** the Android app reads location through its own `DeviceLocationPlugin.java`, which reports fake readings, and sends `mocked`. The server refuses with `FAKE_LOCATION` and alerts admins.
- **Repeated refusals:** the third refusal outside the radius in an attendance day alerts admins. Up to three a day of each kind go to the audit log, with the distance and never coordinates.
- **Uploads:** `core/body_limit.py` refuses anything over 6 MB before sign-in is checked.
- **Sign-out** ends every session of the account. **Registration** stops at 40 an hour for everyone together.
- **Website:** `render.yaml` sends a Content-Security-Policy and a Permissions-Policy. Render applies this file by itself once it reaches `main`.
- All 295 backend tests pass (all 30 files, in six groups at once: 10 minutes instead of 45). `main` has the same backend apart from these fixes, so this also covers step 0 below. Both frontend builds pass.
- Checked on the emulator, in the app: a normal and a fake location are told apart, permission refused and allowed, location off, GPS released afterwards, and no coordinates in the log. The built site was opened with the new headers: fonts, map and photo preview load, and an injected script is blocked.
- Not checked: a whole check-in in the app, a real phone or a real fake GPS app, the new alerts on screen, and a real Cloudinary photo under the new policy.
- Not preventable without device attestation, which SRS section 8.2 leaves out: a false location sent from the website, a modified phone or a hand-made request.
- Checked on the live site: its script matches the local build, a body over 6 MB gets 413, admin and employee routes ask for a sign-in, and the admin Dashboard loads.
- The two new headers are live since the owner pressed **Manual sync** on the Render Blueprint; the push alone had not applied them. With them on, the live Dashboard loads with its fonts and pictures, and an injected script is blocked. Still to do: open a real check-in photo as admin.

## Profile page and photos (2027-01-01)
Built on 2026-12-28, held back, and brought back at the owner's request. Merged into `main` and deployed on 2027-01-01; the live backend and website both have it.
- A round photo, or the first letter of the name, replaces Password and Sign out in the corner of a phone. It opens `/profile` (`/admin/profile` for admins) with details, photo, password and sign-out. On a computer it is at the foot of the side menu.
- Changed from the first version: no photo at sign-up, only approved accounts can add one, one letter instead of two, a camera button in the Android app, a new link when the hour-long one has run out, and the old photo stays on screen if saving fails.
- All 335 backend tests pass (all 32 files). Both frontend builds pass.
- Tried in a browser against a stand-in server: no photo, adding one, a failed save, an expired link, and the admin's page on a phone and a computer.
- On 2027-01-01 the new backend answered 500 to every signed-in request until the owner had worked through the `trial` update; signing in works again. Apply a migration before deploying the code that needs it.
- Seen on the owner's phone: a real profile photo in the corner. Not known: whether it came from the camera or the gallery button.
- The card with employee code, phone and a profile link was removed from the Today screen at the owner's request; the profile page has all three.
- The main database is already at migration `0004`.

## No connection (2027-01-01)
Pushed (`af54788`). A later fix, so that a server fault is not called a lost connection, is committed locally only. `components/Connection.tsx` shows one centred box with a Try again button when the app cannot start or a screen cannot load, in place of a line of text in the corner. The website gets it too.
- A failed refresh of something already on screen does not open the box. Sign-in, check-in and other actions keep their message beside the button and are not repeated automatically, since that could send them twice.
- Checked against a stand-in server: lost, still down, back, closed with Escape, next screen, and a server fault. On the emulator: opened in aeroplane mode, then Try again once online. Both builds pass. No backend file changed.

## Next step
1. Find why the scheduled run of 2026-12-28 05:35 IST failed: the "Wake the backend" step in GitHub **Actions** got an HTTP error (the code is in that run's log, which needs a sign-in). The backend logged nothing at that time, so the request seems not to have reached the app. Fix the cause, or use the Render cron job, then mark item 15 in `docs/ACCEPTANCE.md` again.
2. Project owner: sign in on the live site and look at the Dashboard.
3. Project owner: delete the five test tabs in the Sheet named in `.env`, if not done.
4. Project owner: try leave, a missed entry and alerts on a real phone, and open a real check-in photo from the Attendance tab.
5. Before staff use: follow "Before staff use it" in `docs/DEPLOYMENT.md`.

## Profile photos, first version (2026-12-28, since changed; see above)
On `profile-photos`. Migration `0004` adds `users.photo_id`; applied to the main Neon database, not to `trial`. Sign-up is now a form with a photo; `PUT /me/photo`, `GET /me/profile`; a profile page for staff and admins, a photo block at the foot of the side menu, a photo circle on phones, and photos on the admin's Employees, employee and Admins screens. `tests/test_imports.py` was added after a circle of imports stopped `app.cli` from starting while the other tests passed. In a browser against a temporary database with a stand-in photo store, since dropped: sign up with a photo, approve, change the photo as staff and admin, at phone and computer width. One made-up picture was uploaded to the real Cloudinary, opened by its link, refused after expiry and deleted. Not tried: a real phone's camera or gallery.

## Deployed: new look, calendar and charts (2026-12-28)
`interactive-charts` was fast-forwarded into `main`, pushed, and both services were deployed by hand, backend first. No migration. On the live site without signing in: the pages and logos load, the health check answers, the calendar and performance routes ask for a sign-in, and the served script and styles match the local build. The Dashboard showed in a signed-in browser; no other signed-in screen was checked. The full backend suite was skipped at the project owner's request; the calendar, payroll, history and permission tests had passed earlier. The notes below that name other branches as not deployed are history.

## Dashboard charts (2026-12-28)
On `interactive-charts`, frontend only, in two stages. The admin Dashboard has a waffle chart of the month's staff days, a ring for the best performer, ranked overtime bars and short/overtime bars per outlet, with details on hover or tap (`components/Peek.tsx`, `components/charts.tsx`, `admin/MonthCharts.tsx`, `admin/details.tsx`). `npm run build` passes. In a browser at 1440px and 375px against a temporary database, since dropped: figures matched the server's, plus hover, tap, keyboard and an empty month. Not tried: a real phone, the reduced-motion setting. Backend tests were not run, as no backend file changed.

Stage 2, same branch, frontend only: every page eases in, list rows arrive one after another, and cards, rows, buttons and menus answer to hover and press (end of `index.css`). Added a comparison chart on Performance, pay and deduction bars on Payroll, a This month card on Employees and Outlets, an hours bar on Shifts, an hours ring on Today, a month waffle on History and Leave, and paid days as squares on Leave. Also gave the message boxes a full border. `npm run build` passes, with the earlier warning that the script file is just over 500 kB. In a browser at 1440px and 375px against a temporary database, since dropped: the admin and staff pages loaded without errors and nothing ran off the side at phone width. Not tried: a real phone, the reduced-motion setting, and the ring after a finished day. Backend tests were not run.

## Waffle loader (2026-12-28)
On `new-template`, frontend only: `components/Loader.tsx` and the keyframes at the end of `index.css`. It replaces every loading message and also shows where screens used to wait blank. `npm run build` passes, with a new warning that the script file is just over 500 kB. In a browser with requests slowed, on a temporary database since dropped: the first screen, staff and admin screens, the Leave date check and the check-in location button. Not tried: a real phone, the reduced-motion setting, and the "Checking in" and "Checking out" buttons.

Later the same day: one waffle per screen. In a browser with slowed requests, on a temporary database since dropped, the staff History, Leave and Fix pages and the admin pages never held more than one. `npm run build` passes.

## Leave calendar and softer colours (2026-12-28)
On `new-template`, frontend only. The employee's Leave page picks days on a calendar and has a larger reason box; attendance calendar colours are tints. `npm run build` passes. In a browser against a temporary database, since dropped: a three-day request with a reason sent at 375px, History colours at 375px, and Leave at 1280px. Backend tests were not run, as no backend file changed.

## New template (2026-12-28)
Branch `new-template`, frontend only: new menus and screen layouts, with the same screens, addresses and rules. `npm run build` passes. Backend tests were not run, as no backend file changed.

In a browser against a temporary database on the test branch, since dropped, with made-up people: sign-in, every admin screen at 375px with none running off the side, and the dashboard, calendar, employee and shifts screens at 1280px; staff Today, Leave and History, with History, Fix, Leave and Today also checked at 1024px for sideways scrolling. The More sheet opens and closes with Escape. Not tried: a real phone, check-in with camera and location in the new panel, and the pending, rejected and suspended account screens.

To repeat such a check while the owner's backend holds port 8000, serve the temporary backend and a second frontend on other ports, and open the latter at 127.0.0.1 so that the sign-in cookie for localhost is not replaced.

## Attendance calendar (2026-12-28)
A month calendar on the employee's History tab and on the admin's Attendance page (one employee chosen), with two new read endpoints. No migration. The 11 new tests pass, and the payroll, history and permission tests pass (27). The full backend suite was not run. `npm run build` passes.

In a browser against a temporary database on the test branch, since dropped, with made-up records showing every colour: staff at phone width; admin at phone width and 1280px, with a day's detail, an earlier month, the Everyone list and the link from an employee's page. The absent, paid and unpaid counts matched the salary figures. Not tried: a real phone, and the calendar of someone who has left.

## Restyle to match the website (2026-12-28)
Frontend only. `npm run build` passes. Backend tests were not run, as no backend file changed.

In a browser against a temporary database on the test branch, since dropped, with made-up people and stand-ins for camera, location and photos, and no Google Sheet set up: sign-in, register screen, check-in, checkout, history, asking for leave, fix and alerts at phone width; the admin screens at 1280px, with a leave approved over the limit and the finalize confirmation opened. At 375px no admin screen ran off the side. Text and field border colours pass contrast checks. Fixed during the check: the two leave date fields were clipped on a narrow phone, and the pay column was cut off in Payroll.

Not tried: a real phone, the pending, rejected and suspended account screens, the forced password change, and the finalized and reopen view of Payroll.

## Checked in Phase 8
272 of 273 tests passed in one run; the other hit a closed database connection during setup, in a run that spanned the computer's standby, and passed when run again. Two tests added after it started also pass (275 in all).

An empty installation was walked through in a browser on a temporary database, with stand-ins for camera, location and photos: the outlet prompt, adding an outlet and shift, registering, the wait for approval, approval, refused and accepted check-in and checkout, leave and its approval, the dashboard, finalize, reopen and the audit log. It found that the Dashboard did not prompt for the first outlet, which is fixed.

The job deleted a real Cloudinary picture dated 46 days old.

Pushed and deployed at commit `16a1d1c` (static site only; the backend code had not changed). On the live site without signing in: the pages load, the served script matches the local build and contains the outlet prompt, the health check answers and an admin route asks for a sign-in.

## Checked in Phase 7
There are 273 backend tests. The 30 new ones pass, as do the leave, employee, outlet, correction, finalize, permission and photo tests, run in groups while building. The one full run was stopped before finishing, so the suite has not passed as a whole on this code.

In a browser against a throwaway database with a stand-in Sheet: the failed-sync alert, saving a rule, the retention warning, retrying a failed row, the audit log and its details, and phone width. The check found the admin menu running off the side on wide screens, which is fixed.

On the real Google Sheet in `.env`, with made-up records: the five tabs and headers were created, a second send added no rows, text like a formula stayed text, and no coordinates or photo ids arrived.

Deployed at commit `97e876c`. On the live site without signing in: the settings screens load, the new `/api` routes ask for a sign-in, the jobs route refuses a call without its secret, and the served script matches the local build. Not checked there: signed-in screens, the scheduled job and the Sheet.

After the project owner added the settings, Render redeployed `97e876c` and one run started by hand from GitHub succeeded: the job answered 200, which means no step reported a failure, and the backend log showed no Sheet warnings. The project owner then confirmed that the `trial` Sheet shows its tabs. Not confirmed: a run started by the schedule.

Not tried: the audit log filters and paging in a browser, deletion of a real photo by the job.

## Checked in Phase 6
Deployed at commit `b5d4b48`, after the project owner reported applying `0003` to `trial`. On the live site without signing in: `/`, `/history`, `/admin/dashboard`, `/admin/payroll` and `/admin/performance` load, the health check answers, the new `/api` routes ask for a sign-in, and the site serves the same script as the local build. The project owner then signed in on the live site and confirmed that Dashboard and Payroll load. Finalizing was not reported as tried there.

In a browser against a throwaway database on the test branch, with made-up people: the dashboard for this month and the last, payroll with a waiting request blocking finalize, finalize, the CSV's contents, reopen, the performance table, the last working day field refusing a date before a check-in, and the employee's month summary at phone width. The check found the admin pages scrolling sideways, which is fixed.

The lock that stops a request slipping in while a month is finalized was confirmed by removing it: the test then fails.

Covered by backend tests but not clicked through: the performance outlet filter and order, a completed deactivation, finalizing while someone is still checked in, and the employee's view of a finalized month. The CSV was read in the page and not saved or opened in a spreadsheet. The 30 second refresh was not watched.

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
- The Neon project is in Singapore (`ap-southeast-1`), with the main and `trial` databases at `0003`. The full test run takes about 45 minutes from India, and a computer going into standby stops it. Host the backend near the database.
- Photos and coordinates are deleted only once the scheduled job runs. A photo that cannot be deleted after a failed save is only logged.
- Start real use on the first day of a month. Starting later counts the earlier days as absent for anyone with an earlier joining date.
- Finalized figures keep the outlet, but show the employee's and outlet's current names.
- The Sheet shows names and the home outlet as they were when a row was last sent: renaming someone or an outlet, or a transfer reaching its date, does not resend older rows.
- The frontend has no automated tests. Adding them needs a new dependency.
- The employee count on an outlet leaves out people whose joining date or transfer is still in the future.
- Temporary cover is checked against the home outlet on its first day only, so a later transfer can overlap cover at the same outlet.
- Registration has no attempt limit. The SRS asks only for one on login.
- The request lists show at most 100 per status and the alerts list the latest 50, with no paging. The request lists also run several queries per request.
- Starlette warns that `TestClient` with `httpx` is deprecated in favour of `httpx2`. Changing the dependency needs approval.

## Open questions to settle before each phase
Ask one at a time.

- None recorded.

## Waiting on a person
- Wafflesome to confirm the items in SRS section 10.3.
