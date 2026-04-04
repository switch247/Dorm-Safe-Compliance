# DormSafe Compliance Suite

A production-grade, offline-first dormitory compliance system for housing inspections, organization governance, risk management, and financial logging.

## Quick Start (Docker)

```bash
docker-compose up --build
```

Access the application at **http://localhost:5000**

## Local Development (No Docker)

> `entrypoint.py` is the **production/Docker wrapper** — it generates encryption keys, runs migrations, seeds demo data, then starts gunicorn. For local development, use the steps below instead.

**First-time setup:**
```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

**Initialize the database (run once):**
```bash
python -c "
from backend.app import create_app
from backend.extensions import db
from backend.database.migrations import run_migrations
from backend.database.seed import seed_if_empty
app = create_app()
with app.app_context():
    run_migrations()
    seed_if_empty()
print('Database ready.')
"
```

**Start the server:**
```bash
flask --app backend.wsgi:app run --debug --port 5000
```

Access at **http://localhost:5000**

**Run tests locally:**
```bash
./run_tests.sh --local
```

## Default Credentials

> Login requires **Organization Code** + **Username** + **Password**. The demo organization code is `demo-university`.

| Org Code | Username | Password | Role |
|----------|----------|----------|------|
| demo-university | admin | Admin@12345678 | System Admin |
| demo-university | inspector1 | Admin@12345678 | Inspector |
| demo-university | inspector2 | Admin@12345678 | Inspector |
| demo-university | housingadm | Admin@12345678 | Housing Admin |
| demo-university | clubadmin | Admin@12345678 | Club Admin |
| demo-university | analyst | Admin@12345678 | Risk Analyst |
| demo-university | finance | Admin@12345678 | Finance Officer |
| demo-university | user1 | Admin@12345678 | Standard User |

## Architecture

- **Backend**: Flask + SQLAlchemy + SQLite
- **Frontend**: Jinja2 + HTMX + Tailwind CSS (server-rendered)
- **Auth**: bcrypt + TOTP 2FA + multi-device sessions
- **Security**: RBAC + ABAC with permission simulation
- **Storage**: SQLite (data) + local filesystem (attachments)

## Running Tests

Docker:
```bash
./run_tests.sh
```

Local (no Docker):
```bash
./run_tests.sh --local
```

## Port Mapping

| Service | Host Port | Container Port |
|---------|-----------|----------------|
| DormSafe Web | 5000 | 5000 |

## Environment Variables

All environment variables are defined in `docker-compose.yml`. Configuration flows through `backend/config/settings.py` — application code never accesses `os.environ` directly.

| Variable | Default | Description |
|----------|---------|-------------|
| SECRET_KEY | (set in compose) | Flask secret key |
| DATABASE_PATH | /data/dormsafe.db | SQLite database path |
| ENCRYPTION_KEY_PATH | /data/keys/app.key | AES-256 key file |
| ENABLE_TLS | false | TLS toggle |
| BCRYPT_ROUNDS | 12 | Password hashing rounds |
| LOCKOUT_ATTEMPTS | 5 | Failed login attempts before lockout |
| LOCKOUT_DURATION | 900 | Lockout duration in seconds |
| DEFAULT_PASS_THRESHOLD | 85 | Default inspection pass threshold |
| DEFAULT_REMEDIATION_HOURS | 72 | Default remediation window |
