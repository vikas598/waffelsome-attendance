**SOFTWARE REQUIREMENTS  
SPECIFICATION**

**Wafflesome Employee Attendance & Workforce Management System**

*Version 1.1 \| Prepared for Internship Project \| 26 December 2026*

This document defines the functional scope, business rules, workflows, data/reporting expectations, and non-functional requirements for a multi-outlet employee attendance and workforce management web application.

# 1. Introduction

## 1.1 Purpose

The purpose of this SRS is to define a web-based system for Wafflesome to record, validate, monitor, and report employee attendance across its outlets. It will also manage employee onboarding, outlet assignment, leave requests and approvals, configurable shift policies, work-hour balances, salary estimates, admin alerts, and company-wide performance dashboards.

## 1.2 Product Scope

The system will provide an employee-facing portal and a secure admin panel. Employees will log in with their phone number and password, check in with a live camera photo and GPS location, check out with GPS location, request leave, and view their own attendance and work-hour summaries. Admins will add and manage all outlets and employees, approve accounts and leaves, review attendance exceptions, configure shift policies, assign salaries, monitor performance, and view/export reports.

## 1.3 Intended Users

- Employees working at Wafflesome outlets.

- Authorized Wafflesome administrator(s) responsible for employee, outlet, attendance, leave, and payroll oversight.

## 1.4 Definitions

| **Term**                     | **Meaning**                                                                                                                     |
|------------------------------|---------------------------------------------------------------------------------------------------------------------------------|
| Outlet                       | A Wafflesome cafe/store location with its own address, GPS coordinates, and workforce. Every outlet is entered by an admin.     |
| Temporary assignment         | Admin permission for an employee to work at another outlet on specific dates. The home outlet does not change.                  |
| Required shift               | The employee's assigned daily target duration, such as 8 or 10 hours.                                                           |
| Attendance day               | The 5:00 AM to 5:00 AM period to which a shift belongs. A shift counts entirely towards the attendance day on which it started. |
| Worked time                  | Elapsed time between check-in and check-out, including breaks, subject to approved attendance corrections.                      |
| Short time / undertime       | The positive difference when worked time is below the required shift duration.                                                  |
| Overtime                     | The positive difference when worked time exceeds the required shift duration.                                                   |
| Net balance                  | Overtime minus short time; positive means net overtime, negative means net undertime.                                           |
| Manual attendance correction | An employee-submitted request for a missing check-in or check-out, which requires admin approval.                               |
| Absent                       | An expected working day with no check-in and no approved leave.                                                                 |
| Unpaid leave                 | Approved leave beyond the monthly paid allowance. Each day deducts one day's salary.                                            |
| Source of truth              | The application database; Google Sheets is a synchronized reporting destination, not the authoritative database.                |

# 2. Overall Description

## 2.1 Product Perspective

The application is a centralized workforce system for multiple outlets. It will be a responsive web application usable on employee smartphones and admin desktop/mobile browsers. The backend will validate business rules and persist records in PostgreSQL. Attendance photos will be stored in a secure media service, and reporting data will be synchronized to Google Sheets.

## 2.2 Proposed Technology

| **Layer**      | **Proposed technology**                                                                          |
|----------------|--------------------------------------------------------------------------------------------------|
| Frontend       | React, TypeScript (recommended), Tailwind CSS                                                    |
| Backend/API    | Python FastAPI                                                                                   |
| Database       | PostgreSQL, SQLAlchemy, Alembic migrations                                                       |
| Authentication | Phone number and password, with securely hashed passwords and admin approval of each new account |
| Photo storage  | Cloudinary or equivalent private/controlled object storage                                       |
| Maps / GPS     | Browser Geolocation API; Leaflet with OpenStreetMap for admin map views                          |
| Live updates   | Polling or WebSockets for dashboard updates; MVP may use polling                                 |
| Reporting      | Google Sheets API with service-account access                                                    |
| Deployment     | HTTPS frontend hosting and FastAPI hosting; managed PostgreSQL                                   |

## 2.3 Assumptions and Dependencies

