# GoodWork job portal

GoodWork is a job portal with user accounts, model-assisted screening, employer-provided company details, and admin moderation. Job postings are private while pending or rejected; only approved postings from employers not marked rejected are searchable by the public. The repository includes an optional Render free Web Service Blueprint and supports a separately managed PostgreSQL `DATABASE_URL`; local development continues to use SQLite.

## Local setup

Use Python 3.14.10 (pinned in `.python-version`) to match the checked-in scikit-learn model artifacts.

```powershell
py -3.14 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Generate a signing key locally:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Set `SECRET_KEY` in `.env` to the generated value before signing in. Keep `.env` private; it is excluded by `.gitignore`.

## Create the first admin

Admin accounts cannot be registered through the website. Provision one from a terminal; the password is requested interactively and is never placed in shell history:

```powershell
python -m backend.provision_admin --username site-admin
```

Choose a password with 12-72 UTF-8 bytes. The command creates the local SQLite schema if necessary and refuses to overwrite an existing account.

## Run and test

Start the app from the repository root:

```powershell
python -m uvicorn backend.main:app --reload
```

Open <http://127.0.0.1:8000>. The API documentation is at <http://127.0.0.1:8000/docs>.

Run the focused backend and workflow tests:

```powershell
python -m unittest discover -s tests -v
```

## Core workflows

- Visitors can search and view approved jobs and follow the employer's application link.
- Registered users can submit a job with the employer's website and official application link, see its classifier risk estimate, and track pending, approved, or rejected status.
- Every submitted job starts as `pending`, regardless of the model score.
- Admins sign in separately and can approve or reject pending job submissions, optionally recording a review note.
- Employer verification is a separate admin decision: admins can mark an employer pending, verified, or rejected and record a private evidence note. A decision to verify or reject requires a note.
- Public listings distinguish **Posting reviewed** from **Employer verified**. An approved listing with employer verification still pending is labeled **Employer not independently verified**; its model risk score is not exposed publicly. A rejected employer's listing is hidden from public search/details and cannot be approved until the employer is no longer rejected.
- The model threshold is `0.30`, as selected in `ml_model/final_evaluation.py`. The score informs review but never publishes a job automatically.

## Manual employer checks and trust labels

This local version uses only employer-submitted website/application URLs and manual admin review. Admins should compare the company name and job details with the employer's public website and check that the application destination is a plausible official careers page. Record a short note describing the public source checked; do not request, upload, or store identity documents. The app does not fetch or scrape employer websites, send verification email, or use paid verification services.

Employer verification is not proof of legal identity, and an employer-provided link can later change. A "Posting reviewed" label means an admin approved the job submission; "Employer verified" means an admin performed the documented manual check. Neither the ML score nor employer verification approves a posting automatically. Admins must still separately approve each job. Approved but unverified employers are visibly labeled as not independently verified; employers marked rejected are not shown publicly.

Before a real public launch, add operational safeguards appropriate to the deployment: HTTPS and secure token storage, managed secret rotation, production database backups/migrations, admin audit logging and account lifecycle controls, abuse/rate limiting, privacy/retention policies, monitoring, and a documented employer-verification process. This project is a local prototype; it is not deployed or production-ready.

The local database is `backend/fake_jobs.db`. On startup, the app applies additive schema updates for existing job tables. `DATABASE_URL` can select PostgreSQL; legacy `postgres://` and standard `postgresql://` URLs are normalized to the installed psycopg 3 driver. In production (`APP_ENV=production`), startup requires a PostgreSQL URL and refuses to fall back to local SQLite.

The classifier and vectorizer remain in `backend/` and are included in the repository. The artifacts were verified locally with Python 3.14 and scikit-learn `1.9.1`, which is pinned in `requirements.txt`. Keep that version matched when deploying; no model retraining is required for the demo.

## Prepare a free college demo deployment

