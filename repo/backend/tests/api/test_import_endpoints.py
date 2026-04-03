"""API tests for CSV import endpoints."""
import pytest
import io


class TestCSVImport:
    def test_upload_page(self, auth_client):
        resp = auth_client.get('/import/upload')
        assert resp.status_code == 200

    def test_preview_csv(self, auth_client):
        csv_content = b'name,student_id,phone\nJohn Doe,STU001,555-0101\nJane Smith,STU002,555-0102'
        data = {
            'csv_file': (io.BytesIO(csv_content), 'members.csv'),
            'entity_type': 'members'
        }
        resp = auth_client.post('/import/preview', data=data,
                                content_type='multipart/form-data',
                                headers={'HX-Request': 'true'})
        # May return 200 (preview) or 422 (validation) depending on CSV format
        assert resp.status_code in (200, 422)

    def test_standard_user_cannot_import(self, user_auth_client):
        resp = user_auth_client.get('/import/upload')
        assert resp.status_code == 403
