# StaffAccess — Staff Login and Attendance

A staff attendance web app built with Flask, SQLAlchemy, MySQL (local/Docker), and PostgreSQL on Render. Staff can request accounts, sign in/out, and review attendance. Administrators approve accounts and manage staff.

## Features

- Staff sign-up requests with administrator approval
- Secure password hashing, sign-in, and sign-out
- Automatic attendance session tracking and personal history
- Admin dashboard to approve/activate staff and review attendance
- Responsive UI with interactive password visibility and live clock
- GitHub Actions CI and Render Blueprint deployment configuration

## Run locally

Requires Python 3.12+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY = "use-a-unique-long-random-secret"
$env:ADMIN_PASSWORD = "choose-a-unique-admin-password"
python app.py
```

Open http://localhost:5000. The local database defaults to SQLite. Set `ADMIN_PASSWORD` before the first run to create the initial administrator (`ADMIN001`). The app does not ship with a default administrator password.

New staff requests remain inactive until an administrator signs in and selects **Activate** in the staff directory.

## Docker Compose with MySQL

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace every placeholder with unique secrets, then run:

```powershell
docker compose up --build
```

Open http://localhost:5000. The MySQL data is persisted in the `mysql_data` volume; its host port is bound to localhost only.

## Tests

```powershell
python -m unittest discover -s tests -v
```

## GitHub Actions

`.github/workflows/ci.yml` runs the unit tests and builds the Docker image for pushes to `main`, pull requests, or a manual workflow run.

## Deploy to Render

`render.yaml` defines a Flask web service, PostgreSQL database, health check, generated secret key, and generated initial admin password. Import the repository into Render as a Blueprint and apply the configuration. The app auto-deploys on pushes to the connected repository.

After deployment, use `ADMIN001` and the `ADMIN_PASSWORD` environment value from the Render service settings to sign in, then approve new accounts in **Administration**. The configured value is synchronized to the administrator account when the app starts, so changing `ADMIN_PASSWORD` rotates the password at the next start. Keep the value private. Free service/database availability and retention depend on Render's current plan limits.

Do not commit `.env` or paste secret values into GitHub issues, workflow files, or this README.
