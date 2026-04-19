"""Unit tests for risk service: events, cases, evidence, status transitions."""
import pytest
from flask import g

from backend.services.risk_service import (
    list_risk_events,
    get_risk_event,
    create_risk_event,
    update_risk_event,
    delete_risk_event,
    _generate_case_number,
    list_cases,
    get_case,
    create_case_from_event,
    transition_case,
    get_case_history,
)
from backend.models.risk import VALID_TRANSITIONS


class TestRiskEventCRUD:
    def test_create_event_minimal(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event(
                title='Flood in Basement',
                severity='high',
                reported_by=admin_user.id,
            )
            assert event is not None
            assert event.title == 'Flood in Basement'
            assert event.severity == 'high'
            assert event.tenant_id == tenant.id

    def test_create_event_with_all_fields(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = '127.0.0.1'
            event = create_risk_event(
                title='Fire Alarm', severity='critical',
                reported_by=admin_user.id,
                description='Fire alarm triggered in east wing',
                location='Building A, Floor 3',
            )
            assert event.description == 'Fire alarm triggered in east wing'
            assert event.location == 'Building A, Floor 3'

    def test_create_event_without_optional_fields(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('Minor Incident', 'low', admin_user.id)
            assert event is not None
            assert event.description is None
            assert event.location is None

    def test_cross_tenant_room_id_raises_value_error(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            with pytest.raises(ValueError, match='Room ID'):
                create_risk_event(
                    title='FK Injection Test', severity='medium',
                    reported_by=admin_user.id,
                    room_id='nonexistent-foreign-tenant-room-id',
                )

    def test_cross_tenant_member_id_raises_value_error(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            with pytest.raises(ValueError, match='Member ID'):
                create_risk_event(
                    title='FK Injection Test', severity='medium',
                    reported_by=admin_user.id,
                    member_id='nonexistent-foreign-tenant-member-id',
                )

    def test_cross_tenant_club_id_raises_value_error(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            with pytest.raises(ValueError, match='Club ID'):
                create_risk_event(
                    title='FK Injection Test', severity='medium',
                    reported_by=admin_user.id,
                    club_id='nonexistent-foreign-tenant-club-id',
                )

    def test_get_risk_event_by_id(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('Get Test', 'medium', admin_user.id)
            fetched = get_risk_event(event.id)
            assert fetched is not None
            assert fetched.id == event.id

    def test_get_nonexistent_event_returns_none(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            result = get_risk_event('nonexistent-event-id')
            assert result is None

    def test_update_event_title_and_severity(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            g.current_user = admin_user
            event = create_risk_event('Original Title', 'low', admin_user.id)
            updated, error = update_risk_event(
                event.id, title='Updated Title', severity='high'
            )
            assert updated is not None
            assert error is None
            assert updated.title == 'Updated Title'
            assert updated.severity == 'high'

    def test_update_event_ignores_unknown_fields(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            g.current_user = admin_user
            event = create_risk_event('Title', 'low', admin_user.id)
            updated, error = update_risk_event(
                event.id, title='New Title', unknown_field='should_be_ignored'
            )
            assert updated is not None
            assert not hasattr(updated, 'unknown_field')

    def test_update_nonexistent_event_returns_error(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.current_user = admin_user
            result, error = update_risk_event('nonexistent-id', title='Test')
            assert result is None
            assert 'not found' in error.lower()

    def test_soft_delete_event(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            g.current_user = admin_user
            event = create_risk_event('Delete Me', 'low', admin_user.id)
            event_id = event.id
            success, error = delete_risk_event(event_id)
            assert success is True
            assert error is None
            # Soft-deleted — not visible via tenant_query
            assert get_risk_event(event_id) is None

    def test_delete_nonexistent_event_returns_error(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.current_user = admin_user
            success, error = delete_risk_event('nonexistent-id')
            assert success is False
            assert 'not found' in error.lower()

    def test_list_events_filter_by_severity(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            create_risk_event('High Event', 'high', admin_user.id)
            create_risk_event('Low Event', 'low', admin_user.id)
            page = list_risk_events(severity='high')
            assert page.total >= 1
            for item in page.items:
                assert item.severity == 'high'

    def test_list_events_search_by_title(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            create_risk_event('UniqueSearchTerm999 Event', 'medium', admin_user.id)
            page = list_risk_events(search='UniqueSearchTerm999')
            assert page.total >= 1

    def test_list_events_pagination(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            for i in range(3):
                create_risk_event(f'Paginate Event {i}', 'low', admin_user.id)
            page = list_risk_events(page=1, per_page=2)
            assert len(page.items) <= 2


class TestCaseNumber:
    def test_case_number_format(self, app, tenant):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            number = _generate_case_number()
            assert number.startswith('CASE-')
            parts = number.split('-')
            assert len(parts) == 3
            assert len(parts[1]) == 8   # YYYYMMDD
            assert parts[2].isdigit()
            assert len(parts[2]) == 4   # zero-padded seq

    def test_sequential_numbering(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            ev1 = create_risk_event('Event A', 'low', admin_user.id)
            ev2 = create_risk_event('Event B', 'low', admin_user.id)
            c1, _ = create_case_from_event(ev1.id, admin_user.id)
            c2, _ = create_case_from_event(ev2.id, admin_user.id)
            seq1 = int(c1.case_number.split('-')[-1])
            seq2 = int(c2.case_number.split('-')[-1])
            assert seq2 == seq1 + 1


class TestCaseLifecycle:
    def test_create_case_from_event(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('Test Event', 'high', admin_user.id)
            case, error = create_case_from_event(event.id, admin_user.id, summary='Test case')
            assert case is not None
            assert error is None
            assert case.status == 'new'
            assert case.risk_event_id == event.id
            assert case.summary == 'Test case'
            assert case.tenant_id == tenant.id

    def test_create_case_uses_event_title_as_default_summary(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('Auto Summary Event', 'medium', admin_user.id)
            case, _ = create_case_from_event(event.id, admin_user.id)
            assert case.summary == 'Auto Summary Event'

    def test_create_case_nonexistent_event_returns_error(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            case, error = create_case_from_event('nonexistent-event-id', admin_user.id)
            assert case is None
            assert 'not found' in error.lower()

    def test_initial_case_history_entry_created(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('History Init Test', 'low', admin_user.id)
            case, _ = create_case_from_event(event.id, admin_user.id)
            history = get_case_history(case.id)
            assert len(history) == 1
            assert history[0].action == 'case_created'

    def test_transition_new_to_under_review(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('Transition Test', 'medium', admin_user.id)
            case, _ = create_case_from_event(event.id, admin_user.id)
            updated, error = transition_case(case.id, 'under_review', admin_user.id)
            assert updated is not None
            assert error is None
            assert updated.status == 'under_review'

    def test_transition_skipping_status_blocked(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('Skip Test', 'medium', admin_user.id)
            case, _ = create_case_from_event(event.id, admin_user.id)
            # Cannot skip from new -> closed
            updated, error = transition_case(case.id, 'closed', admin_user.id)
            assert updated is None
            assert 'Cannot transition' in error

    def test_transition_invalid_target_status_blocked(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('Invalid Trans Test', 'low', admin_user.id)
            case, _ = create_case_from_event(event.id, admin_user.id)
            # 'in_progress' is not a valid status
            updated, error = transition_case(case.id, 'in_progress', admin_user.id)
            assert updated is None
            assert 'Cannot transition' in error

    def test_full_lifecycle_new_to_closed(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('Full Lifecycle', 'high', admin_user.id)
            case, _ = create_case_from_event(event.id, admin_user.id)
            case, _ = transition_case(case.id, 'under_review', admin_user.id)
            assert case.status == 'under_review'
            case, _ = transition_case(case.id, 'action_required', admin_user.id)
            assert case.status == 'action_required'
            case, error = transition_case(
                case.id, 'closed', admin_user.id, comment='Issue resolved'
            )
            assert case is not None
            assert case.status == 'closed'
            assert case.closed_at is not None
            assert error is None

    def test_under_review_can_close_directly(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('Direct Close Test', 'low', admin_user.id)
            case, _ = create_case_from_event(event.id, admin_user.id)
            transition_case(case.id, 'under_review', admin_user.id)
            updated, error = transition_case(case.id, 'closed', admin_user.id)
            assert updated is not None
            assert error is None
            assert updated.status == 'closed'

    def test_transition_nonexistent_case_returns_error(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            result, error = transition_case('nonexistent-case-id', 'under_review', admin_user.id)
            assert result is None
            assert 'not found' in error.lower()

    def test_transition_appends_history_entry(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('History Trans Test', 'medium', admin_user.id)
            case, _ = create_case_from_event(event.id, admin_user.id)
            transition_case(case.id, 'under_review', admin_user.id, comment='Starting review')
            history = get_case_history(case.id)
            assert len(history) == 2  # created + transition
            assert history[1].action == 'status_transition'
            assert history[1].old_status == 'new'
            assert history[1].new_status == 'under_review'

    def test_get_case_by_id(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('Get Case Test', 'low', admin_user.id)
            case, _ = create_case_from_event(event.id, admin_user.id)
            fetched = get_case(case.id)
            assert fetched is not None
            assert fetched.id == case.id

    def test_list_cases_filter_by_status(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            g.ip_address = None
            event = create_risk_event('List Case Test', 'medium', admin_user.id)
            create_case_from_event(event.id, admin_user.id)
            page = list_cases(status='new')
            assert page.total >= 1

    def test_get_case_history_empty_for_nonexistent(self, app, tenant, admin_user):
        with app.test_request_context('/'):
            g.tenant_id = tenant.id
            history = get_case_history('nonexistent-case-id')
            assert history == []


class TestValidTransitions:
    def test_valid_transitions_map_is_complete(self):
        required_states = {'new', 'under_review', 'action_required'}
        for state in required_states:
            assert state in VALID_TRANSITIONS

    def test_new_can_only_go_to_under_review(self):
        assert VALID_TRANSITIONS['new'] == ['under_review']

    def test_under_review_transitions(self):
        allowed = VALID_TRANSITIONS['under_review']
        assert 'action_required' in allowed
        assert 'closed' in allowed

    def test_action_required_can_close(self):
        assert 'closed' in VALID_TRANSITIONS['action_required']
