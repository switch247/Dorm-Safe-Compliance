# DormSafe — Ambiguities & Clarifying Questions

Below are concise questions derived from the implementation prompt that need answers before development. Each item includes why it matters, my current understanding, and a suggested decision or solution.

**Scope & Roles**
1) Question: Tenant model — is multi-tenant support strictly isolated by DB file per tenant or schema/tenant_id in single DB?
   Context: Affects backup/restore, migrations, and tenant isolation enforcement.
   My understanding: Tenant isolation must be strict; both approaches possible.
   Suggested solution: Decide between per-tenant SQLite file vs single DB with `tenant_id` enforced by DB constraints and RBAC.

2) Question: Role assignment semantics — can a user hold multiple roles concurrently and switch contexts in-app?
   Context: Impacts UI (role switch), permission checks, and audit trails.
   My understanding: Roles should be many-to-many; switching allowed but must be auditable.
   Suggested solution: Confirm many-to-many role-user mapping and whether role-switch UI is required.

3) Question: Super-admin / system tenant — is there a global admin that can operate across tenants?
   Context: Needed for seed/demo data, migrations, and emergency recovery.
   My understanding: Likely required for operators.
   Suggested solution: Define a `system` role with cross-tenant visibility and explicit constraints.

**Auth, Encryption & Sessions**
4) Question: AES key management — where is the app key stored and how is rotation performed?
   Context: Impacts install script, backup encryption, and recovery.
   My understanding: App key is local file; rotation/backup undefined.
   Suggested solution: Specify local key file path, import/export format, and rotation steps (CLI-assisted key rotation).

5) Question: TOTP UX — require QR provisioning + recovery codes, or admin-only recovery with forced reset?
   Context: Affects enrollment flows and offline usability.
   My understanding: Offline-only TOTP with admin recovery is acceptable.
   Suggested solution: Confirm whether QR + recovery codes are required for MFA enrollment.

6) Question: Session lifetimes and revocation semantics — absolute timeout, idle timeout, and revocation immediate effect?
   Context: Security and UX tradeoff; required for tests.
   My understanding: Example timeouts present (30m idle, 12h absolute) but not mandated.
   Suggested solution: Confirm defaults and whether revocation invalidates existing tokens immediately.

**RBAC & ABAC**
7) Question: ABAC attributes — which attributes must be supported initially (tenant, department, ownership, club membership)?
   Context: Necessary table fields, policy engine requirements, and UI for permission simulation.
   My understanding: Tenant, department, and ownership are mandatory; others optional.
   Suggested solution: List initial attribute set and sample policies for critical actions.

8) Question: Permission granularity — list of must-have permission names and whether field-level permissions required for MVP.
   Context: Impacts API checks and permission simulation UI.
   My understanding: Action-level permissions required; sensitive fields may need explicit permissions.
   Suggested solution: Provide canonical permission list for Phase 1.

**Data Model & Immutability**
9) Question: Immutable objects — which records are immutable (ledger, case history, published template versions)? Any allowed edits (soft metadata)?
   Context: Schema design (append-only tables), migration complexity, and tests.
   My understanding: Ledger and CaseHistory are immutable; templates immutable after publish.
   Suggested solution: Confirm immutable set and allowed correction mechanisms (reversal entries, new versions).

10) Question: Template item weight enforcement — when and where to validate (client, server, migration)?
    Context: Prevent publishing invalid templates.
    My understanding: Server must enforce weight=100 before publish.
    Suggested solution: Confirm server-side validation and whether UI should show cumulative weight dynamically.

**Inspections, Remediation & Reinspection**
11) Question: Reinspection behavior — should pre-fill include only failed items, and should score/weights be recalculated against same template version?
    Context: Traceability and fairness requirements.
    My understanding: Only failed items pre-filled; reuse same template version.
    Suggested solution: Confirm and require original-inspection reference on reinspection.

12) Question: Auto-remediation window — is default 72 hours global or per-template/per-tenant override supported?
    Context: UI, scheduling jobs, and overdue highlighting.
    My understanding: Default 72 hours with admin override likely needed.
    Suggested solution: Confirm default and whether remediation window is configurable per template/tenant.

13) Question: Conflict detection thresholds — e.g., two inspectors editing same room within 1 hour triggers modal — is 1 hour fixed?
    Context: HTMX conflict UX and server-side detection rules.
    My understanding: Prompt mentions 1 hour as example.
    Suggested solution: Confirm threshold and whether it is configurable per-tenant.

**Offline-first, Sync & Attachments**
14) Question: Attachment policy during offline capture — camera-only enforcement, compression, max sizes, and types enforced client-side or server-side?
    Context: UX, storage requirements, and validation rules.
    My understanding: Camera-only preferred; example sizes given (10MB/100MB).
    Suggested solution: Confirm required camera-only enforcement and final max sizes.

15) Question: Offline coupon semantics — redeem-on-sync vs reserve-on-booking vs provisional local redemption?
    Context: Prevent double-redemption; reconcile on reconnect.
    My understanding: Provisional local redemptions with server reconciliation suggested.
    Suggested solution: Choose one approach and define fingerprint/nonce scheme for deduplication.