- The system starts with no outlets. Admins enter every outlet, including the first ones, with its name, address, latitude, longitude, and allowed GPS radius. No outlet data is preloaded or hardcoded.

- Wafflesome will confirm the policy decisions recorded in Section 10 before live payroll use.

- Employees use a smartphone with camera, GPS/location services, and an internet connection.

- GPS and camera access require a secure HTTPS origin and user permission.

- Google Sheets integration requires a company-owned spreadsheet and appropriately restricted Google service-account credentials.

- Phone ownership is checked by the admin before approval, for example by calling the number. OTP verification is not part of the MVP.

- The browser can capture location when the user interacts with the app, but reliable continuous background location tracking is outside the standard web MVP.

# 3. Roles and Access Control

| **Role** | **Permissions**                                                                                                                                                                                                                                                                                                                                                                                                                                 |
|----------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Employee | Register/login with phone number and password; view own profile and attendance; check in/out; submit leave requests; submit missed check-in or checkout requests with reason; view own work-hour, leave, and salary-deduction summaries.                                                                                                                                                                                                        |
| Admin    | Access admin dashboard; approve/reject employee registrations; add/edit/deactivate all outlets and their coordinates; create other admin accounts; reset employee passwords; assign employees to outlets and shift policies; set salaries; view all employee/outlet records; approve/reject leave, override the outlet leave limit, and approve/reject attendance corrections; manage attendance exceptions; view/export analytics and reports. |

- Employee access must be restricted to that employee's own records.

- Admin access must be protected by role-based authorization and must not be granted merely because a user knows an admin URL.

- There may be several admins, all with equal access. Each admin must have an individual login so that the audit log identifies who took each action. The first admin account is created during system setup.

- Admin actions affecting salary, outlet assignment, attendance corrections, or approvals must be recorded in an audit log.

# 4. Functional Requirements

## 4.1 Employee Registration and Login

- The landing/login interface will provide a clearly labeled Employee Login option.

- Employees will register with their name, phone number, and a password, and sign in using their phone number and password.

- Before approving an account, the admin must check that the phone number belongs to the employee.

- New employee accounts will have a Pending Approval status until an admin approves them.

- Admin approval will include assigning the employee to a specific outlet and setting their shift policy and salary. At least one active outlet must exist before an employee can be approved.

- Pending, rejected, suspended, or deactivated accounts must not be able to mark attendance.

- The system will prevent duplicate active accounts for the same phone number. An admin can reset a forgotten password after confirming the employee's identity.

## 4.2 Outlet Management (Admin)

- The system starts with an empty outlet list. Admin adds every outlet through the admin panel, without developer intervention.

- When no outlets exist, the admin panel must show a clear prompt to add the first outlet.

- For each outlet, admin must enter a unique name/identifier, address, latitude, longitude, and allowed GPS radius. Status and an optional outlet-specific shift policy can also be set.

- The system must reject missing or invalid values, including latitude outside -90 to 90, longitude outside -180 to 180, and a radius of zero or less. The entered point should be shown on a map so admin can confirm it before saving.

- Admin can edit outlet details, location coordinates, radius, and active/inactive status.

- Admin can view employees assigned to an outlet and its attendance, leave, and performance summaries.

- Admin can transfer an employee to another outlet; the change must be timestamped and historical attendance must retain the outlet where it occurred.

- Admin can temporarily assign an employee to another outlet for specific dates. On those dates check-in is validated against the temporary outlet; the home outlet stays the same.

- Admin can allow an individual employee to check in and check out at any active outlet, and can withdraw it. It is off for everyone until an admin turns it on. The employee's shift, leave limit and salary still follow their assigned outlet.

- Deactivating an outlet must not delete its historical attendance or payroll records.

## 4.3 Employee Management (Admin)

- Admin can view, approve, reject, suspend, reactivate, and deactivate employee accounts.

- Admin assigns each employee to one active home outlet and an applicable shift policy.

- Admin manually assigns and updates employee salary and records effective date and reason for changes.

