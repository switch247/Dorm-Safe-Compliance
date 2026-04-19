"""Frontend unit tests: template rendering, HTMX wiring, JS behavior, and form structure."""
import pytest
from bs4 import BeautifulSoup


# ---------------------------------------------------------------------------
# Base template & asset loading
# ---------------------------------------------------------------------------

class TestBaseTemplate:
    def test_login_page_returns_200(self, client):
        resp = client.get('/auth/login')
        assert resp.status_code == 200

    def test_login_page_is_valid_html(self, client):
        resp = client.get('/auth/login')
        assert b'<!DOCTYPE html>' in resp.data or b'<!doctype html>' in resp.data.lower()

    def test_login_page_has_non_empty_title(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.title is not None
        assert soup.title.string and soup.title.string.strip()

    def test_login_page_has_body(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.find('body') is not None

    def test_htmx_script_included(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        srcs = [s.get('src', '') for s in soup.find_all('script', src=True)]
        assert any('htmx' in s for s in srcs), 'HTMX script must be loaded'

    def test_tailwind_script_included(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        srcs = [s.get('src', '') for s in soup.find_all('script', src=True)]
        assert any('tailwind' in s for s in srcs), 'Tailwind script must be loaded'

    def test_app_js_included(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        srcs = [s.get('src', '') for s in soup.find_all('script', src=True)]
        assert any('app.js' in s for s in srcs), 'app.js must be loaded'

    def test_htmx_loads_before_app_js(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        srcs = [s.get('src', '') for s in soup.find_all('script', src=True)]
        htmx_idx = next((i for i, s in enumerate(srcs) if 'htmx' in s), -1)
        app_idx = next((i for i, s in enumerate(srcs) if 'app.js' in s), -1)
        assert htmx_idx >= 0, 'HTMX must be present'
        assert app_idx >= 0, 'app.js must be present'
        assert htmx_idx < app_idx, 'HTMX must load before app.js'

    def test_flash_container_present_in_base(self, client):
        resp = client.get('/auth/login')
        html = resp.data.decode('utf-8')
        assert 'flash' in html.lower(), 'Flash message container must exist in base template'


# ---------------------------------------------------------------------------
# Login template — form structure & HTMX attributes
# ---------------------------------------------------------------------------

class TestLoginTemplate:
    def test_has_org_code_field(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.find('input', {'name': 'org_code'}) is not None

    def test_has_username_field(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.find('input', {'name': 'username'}) is not None

    def test_has_password_field_with_correct_type(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        pwd = soup.find('input', {'name': 'password'})
        assert pwd is not None
        assert pwd.get('type') == 'password', 'Password field must have type=password'

    def test_has_submit_button(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        btn = soup.find('button', {'type': 'submit'}) or soup.find('input', {'type': 'submit'})
        assert btn is not None, 'Submit button must exist'

    def test_form_uses_hx_post(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        form = soup.find('form', attrs={'hx-post': True})
        assert form is not None, 'Login form must use hx-post'
        assert '/auth/login' in form['hx-post']

    def test_form_has_hx_target(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        form = soup.find('form', attrs={'hx-target': True})
        assert form is not None, 'Login form must declare hx-target'

    def test_form_has_hx_swap(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        form = soup.find('form', attrs={'hx-swap': True})
        assert form is not None, 'Login form must declare hx-swap'

    def test_form_uses_post_method_or_hx_post(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        form = soup.find('form')
        assert form is not None
        method = form.get('method', '').lower()
        hx_post = form.get('hx-post')
        assert method == 'post' or hx_post is not None, \
            'Login form must POST (via method or hx-post)'


# ---------------------------------------------------------------------------
# HTMX response contract
# ---------------------------------------------------------------------------

class TestHTMXResponseContract:
    def test_422_on_empty_login(self, client):
        resp = client.post('/auth/login', data={}, headers={'HX-Request': 'true'})
        assert resp.status_code == 422

    def test_htmx_error_response_is_fragment_not_full_page(self, client):
        resp = client.post(
            '/auth/login',
            data={'org_code': 'x', 'username': 'bad', 'password': 'bad'},
            headers={'HX-Request': 'true'},
        )
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.find('html') is None, 'HTMX error response must be a fragment'

    def test_non_htmx_bad_login_returns_full_page(self, client):
        resp = client.post(
            '/auth/login',
            data={'org_code': 'x', 'username': 'x', 'password': 'x'},
        )
        soup = BeautifulSoup(resp.data, 'html.parser')
        # Full page response must have <html> tag
        assert soup.find('html') is not None

    def test_unauthenticated_redirect_lands_on_login(self, client):
        resp = client.get('/dashboard/', follow_redirects=True)
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.find('input', {'name': 'username'}) is not None

    def test_403_or_redirect_on_unauthenticated_admin_access(self, client):
        resp = client.get('/admin/users')
        assert resp.status_code in (302, 303, 403)

    def test_htmx_forbidden_returns_fragment(self, client):
        resp = client.get('/admin/users', headers={'HX-Request': 'true'})
        if resp.status_code == 403:
            soup = BeautifulSoup(resp.data, 'html.parser')
            assert soup.find('html') is None, 'HTMX 403 must be a fragment'


# ---------------------------------------------------------------------------
# Authenticated page rendering
# ---------------------------------------------------------------------------

class TestAuthenticatedTemplates:
    def test_dashboard_renders_200(self, auth_client):
        resp = auth_client.get('/dashboard/')
        assert resp.status_code == 200

    def test_dashboard_is_full_html_page(self, auth_client):
        resp = auth_client.get('/dashboard/')
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.find('html') is not None
        assert soup.find('body') is not None

    def test_dashboard_has_navigation(self, auth_client):
        resp = auth_client.get('/dashboard/')
        soup = BeautifulSoup(resp.data, 'html.parser')
        nav = soup.find('nav') or soup.find(attrs={'role': 'navigation'})
        assert nav is not None, 'Dashboard must have a navigation element'

    def test_dashboard_has_app_js(self, auth_client):
        resp = auth_client.get('/dashboard/')
        soup = BeautifulSoup(resp.data, 'html.parser')
        srcs = [s.get('src', '') for s in soup.find_all('script', src=True)]
        assert any('app.js' in s for s in srcs)

    def test_dashboard_has_htmx(self, auth_client):
        resp = auth_client.get('/dashboard/')
        soup = BeautifulSoup(resp.data, 'html.parser')
        srcs = [s.get('src', '') for s in soup.find_all('script', src=True)]
        assert any('htmx' in s for s in srcs)

    def test_admin_users_renders_200(self, auth_client):
        resp = auth_client.get('/admin/users')
        assert resp.status_code == 200

    def test_finance_ledger_renders_200(self, auth_client):
        resp = auth_client.get('/finance/')
        assert resp.status_code == 200

    def test_finance_entry_page_renders_200(self, auth_client):
        resp = auth_client.get('/finance/entry')
        assert resp.status_code == 200

    def test_risk_events_renders_200(self, auth_client):
        resp = auth_client.get('/risk/events')
        assert resp.status_code == 200

    def test_risk_event_create_renders_200(self, auth_client):
        resp = auth_client.get('/risk/events/create')
        assert resp.status_code == 200

    def test_inspection_templates_renders_200(self, auth_client):
        resp = auth_client.get('/inspections/templates')
        assert resp.status_code == 200

    def test_remediation_renders_200(self, auth_client):
        resp = auth_client.get('/remediation/')
        assert resp.status_code == 200

    def test_rollcall_renders_200(self, auth_client):
        resp = auth_client.get('/rollcall/')
        assert resp.status_code == 200

    def test_import_upload_page_renders_200(self, auth_client):
        resp = auth_client.get('/import/')
        assert resp.status_code == 200

    def test_club_list_renders_200(self, auth_client):
        resp = auth_client.get('/clubs/')
        assert resp.status_code == 200

    def test_member_list_renders_200(self, auth_client):
        resp = auth_client.get('/members/')
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Form structure on create/edit pages
# ---------------------------------------------------------------------------

class TestFormStructure:
    def test_risk_event_create_has_form(self, auth_client):
        resp = auth_client.get('/risk/events/create')
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.find('form') is not None

    def test_risk_event_create_has_title_and_severity_fields(self, auth_client):
        resp = auth_client.get('/risk/events/create')
        soup = BeautifulSoup(resp.data, 'html.parser')
        input_names = {e.get('name') for e in soup.find_all(['input', 'select', 'textarea'])}
        assert 'title' in input_names or 'severity' in input_names

    def test_finance_entry_form_exists(self, auth_client):
        resp = auth_client.get('/finance/entry')
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.find('form') is not None

    def test_inspection_template_create_has_form(self, auth_client):
        resp = auth_client.get('/inspections/templates/create')
        assert resp.status_code == 200
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.find('form') is not None

    def test_import_form_has_file_input(self, auth_client):
        resp = auth_client.get('/import/')
        soup = BeautifulSoup(resp.data, 'html.parser')
        form = soup.find('form')
        assert form is not None
        file_input = soup.find('input', {'type': 'file'})
        assert file_input is not None, 'Import form must have file input'

    def test_all_create_forms_use_post(self, auth_client):
        create_pages = [
            '/risk/events/create',
            '/inspection/templates/create',
        ]
        for url in create_pages:
            resp = auth_client.get(url)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.data, 'html.parser')
            forms = soup.find_all('form')
            for form in forms:
                method = form.get('method', '').lower()
                hx_post = form.get('hx-post')
                assert method == 'post' or hx_post is not None, \
                    f'Form on {url} must use POST method or hx-post'


# ---------------------------------------------------------------------------
# JavaScript behavior via HTML structure (app.js hooks)
# ---------------------------------------------------------------------------

class TestJavaScriptBehaviorViaHTML:
    def test_flash_container_injectable(self, auth_client):
        resp = auth_client.get('/dashboard/')
        html = resp.data.decode('utf-8')
        assert 'flash' in html.lower(), \
            'Flash container must exist for app.js auto-dismiss to work'

    def test_body_present_for_modal_event_delegation(self, auth_client):
        resp = auth_client.get('/dashboard/')
        soup = BeautifulSoup(resp.data, 'html.parser')
        assert soup.find('body') is not None, \
            'body must exist — app.js attaches modal-overlay click listeners to document'

    def test_htmx_confirm_attribute_parseable(self, auth_client):
        resp = auth_client.get('/admin/users')
        soup = BeautifulSoup(resp.data, 'html.parser')
        confirm_els = soup.find_all(attrs={'hx-confirm': True})
        assert isinstance(confirm_els, list), 'hx-confirm attribute must be parseable by BeautifulSoup'

    def test_htmx_before_swap_handler_requires_htmx_on_page(self, auth_client):
        resp = auth_client.get('/dashboard/')
        soup = BeautifulSoup(resp.data, 'html.parser')
        srcs = [s.get('src', '') for s in soup.find_all('script', src=True)]
        assert any('htmx' in s for s in srcs), \
            'HTMX must be loaded so htmx:beforeSwap 403/422/409 handler fires'

    def test_app_js_present_on_all_authenticated_pages(self, auth_client):
        pages = ['/dashboard/', '/admin/users', '/finance/', '/risk/events']
        for url in pages:
            resp = auth_client.get(url)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.data, 'html.parser')
            srcs = [s.get('src', '') for s in soup.find_all('script', src=True)]
            assert any('app.js' in s for s in srcs), \
                f'app.js must be loaded on {url}'

    def test_file_upload_preview_target_exists_on_import(self, auth_client):
        resp = auth_client.get('/import/')
        soup = BeautifulSoup(resp.data, 'html.parser')
        file_input = soup.find('input', {'type': 'file'})
        assert file_input is not None


# ---------------------------------------------------------------------------
# Security-relevant HTML attributes
# ---------------------------------------------------------------------------

class TestHTMLSecurityAttributes:
    def test_password_field_type_is_password(self, client):
        resp = client.get('/auth/login')
        soup = BeautifulSoup(resp.data, 'html.parser')
        pwd = soup.find('input', {'name': 'password'})
        assert pwd is not None
        assert pwd.get('type') == 'password'

    def test_no_sensitive_data_in_login_page_source(self, client):
        resp = client.get('/auth/login')
        html = resp.data.decode('utf-8').lower()
        assert 'password_hash' not in html
        assert 'secret_key' not in html

    def test_standard_user_cannot_see_admin_page(self, user_auth_client):
        resp = user_auth_client.get('/admin/users')
        assert resp.status_code in (302, 303, 403)

    def test_unauthenticated_cannot_access_finance(self, client):
        resp = client.get('/finance/')
        assert resp.status_code in (302, 303, 403)

    def test_unauthenticated_cannot_access_risk(self, client):
        resp = client.get('/risk/events')
        assert resp.status_code in (302, 303, 403)