16) Question: File upload reliability — chunking, checksums, retry policy, and server-side deduplication approach?
    Context: Large files, flaky networks.
    My understanding: Chunked upload + checksum recommended.
    Suggested solution: Confirm chunk size, hashing algorithm (SHA256), and retry/backoff strategy.

**Risk, Cases & Evidence**
17) Question: Evidence lifecycle — soft-archive vs permanent retention; evidence NEVER deleted per prompt but soft-archive allowed — confirm retention exceptions.
    Context: Legal and storage policy.
    My understanding: Evidence is never deleted, only soft-archived; retention rules may override for attachments.
    Suggested solution: Clarify whether any attachments may be purged and under what authority.

18) Question: Case status transitions — are the allowed transitions strictly New→Under Review→Action Required→Closed, or are additional intermediate statuses allowed?
    Context: Workflow engine and CaseHistory immutability.
    My understanding: Only listed statuses allowed unless explicitly permitted.
    Suggested solution: Confirm allowed transitions and whether admins can add custom statuses.

**Finance & Ledger**
19) Question: Duplicate-prevention unique key — confirm exact duplicate key fields and 24-hour window behavior.
    Context: Ledger idempotency rules.
    My understanding: Unique key = (tenant_id + invoice_number + amount + type) within 24h.
    Suggested solution: Confirm fields and whether other metadata (currency, reference) included.

20) Question: Refunds handling — must be reversal entries; are automatic reversals allowed or admin-only?
    Context: Accounting rules and UI.
    My understanding: Reversals must be created rather than overwrite.
    Suggested solution: Decide whether automated reversal via UI/API is permitted and record required audit reason.

**CSV Import & Import Jobs**
21) Question: CSV preview and validation behavior — reject whole file on errors or allow per-row errors with selective commit?
    Context: Import UX and data integrity.
    My understanding: Preview before commit with row-level errors; no silent partial failures.
    Suggested solution: Confirm whether partial commit (commit valid rows) is allowed and how to present row errors.

22) Question: CSV field mapping — should imports support header mapping, saved import templates, and per-tenant mappings?
    Context: Repeated imports convenience.
    My understanding: Mapping templates useful.
    Suggested solution: Confirm support for header mapping and saved templates.

**Backups, Retention & Restore**
23) Question: Backup artifact contents — DB dump only, DB + attachments archive, or filesystem snapshot?
    Context: Restore complexity and encryption needs.
    My understanding: Nightly local backups with attachments included preferred.
    Suggested solution: Define backup artifact format, encryption, retention policy (30 days), and restore UX.

24) Question: Retention overrides — per-tenant override capabilities and legal retention exceptions for finance (7 years)
    Context: Compliance and purge jobs.
    My understanding: Finance must be retained 7 years; other attachments default 365 days.
    Suggested solution: Confirm retention defaults and per-tenant override policy.

**Testing & Acceptance**
25) Question: Which acceptance tests must be automated for Phase 1 vs later phases (list mandatory end-to-end flows)?
    Context: Test scope, CI, and demo readiness.
    My understanding: Authentication, tenant isolation, permission enforcement, inspection->remediation flow, offline sync, and ledger duplicate prevention required.
    Suggested solution: Confirm minimal automated acceptance list for Phase 1.

**Deployment & Ops**
26) Question: Supported OS and distribution form for on-prem installs — single executable, Python virtualenv, or container image?
    Context: Installer and operational runbooks.
    My understanding: Offline-first suggests an all-in-one package; clarify supported platforms.
    Suggested solution: Choose supported OS list (Linux primary, Windows optional) and distribution strategy (container vs installer).

27) Question: Admin network controls — allowlist format and management UX (CIDR, single IPs, import/export)?
    Context: Security hardening and admin features.
    My understanding: CIDR + single IPs acceptable.
    Suggested solution: Confirm UI needs and storage format.

**Reporting & Analytics**
28) Question: Reporting windowing rules — 4-week moving averages vs calendar-month aggregates; expected export formats and password-protected ZIP requirement optional?
    Context: SQL design and UI options.
    My understanding: 4-week moving average required; password-protected ZIP optional.
    Suggested solution: Confirm required reports and export security features.

**Miscellaneous & Deliverables**
29) Question: ASSUMPTIONS.md coverage — which unresolved items must be recorded there vs decided now?
    Context: Traceability and acceptance.
    My understanding: All security and operational decisions should be explicit in ASSUMPTIONS.md.
    Suggested solution: Define checklist of items that must be captured in ASSUMPTIONS.md.

30) Question: Demo data & seed scripts — required sample tenants, roles, and volume (small dataset)?
    Context: Demos and QA.
    My understanding: Provide minimal demo data to exercise all flows.
    Suggested solution: Confirm sample data shapes and numbers.

---

If you want, I can (a) trim or prioritize this list for Phase 1, (b) convert each question into an issue/PR checklist, or (c) add example JSON schemas for ambiguous fields. Which would you prefer next?