- Admin can view employee profile, attendance history, leave usage, absences, total short time, total overtime, net balance, and salary estimate.

- Admin can update employee details and transfer employees between outlets while preserving historical records.

## 4.4 Check-In

1.  Employee opens the attendance page and selects Check In.

2.  The browser requests location permission and captures the employee's current GPS coordinates.

3.  The app opens the device camera for a live check-in photo; gallery uploads should not be accepted for this live-photo requirement unless company policy explicitly allows them.

4.  The backend validates the employee's account status, outlet for that date (home or temporary, or any active outlet if an admin has allowed it for that employee), current attendance state, GPS distance, and required photo.

5.  If location is within that outlet's configured radius, the check-in is accepted and timestamped by the server.

6.  If location is outside the allowed radius, check-in is rejected and a clear reason is displayed.

7.  If GPS or the camera is unavailable, the employee can submit a missed check-in request (Section 4.6).

8.  The attendance record stores employee, outlet, server timestamp, coordinates, location-validation result, photo reference, and event type.

9.  Only one check-in is allowed per attendance day. A duplicate check-in, or a check-in while a session is still open before its cutoff, must be prevented.

### Face check (added 2027-01-01)

1.  Each employee agrees to a notice and takes a live selfie, called the face photo. Gallery pictures are not accepted. It is separate from the profile photo. An approved employee who has not sent one, or was asked for a new one, must send it before using the app. They need not wait for its approval. Until then only their profile, password and sign-out are open.

2.  An admin approves it, or asks for a new one with a reason. Only an admin can have an approved one replaced. It is deleted when it is replaced or refused, or when the employee is deactivated.

3.  At check-in, after the location is accepted, the check-in photo is compared with the approved face photo by Amazon Rekognition.

4.  If they do not match, or there is not exactly one face, the employee may try two more times that day. After the third try the check-in is accepted, marked "Not matched", and all admins are alerted. The check-in time is that of the first try if it was within 10 minutes, otherwise the time of the accepted one.

5.  If there is no approved face photo, or the service does not answer, the check-in is accepted and marked "Not checked".

6.  An admin compares the two photos and records "Same person" or "Different person". The result never changes attendance or salary by itself.

7.  Each outlet has face checking off, record only, or on. It starts off. Record only compares once, keeps the result for admins and changes nothing for staff: no second try and no alert. When it is on and the face matches, the employee is told "Face matched" after checking in. The outlet the employee is at decides. Checkout is not checked.

8.  Admins see, for each outlet, how many check-ins matched, did not match or were not checked, and where they disagreed with the result. They set how alike faces must be in Settings.

## 4.5 Check-Out

- Employee can check out only when a valid open check-in session exists.

- Checkout requires the employee's current GPS location to be within the allowed radius of the outlet where they checked in, or of any active outlet if an admin has allowed it for that employee. A checkout photo is not required.

- Before checkout is completed, the app shows the hours worked so far and asks the employee to confirm, because only one checkout is allowed per attendance day.

- An employee who leaves the outlet without checking out must submit a missed checkout request.

- The system calculates the elapsed work duration and updates daily attendance status, short time, overtime, and monthly summaries.

- The system prevents duplicate checkout events and invalid negative or implausible durations.

- Admin can view the checkout event and its calculated work duration.

## 4.6 Missed Check-In/Check-Out and Manual Correction

- A session still open 14 hours after check-in (configurable) is marked Incomplete. It counts no worked hours until a correction is approved.

- An Incomplete session must not block the employee's next check-in.

- Admin receives an alert identifying the employee, outlet, date, and missing checkout.

- Employee can submit a request for a missed check-in or checkout with the proposed time and a mandatory explanation/reason. A missed check-in request creates an attendance session only if it is approved.

- The request is marked Pending Admin Review and does not alter approved work hours until approved.

- Admin can approve or reject the request and optionally enter an admin note.

- On approval, the attendance record is updated, calculations are recomputed, and the action is audit logged.

- Admin is notified when an employee submits a manual correction, including the employee's reason.

