"""API tests for remediation endpoints."""
import pytest


class TestRemediation:
    def test_list_tasks(self, auth_client):
        resp = auth_client.get('/remediation/')
        assert resp.status_code == 200

    def test_unauthorized_user_can_view(self, user_auth_client):
        """Standard user has remediation.view permission."""
        resp = user_auth_client.get('/remediation/')
        assert resp.status_code == 200
