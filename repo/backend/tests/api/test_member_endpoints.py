"""API tests for member endpoints: list, create, detail, update, memberships, tags."""
import pytest
from backend.extensions import db
from backend.models.club import Member, Club, Membership


@pytest.fixture
def member(app, tenant, admin_user):
    m = Member(
        tenant_id=tenant.id,
        user_id=admin_user.id,
        student_id='STU-001',
    )
    db.session.add(m)
    db.session.commit()
    return m


@pytest.fixture
def club(app, tenant, admin_user):
    from backend.models.club import Club
    c = Club(
        tenant_id=tenant.id,
        name='Test Club',
        status='active',
        created_by=admin_user.id,
    )
    db.session.add(c)
    db.session.commit()
    return c


class TestMemberList:
    def test_list_renders_200(self, auth_client):
        resp = auth_client.get('/members/')
        assert resp.status_code == 200

    def test_list_with_search(self, auth_client):
        resp = auth_client.get('/members/?search=test')
        assert resp.status_code == 200

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/members/')
        assert resp.status_code in (302, 303, 403)

    def test_standard_user_can_view(self, user_auth_client):
        resp = user_auth_client.get('/members/')
        assert resp.status_code == 200


class TestMemberCreate:
    def test_create_page_renders_200(self, auth_client):
        resp = auth_client.get('/members/create')
        assert resp.status_code == 200

    def test_create_requires_user_id(self, auth_client):
        resp = auth_client.post('/members/create', data={})
        assert resp.status_code == 422

    def test_create_with_missing_user_id_returns_error(self, auth_client):
        resp = auth_client.post(
            '/members/create',
            data={'user_id': '', 'student_id': ''},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 422

    def test_unauthenticated_create_redirects(self, client):
        resp = client.get('/members/create')
        assert resp.status_code in (302, 303, 403)

    def test_create_with_valid_user_redirects(self, auth_client, admin_user):
        resp = auth_client.post(
            '/members/create',
            data={'user_id': admin_user.id, 'student_id': 'STU-999'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)


class TestMemberDetail:
    def test_detail_renders_200(self, auth_client, member):
        resp = auth_client.get(f'/members/{member.id}')
        assert resp.status_code == 200

    def test_nonexistent_member_redirects(self, auth_client):
        resp = auth_client.get('/members/nonexistent-id-xyz')
        assert resp.status_code in (302, 303, 404)

    def test_unauthenticated_detail_redirects(self, client, member):
        resp = client.get(f'/members/{member.id}')
        assert resp.status_code in (302, 303, 403)


class TestMemberUpdate:
    def test_update_redirects_on_success(self, auth_client, member):
        resp = auth_client.post(
            f'/members/{member.id}/update',
            data={
                'student_id': 'STU-UPDATED',
                'phone': '555-1234',
                'emergency_contact': 'Jane Doe',
            },
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_update_nonexistent_member_redirects(self, auth_client):
        resp = auth_client.post(
            '/members/nonexistent-id/update',
            data={'student_id': 'X'},
        )
        assert resp.status_code in (302, 303, 404)


class TestMemberMemberships:
    def test_add_membership_requires_club_id(self, auth_client, member):
        resp = auth_client.post(
            f'/members/{member.id}/memberships',
            data={'club_id': ''},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 422

    def test_add_membership_with_nonexistent_club(self, auth_client, member):
        resp = auth_client.post(
            f'/members/{member.id}/memberships',
            data={'club_id': 'nonexistent-club-id'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 422)

    def test_confirm_nonexistent_membership_redirects(self, auth_client, member):
        resp = auth_client.post(
            f'/members/{member.id}/memberships/nonexistent-id/confirm',
        )
        assert resp.status_code in (302, 303)

    def test_leave_nonexistent_membership_redirects(self, auth_client, member):
        resp = auth_client.post(
            f'/members/{member.id}/memberships/nonexistent-id/leave',
        )
        assert resp.status_code in (302, 303)


class TestMemberTags:
    def test_add_tag_requires_tag_name(self, auth_client, member):
        resp = auth_client.post(
            f'/members/{member.id}/tags',
            data={'action': 'add', 'tag_name': ''},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 422

    def test_add_tag_success_redirects(self, auth_client, member):
        resp = auth_client.post(
            f'/members/{member.id}/tags',
            data={'action': 'add', 'tag_name': 'Athlete'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_remove_tag_redirects(self, auth_client, member):
        # Add first, then remove
        auth_client.post(
            f'/members/{member.id}/tags',
            data={'action': 'add', 'tag_name': 'Leader'},
        )
        resp = auth_client.post(
            f'/members/{member.id}/tags',
            data={'action': 'remove', 'tag_name': 'Leader'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)
