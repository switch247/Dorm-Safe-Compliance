# DormSafe Compliance Suite

**Project Type: Fullstack Web Application** — Flask + SQLAlchemy backend with Jinja2 + HTMX server-rendered frontend.

A production-grade, offline-first dormitory compliance system for housing inspections, organization governance, risk management, and financial logging.

## Quick Start (Docker)

```bash
docker-compose up --build
```

Access the application at **http://localhost:5000**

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

## Verifying the Running System

After `docker-compose up --build`, confirm the application is working:

1. **Login check** — Open `http://localhost:5000`. The login page should render with org code, username, and password fields.
2. **Authentication** — Enter org code `demo-university`, username `admin`, password `Admin@12345678`. You should be redirected to the dashboard.
3. **Dashboard** — The dashboard should display navigation links and summary statistics (inspections, open cases).
4. **Finance ledger** — Navigate to Finance → Ledger. The ledger page should render with an empty or seeded entry list.
5. **Risk events** — Navigate to Risk → Events. The events list should render (empty or seeded).
6. **RBAC check** — Log out, log in as `user1` / `Admin@12345678`. Accessing `/admin/users` should return a 403 Forbidden page.

All six steps passing confirms the system is operational.

## Running Tests

```bash
./run_tests.sh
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