- The system must retain original event data and correction history rather than silently overwriting records.

## 4.7 Shift Policy and Work-Hour Calculation

- Admin can configure required daily shift duration, including examples such as 8 hours or 10 hours.

- Shift duration can be configured globally, per outlet, or per employee. An employee-level setting overrides the outlet setting, which overrides the global setting.

- Shifts are based on hours only. There are no fixed start or end times, so there is no late marking or grace period.

- Overnight shifts are supported. A shift that starts in the evening and ends at 2:00 AM or 3:00 AM counts entirely towards the attendance day on which it started, including at month end.

- The attendance day runs from 5:00 AM to 5:00 AM (configurable). A check-in after midnight but before 5:00 AM belongs to the previous attendance day.

- Each attendance date is evaluated against the employee's effective required shift duration for that date.

- Worked time is calculated from valid check-in/check-out events, subject to approved corrections.

- Breaks are included in worked time and are not deducted.

- Attendance status is based on worked time as a percentage of the required shift duration (Section 4.8).

## 4.8 Daily Status and Monthly Balance

| **Condition**                             | **Status**                           |
|-------------------------------------------|--------------------------------------|
| Worked less than 75% of the shift         | Red — critically short               |
| Worked 75% to less than 100% of the shift | Orange — short time                  |
| Worked 100% of the shift or more          | Green — shift target met or exceeded |

For an 8-hour shift, red is under 6 hours, orange is 6 to under 8 hours, and green is 8 hours or more. For a 10-hour shift, red is under 7.5 hours, orange is 7.5 to under 10 hours, and green is 10 hours or more.

| **Metric**               | **Calculation**                                        |
|--------------------------|--------------------------------------------------------|
| Daily short time         | max(required shift duration − approved worked time, 0) |
| Daily overtime           | max(approved worked time − required shift duration, 0) |
| Monthly total short time | Sum of daily short time for the selected month         |
| Monthly total overtime   | Sum of daily overtime for the selected month           |
| Net balance              | Monthly total overtime − monthly total short time      |

- Short time and overtime must be displayed as separate totals and must never be hidden by netting them together.

- Net balance must be shown in a separate column and expressed as net overtime when positive or net undertime when negative.

- Example: 5 hours short time and 8 hours overtime produces +3 hours net overtime; 10 hours short time and 4 hours overtime produces −6 hours net undertime.

- Short time is deducted from the salary estimate day by day (section 4.12). Overtime and net balance are for display only and do not change it.

- Every day is an expected working day; there is no weekly off. An expected working day with no check-in and no approved leave is marked Absent after the attendance day ends. Leave and absent days do not add short time.

- The reporting period and attendance date/time zone should use the company's configured local time zone (expected Asia/Kolkata).

## 4.9 Leave Management

- Each employee receives a configurable allowance of four paid leave days per calendar month by default. The four days may be taken separately or together.

- Leave beyond the paid allowance can be requested as unpaid leave. If approved, it is recorded as Unpaid Leave rather than Absent, and each day deducts one day's salary.

- For a date range that spans two months, each day counts towards the allowance of the month in which it falls.

- Employee can request leave for a chosen date or date range and provide an optional reason.

- Leave requests have Pending, Approved, Rejected, or Cancelled status.

- Admin has sole authority to approve or reject requests.

- By default, the system must block a third approved leave at the same outlet on the same date. Only approved leave, paid or unpaid, counts towards this limit.

- Admin can override the two-person limit by entering a mandatory reason. The override must be recorded in the audit log.

- The system must show how many requested days are paid and unpaid before submission, and prevent duplicate/overlapping requests.

- Admin should see outlet staffing/approved leave count before deciding a request.

- Employee receives the decision and can view leave balance and request history.

- MVP uses full-day leave only. Unused leave is not carried forward.

## 4.10 Notifications and Alerts

- Admin alert when an employee has not checked out within 14 hours of check-in (configurable).

- Admin alert when an employee submits a missed check-in or checkout request, including the reason.

- Admin alert for new employee registration awaiting approval.

