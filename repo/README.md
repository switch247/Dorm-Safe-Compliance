# DormSafe Compliance Suite

A production-grade, offline-first dormitory compliance system for housing inspections, organization governance, risk management, and financial logging.

## Quick Start

```bash
docker-compose up --build
```

Access the application at **http://localhost:5000**

## Default Credentials

| Username | Password | Role |
|----------|----------|------|
| admin | Admin@12345678 | System Admin |
| inspector1 | Admin@12345678 | Inspector |
| clubadmin | Admin@12345678 | Club Admin |
| analyst | Admin@12345678 | Risk Analyst |
| finance | Admin@12345678 | Finance Officer |
| user1 | Admin@12345678 | Standard User |

## Architecture

- **Backend**: Flask + SQLAlchemy + SQLite
- **Frontend**: Jinja2 + HTMX + Tailwind CSS (server-rendered)
- **Auth**: bcrypt + TOTP 2FA + multi-device sessions
- **Security**: RBAC + ABAC with permission simulation
- **Storage**: SQLite (data) + local filesystem (attachments)

## Running Tests

```bash
docker-compose exec dormsafe bash /app/run_tests.sh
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
