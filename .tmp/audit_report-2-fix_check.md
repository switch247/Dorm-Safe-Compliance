# Audit Issue Review Results - Audit Report 2

This file documents the review of the latest audit issues from the DormSafe Compliance Suite, based on the current codebase and the findings in audit_report-2.md.

---

## 1. Invoice Duplicate Prevention (Idempotency Key Bypass)
**Status: Not Fixed**
- The code allows posting the same invoice/amount/type multiple times within 24 hours if the client provides different idempotency keys.
- This violates the explicit requirement to prevent duplicate postings for the same invoice window, regardless of idempotency key.
- See: backend/services/finance_service.py:78-80, 91-93, backend/blueprints/finance_bp.py:88, 149

---

## 2. Evidence Metadata Decryption Backward Compatibility
**Status: Not Fixed**
- The decryption path for evidence metadata is not backward-compatible with existing plaintext seeded records.
- Attempting to decrypt legacy/plaintext evidence metadata can cause runtime errors during evidence panel rendering or export.
- No safe decrypt wrapper or migration for old records is present.
- See: backend/database/seed.py:663-669, backend/models/risk.py:92, backend/services/encryption_service.py:43

---

## 3. Test Coverage for Invoice Duplicate Policy
**Status: Not Fixed**
- Tests do not explicitly assert that submitting the same invoice twice with different idempotency keys inside 24h is blocked.
- This allows policy regressions to pass CI undetected.
- See: backend/tests/e2e/test_v2_verification.py:186-236

---

**Summary:**
The most recent audit issues (high and medium severity) remain unresolved in the current codebase. These include invoice duplicate prevention bypass, evidence metadata decryption compatibility, and missing test coverage for invoice duplicate policy.
