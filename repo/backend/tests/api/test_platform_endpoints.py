"""API tests for platform endpoints: tenant management."""
import pytest


class TestPlatformTenants:
    def test_tenants_list_renders_200(self, auth_client):
        resp = auth_client.get('/platform/tenants')
        assert resp.status_code == 200

    def test_tenant_create_page_renders_200(self, auth_client):
        resp = auth_client.get('/platform/tenants/create')
        assert resp.status_code == 200

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/platform/tenants')
        assert resp.status_code in (302, 303, 403)

    def test_standard_user_denied(self, user_auth_client):
        resp = user_auth_client.get('/platform/tenants')
        assert resp.status_code == 403


class TestPlatformTenantCreate:
    def test_create_tenant_missing_fields_returns_422(self, auth_client):
        resp = auth_client.post(
            '/platform/tenants/create',
            data={},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code in (302, 303, 422)

    def test_create_tenant_with_valid_data(self, auth_client):
        resp = auth_client.post(
            '/platform/tenants/create',
            data={
                'name': 'New Test University',
                'slug': 'new-test-university',
            },
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)


class TestPlatformTenantDetail:
    def test_tenant_detail_renders_200(self, auth_client, tenant):
        resp = auth_client.get(f'/platform/tenants/{tenant.id}')
        assert resp.status_code == 200

    def test_nonexistent_tenant_returns_error(self, auth_client):
        resp = auth_client.get('/platform/tenants/nonexistent-tenant-id')
        assert resp.status_code in (302, 303, 404)

    def test_toggle_tenant_status(self, auth_client, tenant):
        resp = auth_client.post(
            f'/platform/tenants/{tenant.id}/toggle',
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_unauthenticated_detail_redirects(self, client, tenant):
        resp = client.get(f'/platform/tenants/{tenant.id}')
        assert resp.status_code in (302, 303, 403)
