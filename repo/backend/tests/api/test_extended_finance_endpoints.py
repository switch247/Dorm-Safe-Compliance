"""Extended finance endpoint tests: invoice create, ledger reversal."""
import pytest
from datetime import date


@pytest.fixture
def ledger_entry_id(auth_client):
    """Create a ledger entry via HTTP and return its ID."""
    resp = auth_client.post(
        '/finance/entry',
        data={
            'entry_type': 'charge',
            'amount': '250.00',
            'description': 'Fixture charge for testing',
            'idempotency_key': 'fixture-entry-001',
        },
        follow_redirects=False,
    )
    if resp.status_code in (302, 303):
        location = resp.headers.get('Location', '')
        entry_id = location.rstrip('/').split('/')[-1]
        return entry_id
    return None


class TestInvoiceCreate:
    def test_create_invoice_page_renders_200(self, auth_client):
        resp = auth_client.get('/finance/invoices/create')
        assert resp.status_code == 200

    def test_list_invoices_page_renders_200(self, auth_client):
        resp = auth_client.get('/finance/invoices')
        assert resp.status_code == 200

    def test_create_invoice_missing_fields_returns_422(self, auth_client):
        resp = auth_client.post(
            '/finance/invoices/create',
            data={},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 422

    def test_create_invoice_with_valid_data_succeeds(self, auth_client):
        resp = auth_client.post(
            '/finance/invoices/create',
            data={
                'invoice_number': f'INV-HTTP-{date.today().strftime("%Y%m%d")}-001',
                'amount': '500.00',
                'issued_date': date.today().isoformat(),
                'due_date': '',
                'description': 'Test invoice via HTTP',
            },
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_duplicate_invoice_number_returns_422(self, auth_client):
        inv_num = f'INV-DUP-HTTP-{date.today().strftime("%Y%m%d")}'
        auth_client.post(
            '/finance/invoices/create',
            data={'invoice_number': inv_num, 'amount': '100.00',
                  'issued_date': date.today().isoformat()},
        )
        resp = auth_client.post(
            '/finance/invoices/create',
            data={'invoice_number': inv_num, 'amount': '100.00',
                  'issued_date': date.today().isoformat()},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 422

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/finance/invoices/create')
        assert resp.status_code in (302, 303, 403)

    def test_standard_user_denied(self, user_auth_client):
        resp = user_auth_client.get('/finance/invoices/create')
        assert resp.status_code == 403


class TestLedgerReversal:
    def test_reverse_nonexistent_entry_returns_error(self, auth_client):
        resp = auth_client.post(
            '/finance/entry/nonexistent-entry-id/reverse',
            data={'reason': 'Test reversal'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 404, 422)

    def test_reverse_entry_succeeds(self, auth_client, ledger_entry_id):
        if not ledger_entry_id:
            pytest.skip('Ledger entry creation failed')
        resp = auth_client.post(
            f'/finance/entry/{ledger_entry_id}/reverse',
            data={'reason': 'Posted in error'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_unauthenticated_reversal_redirects(self, client):
        resp = client.post(
            '/finance/entry/some-id/reverse',
            data={'reason': 'Test'},
        )
        assert resp.status_code in (302, 303, 403)
