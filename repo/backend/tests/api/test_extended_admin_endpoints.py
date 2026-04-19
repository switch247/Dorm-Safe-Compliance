"""Extended admin endpoint tests: user CRUD, role management, rollcall-reasons, sessions."""
import pytest
from backend.extensions import db
from backend.models.tenancy import User
from backend.models.system import Role
import bcrypt


@pytest.fixture
def disposable_user(app, tenant, roles):
    """A secondary user that can be safely deleted/modified in tests."""
    pw = bcrypt.hashpw('Temp@123456789'.encode(), bcrypt.gensalt(4)).decode()
    user = User(
        tenant_id=tenant.id, username='temp_test_user',
        password_hash=pw, display_name='Temp User',
        email='temp@test.local', is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    return user


class TestUserDetail:
    def test_user_detail_renders_200(self, auth_client, admin_user):
        resp = auth_client.get(f'/admin/users/{admin_user.id}')
        assert resp.status_code == 200

    def test_nonexistent_user_returns_404_or_redirect(self, auth_client):
        resp = auth_client.get('/admin/users/nonexistent-user-id')
        assert resp.status_code in (302, 303, 404)

    def test_unauthenticated_redirects(self, client, admin_user):
        resp = client.get(f'/admin/users/{admin_user.id}')
        assert resp.status_code in (302, 303, 403)

    def test_standard_user_denied(self, user_auth_client, admin_user):
        resp = user_auth_client.get(f'/admin/users/{admin_user.id}')
        assert resp.status_code == 403


class TestUserSessions:
    def test_user_sessions_renders_200(self, auth_client, admin_user):
        resp = auth_client.get(f'/admin/users/{admin_user.id}/sessions')
        assert resp.status_code == 200

    def test_unauthenticated_redirects(self, client, admin_user):
        resp = client.get(f'/admin/users/{admin_user.id}/sessions')
        assert resp.status_code in (302, 303, 403)


class TestUserCreate:
    def test_create_user_missing_fields_returns_422(self, auth_client):
        resp = auth_client.post(
            '/admin/users/create',
            data={},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 422

    def test_create_user_with_valid_data_succeeds(self, auth_client):
        resp = auth_client.post(
            '/admin/users/create',
            data={
                'username': 'newuser_xyz',
                'display_name': 'New User XYZ',
                'email': 'newxyz@test.local',
                'password': 'Valid@Password123',
            },
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_create_duplicate_username_returns_422(self, auth_client, admin_user):
        resp = auth_client.post(
            '/admin/users/create',
            data={
                'username': admin_user.username,
                'display_name': 'Dup User',
                'password': 'Valid@Password123',
            },
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 422

    def test_create_weak_password_returns_422(self, auth_client):
        resp = auth_client.post(
            '/admin/users/create',
            data={
                'username': 'weakpassuser',
                'display_name': 'Weak User',
                'password': 'short',
            },
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 422


class TestUserUpdate:
    def test_update_user_redirects(self, auth_client, disposable_user):
        resp = auth_client.post(
            f'/admin/users/{disposable_user.id}/update',
            data={
                'display_name': 'Updated Name',
                'email': 'updated@test.local',
            },
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_update_nonexistent_user(self, auth_client):
        resp = auth_client.post(
            '/admin/users/nonexistent/update',
            data={'display_name': 'X'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 404)


class TestUserActions:
    def test_reset_password_redirects(self, auth_client, disposable_user):
        resp = auth_client.post(
            f'/admin/users/{disposable_user.id}/reset-password',
            data={'new_password': 'Reset@Password123'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_unlock_user_redirects(self, auth_client, disposable_user):
        resp = auth_client.post(
            f'/admin/users/{disposable_user.id}/unlock',
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_delete_user_redirects(self, auth_client, disposable_user):
        resp = auth_client.delete(
            f'/admin/users/{disposable_user.id}',
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200, 204)


class TestRoleManagement:
    def test_roles_create_page_renders_200(self, auth_client):
        resp = auth_client.get('/admin/roles/create')
        assert resp.status_code == 200

    def test_role_detail_renders_200(self, auth_client, roles):
        role = next(iter(roles.values()))
        resp = auth_client.get(f'/admin/roles/{role.id}')
        assert resp.status_code == 200

    def test_create_role_missing_name_returns_422(self, auth_client):
        resp = auth_client.post(
            '/admin/roles/create',
            data={'name': ''},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code in (302, 303, 422)

    def test_create_role_with_name_succeeds(self, auth_client):
        resp = auth_client.post(
            '/admin/roles/create',
            data={'name': 'Test Role XYZ', 'description': 'A test role'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_assign_permissions_to_role(self, auth_client, roles):
        from backend.models.system import Permission
        perm = Permission.query.first()
        if not perm:
            pytest.skip('No permissions seeded')
        role = next(iter(roles.values()))
        resp = auth_client.post(
            f'/admin/roles/{role.id}/permissions',
            data={'permission_ids': [perm.id]},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_standard_user_denied_from_role_create(self, user_auth_client):
        resp = user_auth_client.get('/admin/roles/create')
        assert resp.status_code == 403


class TestRollcallReasons:
    def test_list_rollcall_reasons_renders_200(self, auth_client):
        resp = auth_client.get('/admin/rollcall-reasons')
        assert resp.status_code == 200

    def test_create_rollcall_reason_succeeds(self, auth_client):
        resp = auth_client.post(
            '/admin/rollcall-reasons',
            data={'code': 'EXCUSED', 'label': 'Excused Absence', 'is_present': 'false'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/admin/rollcall-reasons')
        assert resp.status_code in (302, 303, 403)


class TestPermissionSimulation:
    def test_simulate_post_returns_result(self, auth_client, admin_user):
        from backend.models.system import Permission
        perm = Permission.query.first()
        if not perm:
            pytest.skip('No permissions seeded')
        resp = auth_client.post(
            '/admin/permissions/simulate',
            data={
                'user_id': admin_user.id,
                'permission_key': perm.key,
            },
        )
        assert resp.status_code == 200
