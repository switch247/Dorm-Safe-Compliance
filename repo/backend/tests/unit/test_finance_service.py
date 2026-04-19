"""Unit tests for finance service: ledger posting, dedup, reversals, invoices."""
import pytest
from datetime import date, timedelta

from flask import g

from backend.services.finance_service import (
    _build_reference_key,
    _compute_dedup_hash,
    post_ledger_entry,
    reverse_entry,
    validate_totals,
    list_ledger_entries,
    get_ledger_entry,
    create_invoice,
    get_invoice,
    get_invoice_by_number,
    list_invoices,
)


class TestReferenceKey:
    def test_format(self):
        key = _build_reference_key('INV-001', 100.0, 'charge')
        assert key == 'INV-001|100.00|charge'

    def test_decimal_formatting(self):
        key = _build_reference_key('INV-002', 50.5, 'payment')
        assert '50.50' in key

    def test_entry_type_included(self):
        key = _build_reference_key('INV-003', 200.0, 'reversal')
        assert 'reversal' in key


class TestDedupHash:
    def test_deterministic(self, app, tenant):
        with app.test_request_context('/'):
            h1 = _compute_dedup_hash(tenant.id, 'key-1', 100.0)
            h2 = _compute_dedup_hash(tenant.id, 'key-1', 100.0)
            assert h1 == h2

    def test_different_reference_keys_differ(self, app, tenant):
        with app.test_request_context('/'):
            h1 = _compute_dedup_hash(tenant.id, 'key-1', 100.0)
            h2 = _compute_dedup_hash(tenant.id, 'key-2', 100.0)
            assert h1 != h2

    def test_different_tenants_differ(self, app, tenant):
        with app.test_request_context('/'):
            h1 = _compute_dedup_hash(tenant.id, 'key-1', 100.0)
            h2 = _compute_dedup_hash('other-tenant-id', 'key-1', 100.0)
            assert h1 != h2

    def test_returns_64_char_hex(self, app, tenant):
        with app.test_request_context('/'):
            h = _compute_dedup_hash(tenant.id, 'key-1', 100.0)
            assert len(h) == 64
            assert all(c in '0123456789abcdef' for c in h)