- Admin alert for new leave requests.

- Employee notification for leave approval/rejection and attendance correction approval/rejection.

- Optional admin alerts for location validation failures, unusual attendance, or repeated missed checkouts.

- Tapping an alert opens the page it is about and removes it from the list. Alerts can also be cleared all at once.

- MVP notifications are in-app only; email, SMS, or WhatsApp delivery is an optional extension and requires provider configuration.

## 4.11 Admin Dashboard and Analytics

- Company-wide overview of total employees, active outlets, today's present/absent employees, pending approvals, pending leaves, and incomplete attendance.

- Show total company and outlet-level short time, overtime, and net balance for selected month.

- Show employee performance table with employee name/ID, outlet, attendance days, paid leave, unpaid leave, absent days, missed checkouts, total short time, total overtime, net balance, and salary estimate.

- Show overtime leaderboard ranking employees by accumulated overtime for the selected period.

- Show the best-performing employee, measured by target-hours completion: days with a full shift completed ÷ expected working days in the period. Approved leave days are excluded from expected working days; absent days are included. Example: 24 full-shift days out of 26 is 92%.

- Allow filtering by outlet, employee, date range, month, attendance status, and pending action.

- Allow admin to open an employee's detailed daily attendance and correction history.

- Dashboard data should refresh promptly after attendance, approval, or correction events.

## 4.12 Salary and Payroll Estimate

- Admin manually assigns each employee's monthly salary.

- One day's salary = monthly salary ÷ 26. The divisor of 26 reflects 30 days less the four paid leave days and is fixed for every month.

- Estimated deduction = (absent days + unpaid leave days) × one day's salary + the short-time deduction. The four paid leave days cause no deduction.

- Short-time deduction = for each completed day, one day's salary × minutes short ÷ that day's required minutes. Every minute counts. Each day stands alone: overtime on another day does not reduce it. Example: on a ₹15,000 salary, 2 hours 9 minutes short of an 8-hour shift deducts ₹155.05. An Incomplete day deducts nothing.

- Estimated payable amount = monthly salary − estimated deduction, and never below zero. Example: on a ₹15,000 salary, one day is ₹576.92, so two absent days give an estimated payable amount of ₹13,846.15.

- The system must not calculate overtime pay. It displays each employee's total overtime and short-time hours for the month; any overtime reward is decided and given by the admin outside the system.

- The system displays base salary, absent days, unpaid leave days, short-time deduction, estimated deduction, and estimated payable amount separately. Employees see their own on a Salary page.

- Admin can review and approve/finalize payroll figures; the MVP does not automatically transfer salary or execute payroll payments.

- If a correction affects a finalized month, admin can reopen that month with a mandatory reason, recalculate it, and finalize it again. Both versions must be kept in the audit log.

- Salary and payroll calculation changes must be auditable, and historical months should retain the policy/rate used for calculation.

## 4.13 Google Sheets Reporting

- Application database remains the authoritative source of attendance, employee, leave, and payroll records.

- FastAPI synchronizes relevant records and calculated summaries to a company-controlled Google Sheet using the Google Sheets API.

- Attendance check-in/out, approved corrections, leave decisions, employee/outlet changes, and monthly calculations should trigger synchronization or a reliable queued sync process.

- Suggested tabs: Employees, Outlets, Daily Attendance, Leave Requests, Monthly Summary, Payroll Estimate, and Audit/Corrections.

- Monthly Summary should include employee, outlet, month, required shift, attendance days, paid leave, unpaid leave, absent days, total worked time, total short time, total overtime, net balance, salary, estimated deduction, and estimated payable amount.

- The system must handle API errors and retries, record sync status, and provide an admin-visible indication when a sheet update fails.

- Credentials must be stored securely on the backend; they must never be exposed to the React frontend.

- Admin should not edit the sheet as the primary way to change application records; application edits should flow from the web app to Sheets.

- Attendance photos and GPS coordinates of employees must not be copied to Google Sheets.

## 4.14 Audit Trail

