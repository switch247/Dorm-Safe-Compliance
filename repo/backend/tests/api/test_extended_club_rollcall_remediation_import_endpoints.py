"""Extended endpoint tests: club detail ops, rollcall history, remediation detail,
import exports — covering the remaining uncovered routes."""
import pytest
from backend.extensions import db
from backend.models.club import Club


@pytest.fixture
def club(app, tenant, admin_user):
    c = Club(
        tenant_id=tenant.id,
        name='Test Club Extended',
        status='active',
        created_by=admin_user.id,
    )
    db.session.add(c)
    db.session.commit()
    return c


# ---------------------------------------------------------------------------
# Club detail operations
# ---------------------------------------------------------------------------

class TestClubDetailOps:
    def test_club_departments_renders_200(self, auth_client, club):
        resp = auth_client.get(f'/clubs/{club.id}/departments')
        assert resp.status_code == 200

    def test_club_members_renders_200(self, auth_client, club):
        resp = auth_client.get(f'/clubs/{club.id}/members')
        assert resp.status_code == 200

    def test_club_blacklist_renders_200(self, auth_client, club):
        resp = auth_client.get(f'/clubs/{club.id}/blacklist')
        assert resp.status_code == 200

    def test_club_update_redirects(self, auth_client, club):
        resp = auth_client.post(
            f'/clubs/{club.id}/update',
            data={
                'name': 'Updated Club Name',
                'status': 'active',
                'description': 'Updated description',
            },
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_add_department_to_club(self, auth_client, club):
        resp = auth_client.post(
            f'/clubs/{club.id}/departments',
            data={'name': 'Engineering Dept', 'description': ''},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200, 422)

    def test_add_blacklist_entry(self, auth_client, club, admin_user):
        resp = auth_client.post(
            f'/clubs/{club.id}/blacklist',
            data={'member_id': 'nonexistent-member', 'reason': 'Test blacklist'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200, 422)

    def test_unauthenticated_club_detail_redirects(self, client, club):
        resp = client.get(f'/clubs/{club.id}/departments')
        assert resp.status_code in (302, 303, 403)


# ---------------------------------------------------------------------------
# Rollcall history
# ---------------------------------------------------------------------------

class TestRollcallHistory:
    def test_rollcall_history_renders_200(self, auth_client):
        resp = auth_client.get('/rollcall/history')
        assert resp.status_code == 200

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/rollcall/history')
        assert resp.status_code in (302, 303, 403)


# ---------------------------------------------------------------------------
# Remediation detail & notes
# ---------------------------------------------------------------------------

class TestRemediationDetail:
    def test_remediation_detail_nonexistent_redirects(self, auth_client):
        resp = auth_client.get('/remediation/nonexistent-task-id')
        assert resp.status_code in (302, 303, 404)

    def test_remediation_note_nonexistent_task(self, auth_client):
        resp = auth_client.post(
            '/remediation/nonexistent-task-id/note',
            data={'note': 'Test note'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 404, 422)

    def test_unauthenticated_remediation_detail_redirects(self, client):
        resp = client.get('/remediation/some-task-id')
        assert resp.status_code in (302, 303, 403)


# ---------------------------------------------------------------------------
# Import exports & history
# ---------------------------------------------------------------------------

class TestImportExports:
    def test_import_history_renders_200(self, auth_client):
        resp = auth_client.get('/import/history')
        assert resp.status_code == 200

    def test_export_members_returns_200(self, auth_client):
        resp = auth_client.get('/import/export-members')
        assert resp.status_code == 200

    def test_export_clubs_returns_200(self, auth_client):
        resp = auth_client.get('/import/export-clubs')
        assert resp.status_code == 200

    def test_export_requires_auth(self, client):
        resp = client.get('/import/export-members')
        assert resp.status_code in (302, 303, 403)

    def test_standard_user_denied_from_import_exports(self, user_auth_client):
        resp = user_auth_client.get('/import/export-members')
        assert resp.status_code == 403
