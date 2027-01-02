# Deployment

The app runs on Render, described by `render.yaml`:

| Service | What it is |
| --- | --- |
| `wafflesome-api` | The FastAPI backend, a web service in Singapore |
| `wafflesome` | The React site, a static site. It forwards `/api` to the backend, so both share one address |

Both are free while testing.

| Address | |
| --- | --- |
| Site | https://wafflesome.onrender.com |
| Backend | https://wafflesome-api.onrender.com |

A push that changes only code deploys nothing: you press Deploy. A push that changes `render.yaml` is applied by Render on its own, because **Auto Sync** is on for the Blueprint. To handle that by hand too, set **Auto Sync** to **No** under the Blueprint's **Settings**.

The GitHub repository is public. Never paste a database link or `CLOUDINARY_URL` into a chat, an issue or a file in the repository.

## 1. Before you start
1. Create your admin account on the main database, if you have not:
   ```powershell
   cd D:\projects\wafflesome\backend
   ```
   ```powershell
   uv run python -m app.cli create-admin
   ```
2. In the Neon console, open **Branches** and create a branch named `trial` with `main` as its parent. Your admin account is copied with it.
3. Choose **Connect**, select the `trial` branch, keep **connection pooling on**, and copy the link. You paste it into Render in the next part.

## 2. Create the services
1. Sign up at [render.com](https://render.com).
2. Choose **New**, then **Blueprint**. Under **Public Git Repository**, enter the repository's address. This gives Render no access to your GitHub account. If the repository becomes private, connect GitHub instead, for this repository only.
3. Pick the `main` branch. Render reads `render.yaml`.
4. When asked, enter:
   - `DATABASE_URL`: the `trial` link from part 1.
   - `CLOUDINARY_URL`: the same value as in your `.env`.
5. Apply, and wait until both services show as deployed.
6. Open `wafflesome-api` and copy its address, which ends in `.onrender.com`.

## 3. Forward `/api` to the backend
The rule is added to `render.yaml` only once the backend's real address is known. Render may give a service a different address than its name, and a guessed one could send passwords to someone else's service.

Under `routes` of the `wafflesome` service, **above** the `/*` rule:
```yaml
      - type: rewrite
        source: /api/*
        destination: https://THE-BACKEND-ADDRESS.onrender.com/api/*
```
Commit and push. In Render, open the Blueprint and press **Manual sync** if it has not synced by itself, then **Approve** if it asks before changing routes. The current rule is already in `render.yaml` and applied.

## 4. Test on a phone
1. On a computer, open the site's address and sign in as admin.
2. Add a shift policy, then an outlet where you are standing. In Google Maps, press and hold your spot to see its latitude and longitude.
3. On a phone, open the site and register an employee with a different phone number.
4. On the computer, approve the employee.
5. On the phone, sign in and check in. Allow the camera and location.
6. Reload the page. You should still be signed in.
7. Check out, then open **My attendance**.

Afterwards, delete the test photos in Cloudinary (**Media Library**, folder `wafflesome/attendance`), or leave them for the scheduled job, which deletes them after 45 days.

## 5. Google Sheets and the scheduled job
Do this **before** pushing `.github/workflows/jobs.yml`, or its runs fail and GitHub emails you.

**Each database needs its own Sheet**, because both number their records from 1 and would overwrite each other's rows.

### The Google account and Sheet
1. In the [Google Cloud console](https://console.cloud.google.com), create a project.
2. Under **APIs & Services**, then **Library**, find **Google Sheets API** and press **Enable**.
3. Under **IAM & Admin**, then **Service Accounts**, create one. It needs no roles.
4. Open it, choose **Keys**, **Add key**, **Create new key**, **JSON**. A file downloads. It is a password: keep it out of the repository and chats, and delete it once it is in `.env` and Render.
5. Create a blank Google Sheet. **Share** it with the service account's email address (ending in `iam.gserviceaccount.com`) as **Editor**.
6. Copy the Sheet's ID: the part of its address between `/d/` and `/edit`.

### On your computer
In `.env`, set these. Put the single quotes around the whole key file:
```
GOOGLE_SERVICE_ACCOUNT_JSON='{ ...the whole file... }'
GOOGLE_SHEET_ID=the-id-from-the-address
JOBS_SECRET=a-long-random-value
```
This makes a value for `JOBS_SECRET`:
```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### On Render and GitHub
1. On `wafflesome-api`, under **Environment**, add `GOOGLE_SERVICE_ACCOUNT_JSON` (the file's contents, without quotes), `GOOGLE_SHEET_ID` (the Sheet for `trial`) and `JOBS_SECRET` (make a new value).
2. In the GitHub repository, under **Settings**, **Secrets and variables**, **Actions**, add a repository secret `JOBS_SECRET` with the same value as on Render.
3. Push, then **Manual Deploy** both services.
4. On GitHub, open **Actions**, **Scheduled jobs**, **Run workflow**. It should turn green. After that it runs by itself about every 30 minutes; GitHub may start it late.

In the app, **Settings**, then **Sheet sync**, shows what is waiting or has failed.

## 6. Face checking
Nothing is compared until both keys below are set on `wafflesome-api` and an outlet has its face check on or set to record only.

1. In AWS, make a user with no console access and one policy that allows only `rekognition:CompareFaces`. Create an access key for it.
2. Turn on the AI services opt-out policy in AWS Organizations before any real photo is sent. Without it Amazon may keep photos to improve its services.
3. Put the key in `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`. The region is Mumbai (`ap-south-1`) unless `AWS_REGION` says otherwise.

4. To try the key from your computer, put both in `.env` and run `cd backend && uv run python -m app.cli check-face-key`. It sends a made-up picture, never a person's photo.

Then the trial:

1. Ask the staff of one outlet to send their face photo, and approve them.
2. Set that outlet's face check to **Record only**. Staff notice nothing.
3. Each day for a week or two, open Attendance, choose Face check, and say Same person or Different person. Look at some that matched too.
4. Open Face photos > Results. The match level belongs above the highest different person and below the lowest same person. Change it in Settings.
5. Set the outlet to **On**, then do the next one.

To turn it off everywhere, clear either key. Check-in goes on without it.

## Updating the deployed app
1. Push to GitHub.
2. If there is a new migration, apply it to the deployed database first. For the main database:
   ```powershell
   cd D:\projects\wafflesome\backend
   ```
   ```powershell
   uv run alembic upgrade head
   ```
   For `trial`, first run the line below exactly as written. It shows `Link:` and waits: paste the `trial` direct link (pooling off) there, which keeps it out of the command history.
   ```powershell
   $env:DATABASE_URL_UNPOOLED = Read-Host "Link"
   ```
   Then run the upgrade command above. It should show `Running upgrade`. Close the window afterwards, so later commands use the main database again.
3. In Render, choose **Manual Deploy** on each service that changed.

## Before staff use it
1. Put `wafflesome-api` on the smallest paid instance type (about $7 a month), so it no longer sleeps. `render.yaml` sets this with `plan: starter`; keep it there, or a Blueprint sync undoes a change made in the dashboard.
2. Change `DATABASE_URL` to the **main** database's pooled link.
3. In the same edit, replace `JWT_SECRET` with a new one. Without this, a sign-in made on `trial` could open a different person's account on the main database, because both number their users from 1.
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
4. Make a new blank Sheet for the main database, share it the same way, and change `GOOGLE_SHEET_ID` to it.
5. Redeploy, sign in, and enter the real outlets.
6. Replace the GitHub schedule with a Render **Cron Job** (at least $1 a month), every 30 minutes (`*/30 * * * *`), with `JOBS_SECRET` set to the same value and this command:
   ```bash
   curl --fail-with-body --max-time 300 -X POST -H "X-Jobs-Secret: $JOBS_SECRET" https://wafflesome-api.onrender.com/api/v1/internal/jobs/run
   ```
   Then on GitHub, under **Actions**, **Scheduled jobs**, choose **Disable workflow**.

## If something is wrong
| What you see | What to do |
| --- | --- |
| "Cannot reach the server" after a quiet spell | The free backend was asleep. Wait a minute and press **Try again** |
| The camera or location does not open | Use the `https://` address, and allow both for the site in the browser's settings |
| "Photo storage is unavailable" | Check `CLOUDINARY_URL` on `wafflesome-api`, then redeploy |
| The backend fails to start | Its **Logs** page names the setting that is missing |
| Sheet sync says no Sheet is set up | Set both Google variables on `wafflesome-api`, then redeploy |
| Sheet rows fail with `403` | Share the Sheet with the service account as **Editor**, then press **Retry** |
| The scheduled job fails with `401` | `JOBS_SECRET` differs between GitHub and Render, or is under 32 characters |
