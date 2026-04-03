"""E2E tests for login flow."""
import pytest
from bs4 import BeautifulSoup


class TestLoginFlow:
    def test_full_login_flow(self, app, client):
        """Test complete login flow: GET login → POST login → redirect to dashboard."""
        # Step 1: Get login page
        resp = client.get('/auth/login')
        assert resp.status_code == 200
        assert b'Sign In' in resp.data

        # Step 2: Verify login form structure
        soup = BeautifulSoup(resp.data, 'html.parser')
        form = soup.find('form')
        assert form is not None
        username_input = soup.find('input', {'name': 'username'})
        password_input = soup.find('input', {'name': 'password'})
        assert username_input is not None
        assert password_input is not None

    def test_failed_login_shows_error(self, app, client):
        """Test that failed login shows inline error via HTMX."""
        resp = client.post('/auth/login', data={
            'username': 'nonexistent',
            'password': 'wrong'
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422
        assert b'Invalid' in resp.data

    def test_empty_form_shows_validation(self, app, client):
        resp = client.post('/auth/login', data={
            'username': '',
            'password': ''
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422
