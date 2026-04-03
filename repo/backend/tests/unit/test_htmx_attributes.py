"""Frontend unit tests: validate HTMX attributes in rendered templates."""
import pytest
from bs4 import BeautifulSoup
from backend.app import create_app
from backend.config.settings import TestConfig


@pytest.fixture(scope='module')
def app():
    app = create_app(TestConfig)
    with app.app_context():
        from backend.extensions import db
        db.create_all()
        from backend.database.seed import _seed_permissions
        _seed_permissions()
        db.session.commit()
    return app


class TestLoginTemplateHTMX:
    def test_login_form_has_htmx_post(self, app):
        with app.test_client() as client:
            resp = client.get('/auth/login')
            soup = BeautifulSoup(resp.data, 'html.parser')
            form = soup.find('form', attrs={'hx-post': True})
            assert form is not None, 'Login form should have hx-post attribute'
            assert '/auth/login' in form['hx-post']

    def test_login_form_has_target(self, app):
        with app.test_client() as client:
            resp = client.get('/auth/login')
            soup = BeautifulSoup(resp.data, 'html.parser')
            form = soup.find('form', attrs={'hx-target': True})
            assert form is not None, 'Login form should have hx-target attribute'

    def test_htmx_script_included(self, app):
        with app.test_client() as client:
            resp = client.get('/auth/login')
            soup = BeautifulSoup(resp.data, 'html.parser')
            scripts = soup.find_all('script', src=True)
            htmx_found = any('htmx' in s.get('src', '') for s in scripts)
            assert htmx_found, 'HTMX script should be included in the page'

    def test_tailwind_script_included(self, app):
        with app.test_client() as client:
            resp = client.get('/auth/login')
            soup = BeautifulSoup(resp.data, 'html.parser')
            scripts = soup.find_all('script', src=True)
            tw_found = any('tailwind' in s.get('src', '') for s in scripts)
            assert tw_found, 'Tailwind script should be included in the page'


class TestHTMXResponseContract:
    def test_422_returns_validation_errors(self, app):
        with app.test_client() as client:
            resp = client.post('/auth/login', data={},
                               headers={'HX-Request': 'true'})
            assert resp.status_code == 422

    def test_no_full_page_reload_on_htmx_error(self, app):
        with app.test_client() as client:
            resp = client.post('/auth/login', data={'username': 'bad', 'password': 'bad'},
                               headers={'HX-Request': 'true'})
            soup = BeautifulSoup(resp.data, 'html.parser')
            # Should NOT contain full page structure (no <html> tag)
            assert soup.find('html') is None, 'HTMX error response should be a fragment, not full page'
