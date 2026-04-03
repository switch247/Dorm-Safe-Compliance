"""API tests for club endpoints."""
import pytest


class TestClubs:
    def test_list_clubs(self, auth_client):
        resp = auth_client.get('/clubs/')
        assert resp.status_code == 200

    def test_create_club_page(self, auth_client):
        resp = auth_client.get('/clubs/create')
        assert resp.status_code == 200

    def test_standard_user_can_view_clubs(self, user_auth_client):
        resp = user_auth_client.get('/clubs/')
        assert resp.status_code == 200

    def test_standard_user_cannot_create_club(self, user_auth_client):
        resp = user_auth_client.post('/clubs/create', data={'name': 'Test'})
        assert resp.status_code == 403
