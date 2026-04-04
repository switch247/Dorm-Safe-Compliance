"""Risk blueprint: risk events, cases, status transitions, evidence uploads."""
from flask import (
    Blueprint, request, render_template, redirect, url_for, flash, g,
)

from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.services.risk_service import (
    list_risk_events, get_risk_event, create_risk_event,
    list_cases, get_case, create_case_from_event,
    transition_case, get_case_history, get_case_evidence,
    upload_evidence, archive_evidence,
)
from backend.models.risk import VALID_TRANSITIONS
from backend.middleware.tenant_middleware import tenant_query
from backend.models.tenancy import User
from backend.utils.htmx import (
    is_htmx_request, htmx_redirect, validation_error_response,
)
from backend.logging import get_logger

logger = get_logger('risk_bp')
risk_bp = Blueprint('risk', __name__, url_prefix='/risk')


# ---------------------------------------------------------------------------
# Risk Events
# ---------------------------------------------------------------------------

@risk_bp.route('/events')
@login_required
@requires_permission('risk.event.view')
def events_list():
    page = request.args.get('page', 1, type=int)
    severity = request.args.get('severity', None)
    search = request.args.get('search', None)
    logger.info(f'[risk][events_list] page={page} severity={severity} search={search}')
    pagination = list_risk_events(page=page, severity=severity, search=search)
    logger.info(f'[risk][render] events_list.html — count={len(pagination.items)} total={pagination.total}')
    return render_template(
        'risk/events_list.html',
        events=pagination.items,
        pagination=pagination,
        severity=severity,
        search=search,
    )


