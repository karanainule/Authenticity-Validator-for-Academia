# DegreeGuard

**Academic Certificate Verification System**

DegreeGuard compares a certificate number, student name and issuing institution with a registry. People can enter details manually or review suggestions extracted from an image. A successful check confirms a registry match. It cannot prove that an uploaded document is genuine.

## Problem and project background

Academic records can be difficult to check when institutions keep separate registers or issue identical certificate numbers. DegreeGuard identifies each issuer by ID and lets a reviewer distinguish institutions with the same name by their codes.

This final-year BE Information Technology group project at JSPM's Jayawantrao Sawant College of Engineering, Hadapsar, Savitribai Phule Pune University, addresses **Smart India Hackathon 2025** problem **25029**, [Authenticity Validator for Academia](https://github.com/user-attachments/assets/d05b300d-0a04-4153-a89b-f33aaf85a1f5), Government of Jharkhand.

## Features and access

| Role | Access |
|---|---|
| USER | Register, check a certificate, correct OCR suggestions and search personal history |
| ADMIN | Add and approve institutions, manage and revoke certificates, view all history and dashboard totals |

Registration always creates a USER. FastAPI checks the signed token, active account and current database role for protected requests. Existing `admin` and `verifier` roles map to ADMIN and USER. Other roles require review.

An administrator adds institutions in **Manage Certificates → Add Certificate**. New issuers start unapproved. Review the issuer and select **Approve institution**. The verification dropdown and final lookup both require `is_verified=true` and `is_blacklisted=false`. An administrator can withdraw approval.

## Verification

**Manual** — Enter the certificate number and full name, select **Institution Name (Code)** and click **Verify Certificate**.

**Image** — Upload a JPG, JPEG or PNG (10 MiB by default, up to 20 megapixels). Pillow checks and prepares the image. Tesseract reads English text and regular expressions look for field labels. Review and correct all fields. Ambiguous institution names require a manual selection. Extraction alone saves no history or permanent file. If extraction fails, use manual entry.

Both paths submit the confirmed fields to the same Python function. It trims and uppercases the number, then looks up the pair `(institution_id, certificate_number)`. Names must match after ignoring case and extra whitespace.

| Result | Meaning |
|---|---|
| RECORD_NOT_FOUND | No matching number at this issuer. Check the input or contact the issuer. |
| REVOKED | The issuer's record is revoked. This takes precedence over the name check. |
| DETAILS_MISMATCH | The submitted name differs. The registered name stays private. |
| VERIFIED | The active record matches the submitted details. |

Missing inputs, unavailable issuers, ambiguous records, unknown statuses and failed integrity checks return errors. A stored metadata hash covers number, student name, roll number and passing year. It cannot authenticate an image.

## Architecture and technology

```mermaid
flowchart LR
    UI["React · JavaScript · Tailwind · Vite"] -->|Axios / JSON or FormData| API["FastAPI · Python"]
    API -->|Image only| OCR["Pillow + Tesseract"]
    OCR -->|Editable fields| UI
    API -->|Confirmed fields| Service["Verification service"]
    Service -->|SQLAlchemy| DB[("SQLite locally / PostgreSQL when hosted")]
    API -->|Accounts and registry| DB
```

### Data model

```mermaid
erDiagram
    USER o|--o{ VERIFICATION_REQUEST : submits
    INSTITUTION ||--o{ CERTIFICATE : issues
    CERTIFICATE o|--o{ VERIFICATION_REQUEST : matches
    USER {
        string id PK
        string email UK
        string role
    }
    INSTITUTION {
        string id PK
        string name
        string code UK
        boolean is_verified
        boolean is_blacklisted
    }
    CERTIFICATE {
        string id PK
        string institution_id FK
        string certificate_number
        string student_name
        string status
    }
    VERIFICATION_REQUEST {
        string id PK
        string requester_id FK
        string matched_certificate_id FK
        string institution_name
        string purpose
        string verification_status
        datetime created_at
    }
```

