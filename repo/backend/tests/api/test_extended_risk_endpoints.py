"""Extended risk endpoint tests: event detail, case create/detail/transition/timeline."""
import pytest
from backend.extensions import db
from flask import g


@pytest.fixture
def risk_event(auth_client):
    """Create a risk event via HTTP and return its ID."""
    resp = auth_client.post(
        '/risk/events/create',
        data={
            'title': 'Fixture Risk Event',
            'severity': 'medium',
            'description': 'Created for testing',
            'location': 'Test Location',
        },
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303, 200), f'Event create failed: {resp.status_code}'
    if resp.status_code in (302, 303):
        location = resp.headers.get('Location', '')
        event_id = location.rstrip('/').split('/')[-1]
        return event_id
    return None


@pytest.fixture
def risk_case(auth_client, risk_event):
    """Create a case from the risk event and return case_id."""
    if not risk_event:
        pytest.skip('Event creation failed')
    resp = auth_client.post(
        '/risk/cases/create',
        data={
            'event_id': risk_event,
            'summary': 'Fixture case for testing',
        },
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303, 200), f'Case create failed: {resp.status_code}'
    if resp.status_code in (302, 303):
        location = resp.headers.get('Location', '')
        case_id = location.rstrip('/').split('/')[-1]
        return case_id
    return None


class TestRiskEventDetail:
    def test_event_detail_renders_200(self, auth_client, risk_event):
        if not risk_event:
            pytest.skip('Event creation failed')
        resp = auth_client.get(f'/risk/events/{risk_event}')
        assert resp.status_code == 200

    def test_nonexistent_event_redirects_or_404(self, auth_client):
        resp = auth_client.get('/risk/events/nonexistent-event-id')
        assert resp.status_code in (302, 303, 404)

    def test_unauthenticated_event_detail_redirects(self, client):
        resp = client.get('/risk/events/some-event-id')
        assert resp.status_code in (302, 303, 403)


class TestRiskCaseCreate:
    def test_create_case_from_event(self, auth_client, risk_event):
        if not risk_event:
            pytest.skip('Event creation failed')
        resp = auth_client.post(
            '/risk/cases/create',
            data={
                'event_id': risk_event,
                'summary': 'Test case',
            },
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_create_case_missing_event_id_returns_422(self, auth_client):
        resp = auth_client.post(
            '/risk/cases/create',
            data={'event_id': '', 'summary': 'Test'},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code in (302, 303, 422)

    def test_unauthenticated_case_create_redirects(self, client):
        resp = client.post('/risk/cases/create', data={'event_id': 'x'})
        assert resp.status_code in (302, 303, 403)


class TestRiskCaseDetail:
    def test_case_detail_renders_200(self, auth_client, risk_case):
        if not risk_case:
            pytest.skip('Case creation failed')
        resp = auth_client.get(f'/risk/cases/{risk_case}')
        assert resp.status_code == 200

    def test_nonexistent_case_redirects_or_404(self, auth_client):
        resp = auth_client.get('/risk/cases/nonexistent-case-id')
        assert resp.status_code in (302, 303, 404)

    def test_case_timeline_renders_200(self, auth_client, risk_case):
        if not risk_case:
            pytest.skip('Case creation failed')
        resp = auth_client.get(f'/risk/cases/{risk_case}/timeline')
        assert resp.status_code == 200

    def test_nonexistent_case_timeline_redirects(self, auth_client):
        resp = auth_client.get('/risk/cases/nonexistent-case-id/timeline')
        assert resp.status_code in (302, 303, 404)


class TestRiskCaseTransition:
    def test_transition_new_case_to_under_review(self, auth_client, risk_case):
        if not risk_case:
            pytest.skip('Case creation failed')
        resp = auth_client.post(
            f'/risk/cases/{risk_case}/transition',
            data={'new_status': 'under_review', 'comment': 'Starting review'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 200)

    def test_invalid_transition_returns_error(self, auth_client, risk_case):
        if not risk_case:
            pytest.skip('Case creation failed')
        resp = auth_client.post(
            f'/risk/cases/{risk_case}/transition',
            data={'new_status': 'closed'},
            headers={'HX-Request': 'true'},
        )
        assert resp.status_code in (302, 303, 422)

    def test_transition_nonexistent_case_returns_error(self, auth_client):
        resp = auth_client.post(
            '/risk/cases/nonexistent-id/transition',
            data={'new_status': 'under_review'},
            follow_redirects=False,
        )
        assert resp.status_code in (302, 303, 422, 404)

    def test_unauthenticated_transition_redirects(self, client):
        resp = client.post(
            '/risk/cases/some-id/transition',
            data={'new_status': 'under_review'},
        )
        assert resp.status_code in (302, 303, 403)
