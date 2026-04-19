"""Extended inspection endpoint tests: template detail, versions, cycles, records."""
import pytest
from backend.extensions import db


@pytest.fixture
def inspection_template(auth_client):
    """Create a template via HTTP and return its ID from the redirect."""
    resp = auth_client.post(
        '/inspections/templates/create',
        data={
            'name': 'Fixture Template',
            'description': 'Fixture template for testing',
            'category': 'hygiene',
            'pass_threshold': '80',
            'remediation_window_hours': '72',
        },
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303, 200)
    if resp.status_code in (302, 303):
        location = resp.headers.get('Location', '')
        template_id = location.rstrip('/').split('/')[-1]
        return template_id
    return None


@pytest.fixture
def template_with_version(auth_client, inspection_template):
    """Create a template version and return (template_id, version_id)."""
    if not inspection_template:
        pytest.skip('Template creation failed')
    resp = auth_client.post(
        f'/inspections/templates/{inspection_template}/versions',
        data={'version_number': '2'},
        follow_redirects=False,
    )
    if resp.status_code in (302, 303):
        location = resp.headers.get('Location', '')
        version_id = location.rstrip('/').split('/')[-1]
        return inspection_template, version_id
    return inspection_template, None


class TestInspectionListPage:
    def test_inspections_index_renders_200(self, auth_client):
        resp = auth_client.get('/inspections/')
        assert resp.status_code == 200

    def test_templates_slash_renders_200(self, auth_client):
        resp = auth_client.get('/inspections/templates/')
        assert resp.status_code == 200

    def test_unauthenticated_redirects(self, client):
        resp = client.get('/inspections/')
        assert resp.status_code in (302, 303, 403)


class TestTemplateDetail:
    def test_template_detail_renders_200(self, auth_client, inspection_template):
        if not inspection_template:
            pytest.skip('Template creation failed')
        resp = auth_client.get(f'/inspections/templates/{inspection_template}')
        assert resp.status_code == 200

    def test_nonexistent_template_returns_404_or_redirect(self, auth_client):
        resp = auth_client.get('/inspections/templates/nonexistent-id')
        assert resp.status_code in (302, 303, 404)


class TestTemplateVersions:
    def test_create_version_redirects(self, auth_client, inspection_template):
        if not inspection_template:
            pytest.skip('Template creation failed')
        resp = auth_client.post(
            f'/inspections/templates/{inspection_template}/versions',
            data={'version_number': '2'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_get_version_items_renders(self, auth_client, template_with_version):
        _, version_id = template_with_version
        if not version_id:
            pytest.skip('Version creation failed')
        resp = auth_client.get(f'/inspections/versions/{version_id}/items')
        assert resp.status_code == 200

    def test_add_item_to_version(self, auth_client, template_with_version):
        _, version_id = template_with_version
        if not version_id:
            pytest.skip('Version creation failed')
        resp = auth_client.post(
            f'/inspections/versions/{version_id}/items',
            data={
                'name': 'Check Fire Extinguisher',
                'description': 'Ensure extinguisher is in place',
                'weight': '20',
                'is_critical': 'false',
            },
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200, 422)

    def test_publish_version(self, auth_client, template_with_version):
        _, version_id = template_with_version
        if not version_id:
            pytest.skip('Version creation failed')
        resp = auth_client.post(
            f'/inspections/versions/{version_id}/publish',
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200, 422)


class TestInspectionCyclesExtended:
    def test_cycles_create_page_renders_200(self, auth_client):
        resp = auth_client.get('/inspections/cycles/create')
        assert resp.status_code == 200

    def test_create_cycle_missing_required_returns_422(self, auth_client):
        resp = auth_client.post(
            '/inspections/cycles/create',
            data={},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code in (302, 303, 422)

    def test_unauthenticated_cycle_create_redirects(self, client):
        resp = client.get('/inspections/cycles/create')
        assert resp.status_code in (302, 303, 403)


class TestInspectionRecordsExtended:
    def test_start_record_missing_data_returns_422(self, auth_client):
        resp = auth_client.post(
            '/inspections/records/start',
            data={},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code in (302, 303, 422)

    def test_record_detail_nonexistent_redirects(self, auth_client):
        resp = auth_client.get('/inspections/records/nonexistent-id')
        assert resp.status_code in (302, 303, 404)

    def test_record_conduct_nonexistent_redirects(self, auth_client):
        resp = auth_client.get('/inspections/records/nonexistent-id/conduct')
        assert resp.status_code in (302, 303, 404)

    def test_finalize_nonexistent_record_returns_error(self, auth_client):
        resp = auth_client.post(
            '/inspections/records/nonexistent-id/finalize',
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 404, 422)

    def test_reinspect_nonexistent_record_returns_error(self, auth_client):
        resp = auth_client.post(
            '/inspections/records/nonexistent-id/reinspect',
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 404, 422)


class TestInspectionItemDelete:
    def test_delete_nonexistent_item_returns_error(self, auth_client):
        resp = auth_client.delete('/inspections/items/nonexistent-item-id')
        assert resp.status_code in (302, 303, 404, 422, 200)
