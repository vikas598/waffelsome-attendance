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

Afterwards, delete the test photos in Cloudinary (**Media Library**, folder `wafflesome/attendance`). The automatic 45-day deletion is not built yet.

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
1. On `wafflesome-api`, change the instance type from free to the smallest paid one (about $7 a month), so it no longer sleeps.
2. Change `DATABASE_URL` to the **main** database's pooled link.
3. In the same edit, replace `JWT_SECRET` with a new one. Without this, a sign-in made on `trial` could open a different person's account on the main database, because both number their users from 1.
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
4. Redeploy, sign in, and enter the real outlets.

## If something is wrong
| What you see | What to do |
| --- | --- |
| "Cannot reach the server" after a quiet spell | The free backend was asleep. Wait a minute and press **Try again** |
| The camera or location does not open | Use the `https://` address, and allow both for the site in the browser's settings |
| "Photo storage is unavailable" | Check `CLOUDINARY_URL` on `wafflesome-api`, then redeploy |
| The backend fails to start | Its **Logs** page names the setting that is missing |
