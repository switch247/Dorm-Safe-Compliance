"""Remediation blueprint — task listing, detail, status updates, and notes."""
from flask import Blueprint, render_template, request, g, flash, redirect, url_for

from backend.extensions import db
from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.middleware.tenant_middleware import tenant_query
from backend.models.remediation import RemediationTask, RemediationHistory
from backend.models.base import utcnow
from backend.services.remediation_service import (
    update_status,
    get_overdue_tasks,
    add_history_entry,
)
from backend.services.audit_service import log_action
from backend.utils.htmx import (
    is_htmx_request,
    htmx_redirect,
    success_banner,
    validation_error_response,
)
from backend.logging import get_logger

logger = get_logger('remediation_bp')

remediation_bp = Blueprint('remediation', __name__, url_prefix='/remediation')


def _load_task_resource(task_id, **kwargs):
    """ABAC resource loader for remediation tasks."""
    task = tenant_query(RemediationTask).filter_by(id=task_id).first()
    return {'tenant_id': task.tenant_id, 'room_id': task.room_id} if task else None


STATUS_LABELS = {
    'open': 'Open',
    'in_progress': 'In Progress',
    'completed': 'Completed',
}


@remediation_bp.route('/')
@login_required
@requires_permission('remediation.view')
def index():
    """List remediation tasks with filter tabs."""
    status_filter = request.args.get('status', 'all')
    page = request.args.get('page', 1, type=int)
    per_page = 20
    logger.info(f'[remediation][index] page={page} status_filter={status_filter}')

    query = tenant_query(RemediationTask).order_by(
        RemediationTask.due_at.asc()
    )

    now = utcnow()

    if status_filter == 'overdue':
        query = query.filter(
            RemediationTask.status.in_(['open', 'in_progress']),
            RemediationTask.due_at < now,
        )
    elif status_filter in ('open', 'in_progress', 'completed'):
        query = query.filter_by(status=status_filter)

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    tasks = pagination.items

    # Counts for filter tabs
    counts = {}
    base = tenant_query(RemediationTask)
    counts['all'] = base.count()
    counts['open'] = base.filter_by(status='open').count()
    counts['in_progress'] = base.filter_by(status='in_progress').count()
    counts['completed'] = base.filter_by(status='completed').count()
    counts['overdue'] = base.filter(
        RemediationTask.status.in_(['open', 'in_progress']),
        RemediationTask.due_at < now,
    ).count()

    logger.info(f'[remediation][render] list.html — filter={status_filter} tasks={len(tasks)} counts={counts}')
    return render_template('remediation/list.html',
                           tasks=tasks,
                           pagination=pagination,
                           status_filter=status_filter,
                           counts=counts,
                           status_labels=STATUS_LABELS,
                           now=now)


@remediation_bp.route('/<task_id>')
@login_required
@requires_permission('remediation.view')
def detail(task_id):
    """Task detail with history timeline."""
    logger.info(f'[remediation][detail] task_id={task_id}')
    task = tenant_query(RemediationTask).filter_by(id=task_id).first_or_404()

    history_entries = tenant_query(RemediationHistory).filter_by(
        task_id=task.id,
        is_deleted=False,
    ).order_by(RemediationHistory.created_at.desc()).all()

    logger.info(f'[remediation][render] detail.html — task={task_id} status={task.status} history={len(history_entries)} overdue={task.is_overdue}')
    return render_template('remediation/detail.html',
                           task=task,
                           history=history_entries,
                           status_labels=STATUS_LABELS,
                           now=utcnow())


@remediation_bp.route('/<task_id>/status', methods=['POST'])
@login_required
@requires_permission('remediation.update', resource_loader=_load_task_resource)
def update_task_status(task_id):
    """Update task status (HTMX endpoint)."""
    logger.info(f'[remediation][update_status] task_id={task_id}')
    new_status = request.form.get('status', '').strip()
    note = request.form.get('note', '').strip() or None
    user_id = g.current_user.id

    try:
        task = update_status(task_id, new_status, user_id, note)
        db.session.commit()
    except LookupError as e:
        logger.warning(f'[remediation][status] not found: {e}')
        from flask import abort
        abort(404)
    except ValueError as e:
        logger.warning(f'[remediation][status] invalid transition: {e}')
        if is_htmx_request():
            return validation_error_response({'status': [str(e)]})
        flash(str(e), 'error')
        return redirect(url_for('remediation.detail', task_id=task_id))

    logger.info(f'[remediation][status] task={task_id} -> {new_status} by user={user_id}')

    if is_htmx_request():
        history_entries = tenant_query(RemediationHistory).filter_by(
            task_id=task.id,
        ).order_by(RemediationHistory.created_at.desc()).all()

        logger.info(f'[remediation][render] detail.html — task={task_id} status={new_status} history={len(history_entries)}')
        return render_template('remediation/detail.html',
                               task=task,
                               history=history_entries,
                               status_labels=STATUS_LABELS,
                               now=utcnow())

    flash(f'Status updated to {STATUS_LABELS.get(new_status, new_status)}.', 'success')
    return redirect(url_for('remediation.detail', task_id=task_id))


@remediation_bp.route('/<task_id>/note', methods=['POST'])
@login_required
@requires_permission('remediation.update', resource_loader=_load_task_resource)
def add_note(task_id):
    """Add a note to a remediation task (HTMX endpoint)."""
    logger.info(f'[remediation][add_note] task_id={task_id}')
    task = tenant_query(RemediationTask).filter_by(id=task_id).first_or_404()
    note_text = request.form.get('note', '').strip()
    user_id = g.current_user.id

    if not note_text:
        if is_htmx_request():
            return validation_error_response({'note': ['Note cannot be empty.']})
        flash('Note cannot be empty.', 'error')
        return redirect(url_for('remediation.detail', task_id=task_id))

    entry = add_history_entry(
        task_id=task.id,
        action='note_added',
        old_value=None,
        new_value=None,
        user_id=user_id,
        note=note_text,
        tenant_id=task.tenant_id,
    )
    db.session.commit()

    log_action(
        tenant_id=task.tenant_id,
        user_id=user_id,
        action='remediation.note_added',
        resource_type='remediation_task',
        resource_id=task.id,
        details=f'Note: {note_text[:100]}',
    )

    logger.info(f'[remediation][note] task={task_id} by user={user_id}')

    if is_htmx_request():
        history_entries = tenant_query(RemediationHistory).filter_by(
            task_id=task.id,
        ).order_by(RemediationHistory.created_at.desc()).all()

        logger.info(f'[remediation][render] detail.html — task={task_id} history={len(history_entries)}')
        return render_template('remediation/detail.html',
                               task=task,
                               history=history_entries,
                               status_labels=STATUS_LABELS,
                               now=utcnow())

    flash('Note added.', 'success')
    return redirect(url_for('remediation.detail', task_id=task_id))