- Record sensitive admin actions: employee approval/rejection, password resets, admin account creation, outlet creation and changes, outlet and temporary assignments, salary changes, shift policy changes, leave decisions and limit overrides, attendance corrections, and payroll finalization or reopening.

- Audit entry should include actor, action, target record, timestamp, before/after values where appropriate, and reason/note.

- Audit records should be append-only for normal users and visible to authorized admins.

# 5. Data Requirements / Suggested Core Entities

| **Entity**             | **Key fields / purpose**                                                                                                                                                   |
|------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Admin/User             | ID, phone, password hash, role, account status, created/updated timestamps                                                                                                 |
| Employee Profile       | User ID, employee code/name, home outlet, shift policy, salary, joining date, status                                                                                       |
| Outlet                 | ID, name, address, latitude, longitude, allowed radius, status, policy settings, created by (admin). Table is empty at first launch                                        |
| Temporary Assignment   | ID, employee, temporary outlet, start/end dates, assigned by, created timestamp                                                                                            |
| Shift Policy           | ID, name, required duration, status threshold percentages, effective dates                                                                                                 |
| Attendance Session     | ID, employee, outlet, attendance date, check-in/check-out timestamps, coordinates, check-in photo reference, validation status, worked duration, source/status             |
| Attendance Correction  | ID, employee, attendance date, type (missed check-in/checkout), attendance session (if one exists), requested time, reason, admin decision, decision timestamp, audit data |
| Leave Request          | ID, employee, outlet, date(s), paid/unpaid days, reason, status, approver, limit-override reason, decision timestamp                                                       |
| Monthly Summary        | Employee, month, required time, worked time, short time, overtime, net balance, leave and absent days, salary estimate, finalized status, version                          |
| Face Photo             | ID, employee, photo reference, status, notice version and time agreed, admin decision, reason, decision timestamp |
| Notification           | Recipient, type, message/data, read status, created timestamp                                                                                                              |
| Audit Log              | Actor, action, entity, entity ID, before/after data, reason, timestamp                                                                                                     |
| Google Sheets Sync Log | Record/type, status, attempt count, last attempt, error details, synced timestamp                                                                                          |

# 6. User Workflows

## 6.1 Employee Onboarding

1.  Employee registers with name, phone number, and password.

2.  System creates a Pending Approval profile.

3.  Admin checks the phone number, approves or rejects the registration, and on approval assigns outlet, shift policy, and salary.

4.  Employee receives account status and can access attendance features after approval.

## 6.2 Daily Attendance

1.  Employee logs in and sees their outlet for the day and today's attendance status.

2.  Employee captures live photo and GPS location to check in.

3.  Backend validates location against the outlet for that date and stores the check-in.

4.  Employee works their shift, confirms checkout, and checks out within the outlet radius.

5.  Backend calculates worked time, daily status, short time/overtime, and updates monthly totals.

6.  Dashboard and Google Sheets reporting are synchronized.

## 6.3 Leave Request

1.  Employee selects date(s), checks remaining allowance, and submits request.

2.  Admin reviews request alongside outlet staffing, paid/unpaid days, and leave cap.

3.  Admin approves or rejects.

4.  System checks the outlet maximum before approval (or records the override reason), records the decision, and notifies the employee.

## 6.4 Missed Check-In or Checkout

1.  For a missed checkout, the session is marked Incomplete 14 hours after check-in and admin receives an alert. The employee can still check in for the next shift.

2.  For a missed check-in, no session exists until a request is approved.

3.  Employee submits the proposed check-in or checkout time and reason.

4.  Admin reviews and approves/rejects.

5.  On approval, attendance and balances are recalculated, audit log is updated, and Google Sheets sync is triggered.

# 7. Non-Functional Requirements

- Security: HTTPS, securely hashed passwords, login attempt limits, short-lived access tokens/refresh strategy, role-based authorization, input validation, and secrets stored only in backend environment variables.

- Privacy: collect only necessary location/photo data; clearly disclose purpose; restrict access to attendance photos and location records; automatically delete attendance photos and GPS coordinates after 45 days. Attendance hours, location-validation results, leave, salary, and audit records are kept.

