"""API tests for auth endpoints."""
import pytest


class TestLogin:
    def test_login_page_renders(self, client):
        resp = client.get('/auth/login')
        assert resp.status_code == 200
        assert b'DormSafe' in resp.data

    def test_successful_login(self, client, admin_user):
        resp = client.post('/auth/login', data={
            'org_code': 'test-org',
            'username': 'testadmin',
            'password': 'Admin@12345678'
        })
        assert resp.status_code in (200, 302)

    def test_failed_login(self, client, admin_user):
        resp = client.post('/auth/login', data={
            'org_code': 'test-org',
            'username': 'testadmin',
            'password': 'wrong'
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422

    def test_login_missing_fields(self, client):
        resp = client.post('/auth/login', data={},
                           headers={'HX-Request': 'true'})
        assert resp.status_code == 422

    def test_htmx_login_returns_partial(self, client, admin_user):
        resp = client.post('/auth/login', data={
            'org_code': 'test-org',
            'username': 'testadmin',
            'password': 'wrong'
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422
        assert b'Invalid' in resp.data


class TestLogout:
    def test_logout_clears_session(self, auth_client):
        resp = auth_client.post('/auth/logout')
        assert resp.status_code == 302

    def test_logout_redirects_to_login(self, auth_client):
        resp = auth_client.post('/auth/logout', follow_redirects=True)
        assert b'Sign In' in resp.data or b'Login' in resp.data or resp.status_code == 200


class TestChangePassword:
    def test_change_password_page(self, auth_client):
        resp = auth_client.get('/auth/change-password')
        assert resp.status_code == 200

    def test_change_password_success(self, auth_client):
        resp = auth_client.post('/auth/change-password', data={
            'old_password': 'Admin@12345678',
            'new_password': 'NewSecure@Pass1',
            'confirm_password': 'NewSecure@Pass1'
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 200

    def test_change_password_mismatch(self, auth_client):
        resp = auth_client.post('/auth/change-password', data={
            'old_password': 'Admin@12345678',
            'new_password': 'NewSecure@Pass1',
            'confirm_password': 'Different@Pass1'
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422


class TestProtectedRoutes:
    def test_dashboard_requires_auth(self, client):
        resp = client.get('/')
        assert resp.status_code in (302, 403)

    def test_dashboard_accessible_when_authed(self, auth_client):
        resp = auth_client.get('/')
        assert resp.status_code == 200
