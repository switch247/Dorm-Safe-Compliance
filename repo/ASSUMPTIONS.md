# DormSafe — Assumptions & Design Decisions

## Architecture Decisions

1. **SQLite over PostgreSQL**: The spec requires offline-first with no external dependencies. SQLite provides a single-file database that works without a server process. WAL mode is enabled for concurrent read access.

2. **No Flask-Login**: The requirement for multi-device session management with manual revocation necessitates a custom `UserSession` table rather than Flask-Login's default single-session model.

3. **No Alembic**: SQLite's limited `ALTER TABLE` support makes Alembic awkward. A simple versioned migration runner provides reliable schema evolution.

4. **Tailwind via CDN script**: For offline use, the Tailwind standalone JS is bundled in `/static/js/`. This allows utility-class styling without a build step.

5. **ABAC via database rules**: AttributeRule records allow scope restrictions (e.g., "only own department") to be stored as data rather than hardcoded, enabling the Permission Simulation UI to introspect them.

## Security Assumptions

1. **TOTP secret encryption**: Uses Fernet (AES-128-CBC) via the `cryptography` library. The key is stored on the local filesystem. In a production deployment, this should be backed by a hardware security module.

2. **Session tokens**: Generated using `secrets.token_urlsafe(48)`, stored as httponly cookies. No JWT — all session validation is server-side.

3. **Password complexity**: Minimum 12 characters with upper, lower, number, and symbol. This exceeds most compliance frameworks.

4. **Account lockout**: 15-minute lockout after 5 failed attempts. Admin-only manual unlock (no email/SMS recovery since the system is offline).

## Business Logic Assumptions

1. **Inspection scoring**: Score = sum(item_weight * item_score) where item_score is 0, 0.5, or 1.0. Weights must sum to exactly 100.

2. **Remediation window**: Calculated from `inspection_finalized_at + remediation_window_hours`. Default 72 hours, configurable per template.

3. **Case status transitions**: Strictly enforced: New → Under Review → Action Required → Closed. No backwards transitions. Every change creates an immutable CaseHistory record.

4. **Finance ledger**: All entries are logging-only (no real payment processing). Duplicate detection uses a composite key of (tenant_id, invoice_number, amount, type) within a 24-hour window.

5. **Evidence management**: Files are stored on the local filesystem. The database stores metadata only. Evidence is never physically deleted — only soft-archived via `is_archived` flag.

6. **Conflict detection**: If two inspectors start inspecting the same room within 1 hour, the system shows a 409 conflict modal to the second inspector.

## External Service Mocking

Per the specification, no real external services are integrated:

- **Payment processing**: Stubbed via internal finance ledger (no Stripe/PayPal)
- **Email/SMS**: Not implemented (offline system — admin-only password resets)
- **PDF generation**: Uses ReportLab library locally (no cloud PDF services)
- **QR codes**: Generated locally using the `qrcode` library (no external APIs)

## Multi-Tenancy

- Tenant isolation is enforced at three levels: middleware (auto-filter), model queries (tenant_query helper), and database constraints (foreign keys)
- Cross-tenant data access is architecturally impossible through normal application paths
- The `tenant_id` column is required (NOT NULL) on all tenant-scoped models