- Reliability: database transactions for attendance and leave-cap enforcement; no duplicate attendance events; sync failures must not lose primary database records.

- Consistency: concurrent leave approvals must not allow more than two approved employees per outlet/date without a recorded admin override; enforce this in backend/database logic.

- Usability: mobile-first employee interface, clear error messages, accessible status colors with text labels, and simple admin workflows.

- Performance: common dashboard and attendance operations should respond promptly under the expected workforce size; expected scale is approximately 10 outlets, once added by admin, and 7–8 employees per outlet.

- Maintainability: modular FastAPI routers/services, database migrations, typed frontend components, documented environment setup, and tests for business rules.

- Time handling: store timestamps consistently (UTC recommended) and display in Asia/Kolkata; calculations must use the 5:00 AM to 5:00 AM attendance day and shift policy.

- Auditability: sensitive changes and manual corrections must retain a traceable history.

# 8. MVP Scope and Out of Scope

## 8.1 Required MVP

- Phone-and-password employee registration/login and admin approval.

- Admin login, multiple equal admin accounts, and role-protected panel.

- Admin entry of all outlets and coordinates from an empty start, editing, and GPS validation.

- Employee assignment, temporary outlet assignment, configurable shift duration, and manually assigned salary.

- Live check-in photo, GPS capture, one check-in/check-out per day, overnight shifts, and attendance history.

- Missing checkout alerts and employee missed check-in/checkout requests with reason/admin approval.

- Leave requests, admin approval/rejection, four paid days per month, unpaid leave, and two-person outlet/day limit with admin override.

- Daily red/orange/green status, separate monthly short time and overtime, and net balance.

- Salary estimates with deductions for absence, unpaid leave and short time, plus month finalization and reopening.

- Admin dashboard, outlet/employee filters, performance view, and overtime leaderboard.

- Google Sheets synchronization and deployment.

- Face check at check-in against a photo an admin approved (Section 4.4).

## 8.2 Out of Scope for Initial MVP

- Native Android/iOS app and dependable background GPS tracking while the app is closed.

- Automated salary disbursement, bank integration, or legally finalized payroll processing.

- Checking that the face is a live person, and face checking at checkout.

- Advanced GPS spoofing detection or device attestation.

- SMS/WhatsApp/email notification delivery unless a provider and budget are supplied.

- OTP verification of phone numbers.

- Overtime pay and late-arrival penalties.

- Complex roster scheduling, rotating shifts, break deductions, half-day leave, holiday calendars, and leave carry-forward unless explicitly prioritized.

- Multi-level approval chains, franchise-specific admin roles, or integration with existing HR/payroll systems.

# 9. Acceptance Criteria

- A new employee can register with a phone number and password, and remains blocked from attendance until admin approval.

- A new installation contains no outlets, and the admin is prompted to add one.

- Admin can add an outlet by entering its name, address, latitude, longitude, and radius without developer help, and can then approve an employee and assign outlet, shift duration, and salary.

- An employee can check in only when their GPS is within the configured radius of their outlet for that date, or of any active outlet if an admin has allowed it for them, and a live photo is supplied.

- An employee can check out only within the radius of the outlet where they checked in, or of any active outlet if allowed, and cannot check in twice in one attendance day.

- A shift from 6:00 PM to 2:00 AM is recorded entirely on the day it started.

- A valid check-in and checkout produce correct worked time and daily status.

- The system calculates daily and monthly short time, overtime, and net balance independently and correctly.

- The system blocks a third approved leave for the same outlet/date unless admin enters an override reason, and treats approved leave beyond four days in a month as unpaid.

- Admin can approve/reject leave and missed check-in/checkout requests.

- A missed checkout creates an admin alert and does not block the next check-in; a submitted request alerts admin with employee and reason.

- Admin dashboard displays company/outlet/employee summaries and an overtime leaderboard for a selected period.

- Estimated payable amount deducts salary ÷ 26 for each absent or unpaid leave day and the missed share of each short day, and is not changed by overtime.