The diagram shows the four core entities and selected fields. The database enforces uniqueness on the institution and certificate number together. Each completed check saves the submitted details, issuer name, requester, result, time and matching certificate ID when available. Later edits and revocations leave earlier outcomes intact.

History exposes `method` as `MANUAL` or `OCR`. The required legacy `purpose` column stores this client-reported label, which has no influence on the decision. Older entries can have a null method and retain their original results. History without a requester ID is visible only to administrators.

The supporting `audit_log` table records logins and institution creation. Existing `alerts` and `blacklist` tables remain untouched and have no active models. Institution eligibility uses the flags on `institutions`. Startup creates missing mapped tables and does not migrate existing schemas.

## Repository layout

```text
backend/
  main.py          FastAPI entry point
  app/             Settings, database, authentication and local setup commands
    routers/       HTTP endpoints
    services/      Certificate helpers, OCR and verification
  tests/           Regression tests
  requirements.txt
frontend/
  src/             Pages, components, session context and Axios client
  public/          Browser icon
  package.json     npm scripts and dependencies
  vercel.json      React Router fallback
```

## Local setup

Use Python 3.11, Node.js 22.12+ with npm, and Tesseract with English data. Start in the repository root. Copy environment templates only on a fresh checkout. Keep local settings private.

### Windows PowerShell

Install Tesseract and add it to PATH or set `TESSERACT_CMD` in `backend/.env` to the executable path.

```powershell
Set-Location backend
$env:DEGREEGUARD_ENV = "development"
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### Linux

On Debian or Ubuntu, install the Python 3.11 virtual environment package if needed.

```bash
sudo apt install tesseract-ocr tesseract-ocr-eng
cd backend
export DEGREEGUARD_ENV=development
python3.11 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
test -e .env || cp .env.example .env
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend on either platform

In a second terminal at the repository root, run the following commands. The local API URL is the development default.

```sh
cd frontend
npm ci
npm run dev
```

