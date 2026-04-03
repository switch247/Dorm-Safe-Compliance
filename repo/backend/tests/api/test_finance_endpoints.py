"""API tests for finance endpoints."""
import pytest


class TestFinanceLedger:
    def test_view_ledger(self, auth_client):
        resp = auth_client.get('/finance/')
        assert resp.status_code == 200

    def test_create_entry_page(self, auth_client):
        resp = auth_client.get('/finance/entry')
        assert resp.status_code == 200

    def test_standard_user_cannot_view_finance(self, user_auth_client):
        resp = user_auth_client.get('/finance/')
        assert resp.status_code == 403
