"""Tests for the 3 remaining uncovered endpoints to reach 120/120 coverage.

Covers:
  - POST /inspections/records/<record_id>/items/<item_id>/score
  - GET /clubs  (strict-slashes alias — no trailing slash)
  - GET /members  (strict-slashes alias — no trailing slash)
"""
import pytest


class TestInspectionScoreItem:
    """POST /inspections/records/<record_id>/items/<item_id>/score

    The score_item blueprint handler calls svc.score_item(); when the record
    or item does not exist the service returns an error string and the handler
    returns validation_error_response([error]) → HTTP 422.
    Auth-only: unauthenticated requests are redirected.
    """

    def test_score_item_nonexistent_record_returns_422(self, auth_client):
        resp = auth_client.post(
            '/inspections/records/nonexistent-record-id/items/nonexistent-item-id/score',
            data={'score': '80', 'notes': 'Test note'},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 422

    def test_score_item_requires_auth(self, client):
        resp = client.post(
            '/inspections/records/some-record-id/items/some-item-id/score',
            data={'score': '90'},
        )
        assert resp.status_code in (302, 303, 403)

    def test_score_item_zero_score_nonexistent_record_returns_422(self, auth_client):
        resp = auth_client.post(
            '/inspections/records/bad-record/items/bad-item/score',
            data={'score': '0'},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 422

    def test_score_item_standard_user_denied(self, user_auth_client):
        resp = user_auth_client.post(
            '/inspections/records/some-record/items/some-item/score',
            data={'score': '75'},
        )
        assert resp.status_code == 403


class TestClubsNoTrailingSlash:
    """GET /clubs — strict-slashes alias (no trailing slash).

    Flask registers this alongside GET /clubs/ via strict_slashes=False.
    Both must return 200 for an authenticated admin.
    """

    def test_clubs_no_slash_renders_200(self, auth_client):
        resp = auth_client.get('/clubs')
        assert resp.status_code == 200

    def test_clubs_no_slash_requires_auth(self, client):
        resp = client.get('/clubs')
        assert resp.status_code in (302, 303, 403)

    def test_clubs_no_slash_standard_user_can_view(self, user_auth_client):
        resp = user_auth_client.get('/clubs')
        assert resp.status_code == 200


class TestMembersNoTrailingSlash:
    """GET /members — strict-slashes alias (no trailing slash).

    Flask registers this alongside GET /members/ via strict_slashes=False.
    Both must return 200 for an authenticated admin.
    """

    def test_members_no_slash_renders_200(self, auth_client):
        resp = auth_client.get('/members')
        assert resp.status_code == 200

    def test_members_no_slash_requires_auth(self, client):
        resp = client.get('/members')
        assert resp.status_code in (302, 303, 403)

    def test_members_no_slash_standard_user_can_view(self, user_auth_client):
        resp = user_auth_client.get('/members')
        assert resp.status_code == 200
