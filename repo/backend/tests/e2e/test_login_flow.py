"""E2E tests for login flow."""
import pytest
from bs4 import BeautifulSoup


class TestLoginFlow:
    def test_full_login_flow(self, app, client):
        """Test complete login flow: GET login page has org_code, username, password fields."""
        resp = client.get('/auth/login')
        assert resp.status_code == 200
        assert b'Sign In' in resp.data

        soup = BeautifulSoup(resp.data, 'html.parser')
        form = soup.find('form')
        assert form is not None
        assert soup.find('input', {'name': 'org_code'}) is not None
        assert soup.find('input', {'name': 'username'}) is not None
        assert soup.find('input', {'name': 'password'}) is not None

    def test_failed_login_shows_error(self, app, client):
        """Test that failed login shows inline error via HTMX."""
        resp = client.post('/auth/login', data={
            'org_code': 'nonexistent-org',
            'username': 'nonexistent',
            'password': 'wrong'
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422

    def test_empty_form_shows_validation(self, app, client):
        resp = client.post('/auth/login', data={
            'org_code': '',
            'username': '',
            'password': ''
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422
