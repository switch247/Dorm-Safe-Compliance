# Audit Issue Review Results

This file documents the review of previously reported issues from the DormSafe Compliance Suite audit, based on the current codebase.

---

## 1. Evidence Attachment Metadata Encryption
**Status: Fixed**
- All sensitive metadata fields (`file_name`, `file_path`, `content_type`, `sha256_hash`) are now encrypted at rest in `backend/models/risk.py` and `backend/services/risk_service.py`.
- Decryption properties are provided for each field.
- No plaintext leakage for these fields.

---

## 2. Session Revocation Endpoint Tenant Check
**Status: Fixed**
- The session revocation endpoint in `backend/blueprints/admin_bp.py` now performs a tenant-scoped query by joining `UserSession` to `User` and filtering by `User.tenant_id == g.tenant_id`.
- The response is indistinguishable for not found, wrong tenant, already revoked, or success, preventing cross-tenant session ID oracle risk.

---

## 3. Finance Deduplication Key Logic
**Status: Fixed**
- Deduplication now uses a reference key based on `tenant_id`, `invoice_number`, `amount`, and `entry_type` within a 24-hour window, as seen in `backend/services/finance_service.py`.
- The deduplication hash includes a calendar-day bucket, and a time-window query checks for duplicates across day boundaries.
- This addresses the previous false-positive risk for same-minute manual entries.

---

## 4. Rollcall Reason Code Validation
**Status: Fixed**
- The rollcall submit logic in `backend/blueprints/rollcall_bp.py` builds a set of valid reason codes for the tenant and validates submitted codes against this set.
- Invalid codes are rejected, logged, and not persisted.

---

**Summary:**
All previously reported high and medium-severity issues have been addressed and are now fixed in the current codebase.