class TestPostLedgerEntry:
    def test_post_basic_charge(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            entry, error, dup = post_ledger_entry(
                entry_type='charge', amount=250.0,
                posted_by=admin_user.id, description='Test charge',
            )
            assert entry is not None
            assert error is None
            assert dup is None
            assert entry.entry_type == 'charge'
            assert entry.amount == 250.0
            assert entry.tenant_id == tenant.id

    def test_post_payment_entry(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            entry, error, _ = post_ledger_entry(
                'payment', -500.0, admin_user.id,
                description='Payment received',
                receipt_method='card',
            )
            assert entry is not None
            assert entry.entry_type == 'payment'
            assert entry.receipt_method == 'card'

    def test_duplicate_reference_key_blocked(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            ref = 'test-ref-unique-001'
            post_ledger_entry('charge', 100.0, admin_user.id, reference_key=ref)
            entry2, error, dup = post_ledger_entry(
                'charge', 100.0, admin_user.id, reference_key=ref
            )
            assert entry2 is None
            assert error is not None
            assert dup is not None

    def test_idempotency_key_replay_returns_original(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            idem_key = 'idem-test-abc-123'
            entry1, _, _ = post_ledger_entry(
                'charge', 75.0, admin_user.id, idempotency_key=idem_key
            )
            entry2, error, dup = post_ledger_entry(
                'charge', 75.0, admin_user.id, idempotency_key=idem_key
            )
            assert entry2 is None
            assert dup is not None
            assert dup.id == entry1.id

    def test_negative_amount_on_charge_flagged_abnormal(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            entry, error, _ = post_ledger_entry(
                'charge', -50.0, admin_user.id,
                reference_key='neg-charge-ref-001',
            )
            assert entry is not None
            assert entry.is_abnormal is True
            assert 'Negative' in entry.abnormal_reason

    def test_backdated_entry_flagged_abnormal(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            old_date = date.today() - timedelta(days=2)
            entry, error, _ = post_ledger_entry(
                'charge', 100.0, admin_user.id,
                effective_date=old_date,
                reference_key='backdated-ref-001',
            )
            assert entry is not None
            assert entry.is_abnormal is True
            assert 'Backdated' in entry.abnormal_reason

    def test_normal_entry_not_flagged_abnormal(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            entry, _, _ = post_ledger_entry(
                'charge', 100.0, admin_user.id,
                reference_key='normal-ref-001',
            )
            assert entry is not None
            assert entry.is_abnormal is False

    def test_invoice_duplicate_policy_blocked(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            inv, _ = create_invoice('INV-DUP-TEST-001', 500.0, date.today(), admin_user.id)
            e1, _, _ = post_ledger_entry(
                'charge', 500.0, admin_user.id,
                invoice_number=inv.invoice_number,
                reference_key='inv-charge-001',
            )
            assert e1 is not None
            # Same invoice/amount/type within 24h must be blocked
            e2, error, dup = post_ledger_entry(
                'charge', 500.0, admin_user.id,
                invoice_number=inv.invoice_number,
                reference_key='inv-charge-002',
            )
            assert e2 is None
            assert 'Duplicate' in error

    def test_manual_entry_without_key_always_posts(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            # Manual entries (no ref key, no invoice) get UUID ref — never deduped
            e1, _, _ = post_ledger_entry('charge', 50.0, admin_user.id)
            e2, _, _ = post_ledger_entry('charge', 50.0, admin_user.id)
            assert e1 is not None
            assert e2 is not None
            assert e1.id != e2.id


class TestReverseEntry:
    def test_reversal_creates_negative_entry(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.current_user = admin_user
            orig, _, _ = post_ledger_entry(
                'charge', 200.0, admin_user.id, reference_key='rev-orig-001'
            )
            reversal, error = reverse_entry(orig.id, admin_user.id, 'Test reversal')
            assert reversal is not None
            assert error is None
            assert reversal.amount == -200.0
            assert reversal.entry_type == 'reversal'

    def test_reversal_is_linked_to_original(self, app, tenant, admin_user):
        from backend.models.finance import LedgerLink
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.current_user = admin_user
            orig, _, _ = post_ledger_entry(
                'charge', 300.0, admin_user.id, reference_key='rev-link-001'
            )
            reversal, _ = reverse_entry(orig.id, admin_user.id)
            link = LedgerLink.query.filter_by(
                entry_id=orig.id, linked_entry_id=reversal.id, link_type='reversal'
            ).first()
            assert link is not None

    def test_double_reversal_blocked(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.current_user = admin_user
            orig, _, _ = post_ledger_entry(
                'charge', 150.0, admin_user.id, reference_key='double-rev-001'
            )
            reverse_entry(orig.id, admin_user.id)
            reversal2, error = reverse_entry(orig.id, admin_user.id)
            assert reversal2 is None
            assert 'already been reversed' in error

    def test_reverse_nonexistent_entry(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.current_user = admin_user
            result, error = reverse_entry('nonexistent-entry-id', admin_user.id)
            assert result is None
            assert 'not found' in error.lower()


class TestValidateTotals:
    def test_balanced_invoice(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.current_user = admin_user
            inv, _ = create_invoice('INV-BAL-001', 300.0, date.today(), admin_user.id)
            post_ledger_entry(
                'charge', 300.0, admin_user.id,
                invoice_id=inv.id, reference_key='charge-bal-1',
            )
            post_ledger_entry(
                'payment', -300.0, admin_user.id,
                invoice_id=inv.id, reference_key='pay-bal-1',
            )
            totals = validate_totals(inv.id)
            assert totals['charges'] == 300.0
            assert abs(totals['payments']) == 300.0
            assert totals['is_balanced'] is True

    def test_unbalanced_invoice(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.current_user = admin_user
            inv, _ = create_invoice('INV-UNBAL-001', 300.0, date.today(), admin_user.id)
            post_ledger_entry(
                'charge', 300.0, admin_user.id,
                invoice_id=inv.id, reference_key='charge-unbal-1',
            )
            totals = validate_totals(inv.id)
            assert totals['is_balanced'] is False
            assert totals['net_balance'] > 0

    def test_empty_invoice_is_balanced(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            inv, _ = create_invoice('INV-EMPTY-001', 100.0, date.today(), admin_user.id)
            totals = validate_totals(inv.id)
            assert totals['entry_count'] == 0
            assert totals['is_balanced'] is True

    def test_reversal_reduces_net_balance(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.current_user = admin_user
            inv, _ = create_invoice('INV-REV-BAL-001', 400.0, date.today(), admin_user.id)
            entry, _, _ = post_ledger_entry(
                'charge', 400.0, admin_user.id,
                invoice_id=inv.id, reference_key='charge-rev-bal-1',
            )
            reverse_entry(entry.id, admin_user.id)
            totals = validate_totals(inv.id)
            assert totals['reversals'] > 0
            assert totals['is_balanced'] is True


class TestInvoiceManagement:
    def test_create_invoice(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            inv, error = create_invoice(
                'INV-CREATE-001', 1000.0, date.today(), admin_user.id,
                description='Test invoice',
            )
            assert inv is not None
            assert error is None
            assert inv.invoice_number == 'INV-CREATE-001'
            assert inv.status == 'pending'
            assert inv.tenant_id == tenant.id

    def test_create_invoice_with_due_date(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            due = date.today() + timedelta(days=30)
            inv, _ = create_invoice(
                'INV-DUE-001', 500.0, date.today(), admin_user.id, due_date=due
            )
            assert inv is not None
            assert inv.due_date == due

    def test_duplicate_invoice_number_rejected(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            create_invoice('INV-DUP-NUM', 500.0, date.today(), admin_user.id)
            inv2, error = create_invoice('INV-DUP-NUM', 500.0, date.today(), admin_user.id)
            assert inv2 is None
            assert 'already exists' in error

    def test_get_invoice_by_id(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            inv, _ = create_invoice('INV-GET-ID-001', 200.0, date.today(), admin_user.id)
            fetched = get_invoice(inv.id)
            assert fetched is not None
            assert fetched.id == inv.id

    def test_get_invoice_by_number(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            create_invoice('INV-GET-NUM-001', 750.0, date.today(), admin_user.id)
            inv = get_invoice_by_number('INV-GET-NUM-001')
            assert inv is not None
            assert inv.invoice_number == 'INV-GET-NUM-001'

    def test_get_nonexistent_invoice_returns_none(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            result = get_invoice('nonexistent-invoice-id')
            assert result is None

    def test_list_invoices_filter_by_status(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            create_invoice('INV-LST-001', 100.0, date.today(), admin_user.id)
            page = list_invoices(status='pending')
            assert page.total >= 1

    def test_list_invoices_search(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            create_invoice(
                'INV-SEARCH-UNIQUE-001', 100.0, date.today(), admin_user.id,
                description='UniqueSearchDesc987',
            )
            page = list_invoices(search='UniqueSearchDesc987')
            assert page.total >= 1

    def test_list_ledger_entries_filter_by_type(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            post_ledger_entry('charge', 100.0, admin_user.id, reference_key='list-charge-001')
            page = list_ledger_entries(entry_type='charge')
            assert page.total >= 1

    def test_get_ledger_entry_by_id(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            entry, _, _ = post_ledger_entry(
                'charge', 999.0, admin_user.id, reference_key='get-entry-001'
            )
            fetched = get_ledger_entry(entry.id)
            assert fetched is not None
            assert fetched.id == entry.id
            assert fetched.amount == 999.0