- Admin can reopen a finalized month with a reason, and both versions remain traceable.

- Photos and GPS coordinates older than 45 days are deleted automatically.

- Relevant records and monthly summaries appear in the configured Google Sheet, and sync errors are visible/retryable.

- Employee users cannot access other employees' records or admin-only functionality.

# 10. Policy Decisions and Items to Confirm

## 10.1 Decisions Adopted in Version 1.1

These decisions replace the open questions in version 1.0. They remain subject to Wafflesome's confirmation.

| **Topic**                 | **Decision**                                                                    |
|---------------------------|---------------------------------------------------------------------------------|
| Outlets                   | None preloaded; admin enters every outlet and its coordinates                   |
| Login                     | Phone number and password; no OTP                                               |
| Admins                    | Several, with equal access and individual logins                                |
| Shift timing              | Required hours only; no fixed times or late marking                             |
| Check-in and checkout     | One of each per attendance day; photo and GPS at check-in, GPS only at checkout |
| Missed events             | Employee request with admin approval; next check-in is not blocked              |
| Status limits             | Red under 75%, orange 75% to under 100%, green 100% or more                     |
| Weekly off                | None; every day is an expected working day                                      |
| Leave                     | Four paid days per calendar month, then unpaid leave on approval                |
| Outlet leave limit        | Two approved employees per day; admin override with reason                      |
| Payroll divisor           | 26                                                                              |
| Salary deductions         | Absent days, unpaid leave days and short time                                   |
| Overtime and short time   | Short time is deducted day by day; overtime hours are displayed only            |
| Working at another outlet | Temporary assignment by admin for specific dates                                |
| Best performer            | Target-hours completion percentage                                              |
| Photo and GPS retention   | 45 days                                                                         |
| Finalized months          | Admin can reopen with reason; both versions kept                                |

## 10.2 Working Defaults

These values were assumed to complete the specification and can be changed.

- Missed-checkout cutoff: 14 hours after check-in.

- Attendance day: 5:00 AM to 5:00 AM.

- Breaks count as worked time.

- Notifications are in-app only.

- An Incomplete day with a valid check-in is not treated as Absent for salary, but it counts no hours and is not a full-shift day.

## 10.3 Items to Confirm with Wafflesome

- Is password login with an admin check of the phone number acceptable in place of OTP?

- Are the absence of a weekly off and discretionary overtime rewards permitted under the labour rules of each state where outlets operate?

- How should salary be estimated for employees who join, leave, or have a salary change mid-month?

- Who will enter the outlet details, and what GPS radius should be used for each outlet?

# 11. Recommended Implementation Order

1.  Database schema, migrations, configuration, role-based authentication, and first admin account.

2.  Outlet entry by admin, then employee management, onboarding approval, salary, shift, and temporary assignment.

3.  Employee check-in/out with camera photo and GPS validation.

4.  Attendance calculations, overnight shifts, daily status, monthly short time/overtime/net balance.

5.  Leave requests, unpaid leave, and concurrent outlet/date capacity validation with override.

6.  Missed check-in/checkout request workflow, admin alerts, and audit logging.

7.  Salary estimate and month finalization, admin dashboard, employee/outlet analytics, and overtime leaderboard.

8.  Google Sheets synchronization, retries/status, testing, responsive polish, and deployment.

# 12. Document Status

This SRS captures the requirements provided for the Wafflesome internship assignment. The decisions in Section 10 should be confirmed by Wafflesome before final payroll and attendance rules are implemented. The document is a project specification, not a statement of legal compliance or a finalized HR/payroll policy.

| **Version**            | **Changes**                                                                                                  |
|------------------------|--------------------------------------------------------------------------------------------------------------|
| 1.0 (26 December 2026) | Initial specification                                                                                        |
| 1.1 (26 December 2026) | Open policy questions resolved; all outlets entered by admin; overtime pay and short-time deductions removed |
| 1.2 (2 January 2027)   | Short time is deducted from pay, each day on its own; employees get a Salary page                            |
