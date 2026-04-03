"""API tests for risk & case endpoints."""
import pytest


class TestRiskEvents:
    def test_list_events(self, auth_client):
        resp = auth_client.get('/risk/events')
        assert resp.status_code == 200

    def test_create_event_page(self, auth_client):
        resp = auth_client.get('/risk/events/create')
        assert resp.status_code == 200

    def test_standard_user_can_view_events(self, user_auth_client):
        resp = user_auth_client.get('/risk/events')
        assert resp.status_code == 200


class TestCases:
    def test_list_cases(self, auth_client):
        resp = auth_client.get('/risk/cases')
        assert resp.status_code == 200
