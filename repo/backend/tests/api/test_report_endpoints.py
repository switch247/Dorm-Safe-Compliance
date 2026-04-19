"""API tests for report endpoints: dashboard, trends, exports."""
import pytest


class TestReportIndex:
    def test_index_renders_200(self, auth_client):
        resp = auth_client.get('/reports/')
        assert resp.status_code == 200

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/reports/')
        assert resp.status_code in (302, 303, 403)

    def test_standard_user_denied(self, user_auth_client):
        resp = user_auth_client.get('/reports/')
        assert resp.status_code == 403


class TestBuildingTrends:
    def test_renders_200(self, auth_client):
        resp = auth_client.get('/reports/building-trends')
        assert resp.status_code == 200

    def test_with_weeks_param(self, auth_client):
        resp = auth_client.get('/reports/building-trends?weeks=4')
        assert resp.status_code == 200

    def test_htmx_returns_fragment(self, auth_client):
        resp = auth_client.get(
            '/reports/building-trends',
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code == 200

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/reports/building-trends')
        assert resp.status_code in (302, 303, 403)


class TestDeficiencies:
    def test_renders_200(self, auth_client):
        resp = auth_client.get('/reports/deficiencies')
        assert resp.status_code == 200

    def test_with_limit_param(self, auth_client):
        resp = auth_client.get('/reports/deficiencies?limit=10')
        assert resp.status_code == 200

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/reports/deficiencies')
        assert resp.status_code in (302, 303, 403)


class TestFloorTrends:
    def test_renders_200(self, auth_client):
        resp = auth_client.get('/reports/floor-trends')
        assert resp.status_code == 200

    def test_with_building_param(self, auth_client):
        resp = auth_client.get('/reports/floor-trends?building_id=some-id')
        assert resp.status_code == 200

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/reports/floor-trends')
        assert resp.status_code in (302, 303, 403)


class TestClubTrends:
    def test_renders_200(self, auth_client):
        resp = auth_client.get('/reports/club-trends')
        assert resp.status_code == 200

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/reports/club-trends')
        assert resp.status_code in (302, 303, 403)


class TestReportExports:
    def test_export_csv_returns_200_and_csv_content_type(self, auth_client):
        resp = auth_client.get('/reports/export/csv')
        assert resp.status_code == 200
        assert 'text/csv' in resp.content_type

    def test_export_csv_with_type_param(self, auth_client):
        resp = auth_client.get('/reports/export/csv?type=building_trends')
        assert resp.status_code == 200

    def test_export_pdf_returns_200_and_pdf_content_type(self, auth_client):
        resp = auth_client.get('/reports/export/pdf')
        assert resp.status_code == 200
        assert 'application/pdf' in resp.content_type

    def test_export_zip_returns_200_and_zip_content_type(self, auth_client):
        resp = auth_client.get('/reports/export/zip')
        assert resp.status_code == 200
        assert 'application/zip' in resp.content_type

    def test_export_requires_auth(self, client):
        resp = client.get('/reports/export/csv')
        assert resp.status_code in (302, 303, 403)

    def test_standard_user_denied_from_exports(self, user_auth_client):
        resp = user_auth_client.get('/reports/export/csv')
        assert resp.status_code == 403
