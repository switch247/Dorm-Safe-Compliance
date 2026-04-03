"""API tests for inspection endpoints."""
import pytest


class TestInspectionTemplates:
    def test_list_templates(self, auth_client):
        resp = auth_client.get('/inspections/templates')
        assert resp.status_code == 200

    def test_create_template_page(self, auth_client):
        resp = auth_client.get('/inspections/templates/create')
        assert resp.status_code == 200

    def test_create_template(self, auth_client):
        resp = auth_client.post('/inspections/templates/create', data={
            'name': 'Test Hygiene Template',
            'description': 'Test description',
            'category': 'hygiene',
            'pass_threshold': '85',
            'remediation_window_hours': '72'
        })
        assert resp.status_code in (200, 302)


class TestInspectionRecords:
    def test_list_records(self, auth_client):
        resp = auth_client.get('/inspections/records')
        assert resp.status_code == 200


class TestInspectionCycles:
    def test_list_cycles(self, auth_client):
        resp = auth_client.get('/inspections/cycles')
        assert resp.status_code == 200