The app is prepared for a **manual**, user-owned deployment; it has not been pushed or deployed by this project. The Render Blueprint is `render.yaml`. It creates a free Python web service, installs dependencies, starts Uvicorn on Render's port, pins the runtime to Python 3.14.10, and configures `/health` as its health check. The blueprint deliberately does not create Render Postgres.

For a database that persists beyond Render's free database window, use a separate Neon Free PostgreSQL project. Render's Free Postgres currently expires 30 days after creation; after its 14-day recovery grace period, Render deletes its data. Neon Free currently includes 100 compute-hours per project/month, 1 GB Postgres storage per project, and 5 GB public network transfer per project/month; compute scales to zero after 5 minutes idle and can be suspended after quota use. Limits and provider terms can change, so check the provider pages before relying on them for a presentation.

1. **Connect your own GitHub repository.** This workspace currently has no Git repository. Create a repository in your GitHub account, then review and push the project yourself from VS Code or Git. `.env`, the local database, and Python virtual environments are ignored; confirm no secrets or personal files are included before pushing. Render needs access to the repository and branch you select.
2. **Create the Neon database.** In your own Neon account, create a Free project in a region near your Render service. Copy the pooled PostgreSQL connection string for the database and keep it private. Do not commit it or put it in `render.yaml`.
3. **Create the Render Web Service from the Blueprint.** In Render, use **New → Blueprint**, select your repository and branch, and let Render read `render.yaml`. Keep the service on the `free` plan for the college demo. Choose an available Render region near the Neon region if you edit the blueprint.
4. **Set the service environment variables in Render.** Set `DATABASE_URL` to the Neon pooled connection string and `SECRET_KEY` to a new random value (generate one locally with `python -c "import secrets; print(secrets.token_urlsafe(32))"`). The Blueprint marks both as secret manual values and sets `APP_ENV=production`; the app refuses to start if the persistent Postgres URL is missing or SQLite is supplied. Never put either secret in source, screenshots, or chat. Save and deploy from the Render dashboard.
5. **Create the first hosted admin against Neon.** Free Render web services do not provide shell/SSH access, so run the existing interactive provisioner from your own machine against the same Neon database. From the project root in PowerShell, first activate the venv and install `requirements.txt`, then run:

   ```powershell
   $env:APP_ENV = "production"
   $env:DATABASE_URL = python -c "import getpass; print(getpass.getpass('Neon pooled PostgreSQL URL: '))"
   python -m backend.provision_admin --username site-admin
   Remove-Item Env:DATABASE_URL
   Remove-Item Env:APP_ENV
   ```

   The database URL is entered at a hidden prompt and is not included in command history. The admin password is prompted interactively by the provisioner; it is never passed as a command argument. Use the same Neon database URL saved in Render.
6. **Smoke-check and demo.** Open your Render service URL, check `/health` returns `{"status":"healthy"}`, register a regular user, submit a job, and sign in at the Admin page to review it. The model score is only advisory; it neither approves nor rejects a job automatically.

### Free-tier and demo limitations

- Render Free web services spin down after 15 minutes without inbound traffic and take time to wake up. They share 750 free instance-hours per Render workspace per calendar month; if exhausted, free services are suspended until the next month.
- Neon Free may suspend compute when its monthly compute or network quota is exhausted. It is a free demo database, not a backup or availability guarantee; export data you need to keep.
- The Render service filesystem is ephemeral. The deployed app uses Neon for all user/job data; do not rely on a hosted SQLite file or uploaded local files for persistence.
- The student remains responsible for GitHub repository visibility/access, connecting their Render account, creating the Neon project, setting secrets, deploying, and checking provider terms. Do not share deployment credentials.
- This is a cost-free demo configuration, not a production deployment or production-readiness guarantee. See the production hardening limitations above.

Provider documentation: [Render Python version](https://render.com/docs/python-version), [Render Blueprint specification](https://render.com/docs/blueprint-spec), [Render free services](https://render.com/docs/free), [Render shell access](https://render.com/docs/ssh), and [Neon plans and quotas](https://neon.com/docs/introduction/plans).