@risk_bp.route('/events/create', methods=['GET', 'POST'])
@login_required
@requires_permission('risk.event.create')
def event_create():
    if request.method == 'GET':
        logger.info('[risk][event_create] mode=GET rendering form')
        from backend.models.location import Room
        from backend.models.club import Member, Club
        rooms = tenant_query(Room).filter_by(is_active=True).all()
        members = tenant_query(Member).all()
        clubs = tenant_query(Club).filter_by(status='active').all()
        return render_template('risk/event_form.html',
                               rooms=rooms, members=members, clubs=clubs)

    title = request.form.get('title', '').strip()
    severity = request.form.get('severity', '').strip()
    description = request.form.get('description', '').strip()
    location = request.form.get('location', '').strip()
    room_id = request.form.get('room_id', '').strip() or None
    member_id = request.form.get('member_id', '').strip() or None
    club_id = request.form.get('club_id', '').strip() or None

    errors = []
    if not title:
        errors.append('Title is required.')
    if severity not in ('low', 'medium', 'high', 'critical'):
        errors.append('Severity must be low, medium, high, or critical.')
    if errors:
        return validation_error_response(errors)

    logger.info(f'[risk][event_create] mode=POST title={title} severity={severity} room={room_id} member={member_id} club={club_id}')

    try:
        event = create_risk_event(
            title=title,
            severity=severity,
            reported_by=g.current_user.id,
            description=description or None,
            location=location or None,
            room_id=room_id,
            member_id=member_id,
            club_id=club_id,
        )
    except ValueError as e:
        logger.warning(f'[risk][event_create] validation failed: {e}')
        return validation_error_response([str(e)])

    logger.info(f'[risk][event_create] created event_id={event.id}')
    flash('Risk event created successfully.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('risk.event_detail', event_id=event.id))
    return redirect(url_for('risk.event_detail', event_id=event.id))


@risk_bp.route('/events/<event_id>')
@login_required
@requires_permission('risk.event.view')
def event_detail(event_id):
    logger.info(f'[risk][event_detail] event_id={event_id}')
    event = get_risk_event(event_id)
    if not event:
        logger.warning(f'[risk][event_detail] event not found: {event_id}')
        flash('Risk event not found.', 'error')
        return redirect(url_for('risk.events_list'))

    cases = event.cases.filter_by(is_deleted=False).all()
    logger.info(f'[risk][render] event_detail.html — event_id={event_id} cases={len(cases)}')
    return render_template(
        'risk/event_detail.html',
        event=event,
        cases=cases,
    )


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------

@risk_bp.route('/cases')
@login_required
@requires_permission('risk.case.view')
def cases_list():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', None)
    search = request.args.get('search', None)
    logger.info(f'[risk][cases_list] page={page} status={status} search={search}')
    pagination = list_cases(page=page, status=status, search=search)
    logger.info(f'[risk][render] cases_list.html — count={len(pagination.items)} total={pagination.total}')
    return render_template(
        'risk/cases_list.html',
        cases=pagination.items,
        pagination=pagination,
        status=status,
        search=search,
    )


@risk_bp.route('/cases/create', methods=['POST'])
@login_required
@requires_permission('risk.case.create')
def case_create():
    logger.info('[risk][case_create] creating case from event')
    event_id = request.form.get('event_id', '').strip()
    summary = request.form.get('summary', '').strip()
    assigned_to = request.form.get('assigned_to', '').strip() or None

    if not event_id:
        return validation_error_response(['Risk event ID is required.'])

    case, error = create_case_from_event(
        event_id=event_id,
        user_id=g.current_user.id,
        summary=summary or None,
        assigned_to=assigned_to,
    )

    if error:
        logger.error(f'[risk][case_create] error: {error}')
        return validation_error_response([error])

    logger.info(f'[risk][case_create] created case_id={case.id} case_number={case.case_number}')
    flash(f'Case {case.case_number} created.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('risk.case_detail', case_id=case.id))
    return redirect(url_for('risk.case_detail', case_id=case.id))


@risk_bp.route('/cases/<case_id>')
@login_required
@requires_permission('risk.case.view')
def case_detail(case_id):
    logger.info(f'[risk][case_detail] case_id={case_id}')
    case = get_case(case_id)
    if not case:
        logger.warning(f'[risk][case_detail] case not found: {case_id}')
        flash('Case not found.', 'error')
        return redirect(url_for('risk.cases_list'))

    history = get_case_history(case_id)
    evidence = get_case_evidence(case_id)
    valid_next = VALID_TRANSITIONS.get(case.status, [])
    users = tenant_query(User).filter_by(is_active=True).all()

    logger.info(f'[risk][render] case_detail.html — case_id={case_id} status={case.status} history={len(history)} evidence={len(evidence)}')
    return render_template(
        'risk/case_detail.html',
        case=case,
        history=history,
        evidence=evidence,
        valid_next=valid_next,
        users=users,
    )


def _load_case(case_id, **kwargs):
    """ABAC resource loader: fetch the case for attribute-based permission checks."""
    case = get_case(case_id)
    if case:
        return {'tenant_id': case.tenant_id, 'department_id': getattr(case.assignee, 'department_id', None) if case.assignee else None}
    return None


@risk_bp.route('/cases/<case_id>/transition', methods=['POST'])
@login_required
@requires_permission('risk.case.transition', resource_loader=_load_case)
def case_transition(case_id):
    logger.info(f'[risk][case_transition] case_id={case_id}')
    new_status = request.form.get('new_status', '').strip()
    comment = request.form.get('comment', '').strip()

    if not new_status:
        return validation_error_response(['New status is required.'])

    logger.info(f'[risk][case_transition] case_id={case_id} new_status={new_status}')

    case, error = transition_case(
        case_id=case_id,
        new_status=new_status,
        user_id=g.current_user.id,
        comment=comment or None,
    )

    if error:
        logger.error(f'[risk][case_transition] error: {error}')
        return validation_error_response([error])

    logger.info(f'[risk][case_transition] case_id={case_id} transitioned to {new_status}')

    if is_htmx_request():
        # Re-render the partials for timeline and transition buttons
        history = get_case_history(case_id)
        valid_next = VALID_TRANSITIONS.get(case.status, [])
        logger.info(f'[risk][render] _case_timeline.html + _status_transition.html — case_id={case_id} history={len(history)}')
        timeline_html = render_template(
            'risk/_case_timeline.html', case=case, history=history,
        )
        transition_html = render_template(
            'risk/_status_transition.html', case=case, valid_next=valid_next,
        )
        return f'{timeline_html}{transition_html}'

    flash(f'Case transitioned to {new_status}.', 'success')
    return redirect(url_for('risk.case_detail', case_id=case_id))


@risk_bp.route('/cases/<case_id>/evidence', methods=['POST'])
@login_required
@requires_permission('risk.evidence.upload')
def case_evidence_upload(case_id):
    logger.info(f'[risk][evidence_upload] case_id={case_id}')
    file = request.files.get('file')
    if not file or not file.filename:
        return validation_error_response(['Please select a file to upload.'])

    attachment, error = upload_evidence(
        case_id=case_id,
        file=file,
        uploaded_by=g.current_user.id,
    )

    if error:
        logger.error(f'[risk][evidence_upload] error: {error}')
        return validation_error_response([error])

    logger.info(f'[risk][evidence_upload] case_id={case_id} attachment_id={attachment.id}')

    if is_htmx_request():
        case = get_case(case_id)
        evidence = get_case_evidence(case_id)
        logger.info(f'[risk][render] _evidence_panel.html — case_id={case_id} evidence={len(evidence)}')
        return render_template('risk/_evidence_panel.html', case=case, evidence=evidence)

    flash('Evidence uploaded.', 'success')
    return redirect(url_for('risk.case_detail', case_id=case_id))


@risk_bp.route('/cases/<case_id>/timeline')
@login_required
@requires_permission('risk.case.view')
def case_timeline(case_id):
    logger.info(f'[risk][case_timeline] case_id={case_id}')
    case = get_case(case_id)
    if not case:
        logger.warning(f'[risk][case_timeline] case not found: {case_id}')
        return 'Case not found.', 404

    history = get_case_history(case_id)
    logger.info(f'[risk][render] _case_timeline.html — case_id={case_id} history={len(history)}')
    return render_template('risk/_case_timeline.html', case=case, history=history)