Open [DegreeGuard](http://localhost:5173) or the [local API docs](http://127.0.0.1:8000/api/docs).

### Local accounts

After the first backend startup, use a development terminal in `backend` with the virtual environment active.

- Run `python -m app.create_admin` to create an administrator privately. The command prompts for account details.
- Optionally run `python -m app.seed` on a fresh local database for synthetic institutions, certificates and two demo accounts. Choose a local demo password at the prompt. Account emails are listed in `app/seed.py`.
- For a sample match, select **Pune Institute of Computer Technology (PICT001)** and enter `PICT/2023/B.TECH/067` and `Ankit Joshi`.

## API

All paths include the `/api` prefix. Protected requests use a bearer token.

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/health` | Public | API availability |
| POST | `/auth/register` | Public | Create USER and session |
| POST | `/auth/login` | Public | Sign in |
| GET | `/auth/me` | Signed in | Restore profile |
| GET | `/verify/institutions` | Signed in | Eligible IDs, names and codes |
| POST | `/verify/upload` | USER | Extract suggestions from multipart field `document` |
| POST | `/verify/quick` | USER | Check number, name and institution ID |
| GET | `/verify/` | Signed in | Search personal or administrator history |
| GET | `/verify/{id}` | Owner or ADMIN | Read one history entry |
| GET | `/institutions/` | ADMIN | List issuers |
| POST | `/institutions/` | ADMIN | Add issuer |
| PATCH | `/institutions/{id}/status` | ADMIN | Change approval or blacklist flags |
| GET | `/certificates/` | ADMIN | Search certificates |
| POST | `/certificates/` | ADMIN | Register a certificate |
| GET | `/certificates/{id}` | ADMIN | View details |
| PUT | `/certificates/{id}` | ADMIN | Edit an active certificate |
| PATCH | `/certificates/{id}/revoke` | ADMIN | Revoke a certificate |
| GET | `/dashboard/stats` | ADMIN | Registry and result counts |

**Compatibility.** Older clients using alerts, the separate blacklist, audit browsing, bulk import, QR generation or single-institution lookup must be updated. Use the institution list for issuer details and register certificates individually. No public endpoint replaces the retired audit or alert APIs.

## Configuration

| Variable | Use |
|---|---|
| `VITE_API_URL` | Public frontend build setting. Development defaults to `http://127.0.0.1:8000/api`. Builds require an explicit non-local HTTPS API ending in `/api`. |
| `DEGREEGUARD_ENV` | Set before starting Python. Defaults to `production` on Render and `development` elsewhere. Production ignores local dotenv files. |
| `DATABASE_URL` | Required in production. Use the existing SQLAlchemy-compatible PostgreSQL URL. Development always uses `backend/data/development.db`. |
| `SECRET_KEY` | Private signing secret. Required in production. Without a local key, restarting the backend invalidates development sessions. |
| `FRONTEND_URL` | Allowed browser origin. Production requires an HTTPS origin without a path. Local default is `http://localhost:5173`. |
| `ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT defaults are HS256 and 10,080 minutes (seven days). Use a positive expiry. |
| `TESSERACT_CMD` | Executable path if `tesseract` is unavailable on PATH. English trained data is required. |
| `MAX_FILE_SIZE` | Backend limit in bytes, default 10,485,760. Keep aligned with the frontend limit. |
| `HOST`, `PORT` | Used by `python main.py`. For Uvicorn CLI use explicit host and port arguments. |

Passwords are hashed with bcrypt. React stores the JWT in local storage and calls `/auth/me` on refresh. Logout removes the browser token. A previously copied token may still work until expiration or account deactivation.

## Tests

In the activated backend environment run `python -m unittest discover -s tests -v`. Tests use isolated SQLite databases and synthetic data. The real OCR test skips if the executable is missing. Verify `tesseract --version` and check for `eng` in `tesseract --list-langs`.

In `frontend`, run `npm run lint` and `npm run build`. For a build-only check, set `VITE_API_URL` to `https://api.example.invalid/api` in the test shell using `$env:VITE_API_URL` in PowerShell or `export VITE_API_URL` on Linux. The reserved test address cannot serve a running application.

## Deployment architecture and checks

The browser loads the static React app from Vercel and calls FastAPI on Render. Only the backend connects to PostgreSQL and runs Tesseract.

- **Vercel** — Confirm project root `frontend`, install `npm ci`, build `npm run build` and output `dist`. Set the public API URL before building. Never put secrets in [Vite client variables](https://vite.dev/guide/env-and-mode). The [SPA rewrite](https://vercel.com/docs/frameworks/frontend/vite) in `frontend/vercel.json` lets React Router handle direct links and refreshes.
- **Render** — Select the [Docker runtime](https://render.com/docs/docker) with root directory `backend`, Dockerfile path `./Dockerfile` and build context `.`. Leave Docker Command empty. The image checks Tesseract and English data during the build and starts Uvicorn as a non-root user on `$PORT` (default 8000). Use `/api/health` for the health check.
- **Before release** — Confirm production mode, `DATABASE_URL` for PostgreSQL, a stable private `SECRET_KEY` and the exact HTTPS Vercel origin in `FRONTEND_URL`. Leave `TESSERACT_CMD` unset or use `/usr/bin/tesseract`. Check database access, sign-in and a synthetic OCR upload separately from the health check.

To try Docker locally, run these commands from the repository root. The container uses disposable SQLite storage and requires no production credentials.

```sh
docker build -t degreeguard-api ./backend
docker run --rm -p 127.0.0.1:8000:8000 degreeguard-api
```

## Limitations and future work

Coverage depends on the records supplied by approved institutions. Different spellings can produce a mismatch. Printed English, labelled images work best. Handwriting, unusual layouts and poor scans require manual review. PDF extraction is unsupported. Possible extensions include additional language packs and a separate institution management screen.
