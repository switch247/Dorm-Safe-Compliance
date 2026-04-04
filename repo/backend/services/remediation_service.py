"""Remediation service — task lifecycle, auto-creation, and history tracking."""
from datetime import timedelta

from flask import g

from backend.extensions import db
from backend.models.remediation import RemediationTask, RemediationHistory
from backend.models.inspection import InspectionRecord, InspectionTemplate
from backend.models.base import utcnow
from backend.middleware.tenant_middleware import tenant_query
from backend.services.audit_service import log_action
from backend.logging import get_logger

logger = get_logger('remediation')

VALID_STATUSES = ('open', 'in_progress', 'completed')
STATUS_TRANSITIONS = {
    'open': ('in_progress', 'completed'),
    'in_progress': ('open', 'completed'),
    'completed': ('open',),
}


def auto_create_remediation(inspection_record):
    """Create a remediation task when an inspection score falls below the template threshold.

    Args:
        inspection_record: A finalized InspectionRecord instance.

    Returns:
        RemediationTask if created, else None.
    """
    if inspection_record.status != 'finalized':
        logger.debug(f'[remediation][skip] record={inspection_record.id} not finalized')
        return None

    template_version = inspection_record.template_version
    if not template_version:
        logger.warning(f'[remediation][skip] record={inspection_record.id} missing template_version')
        return None

    template = template_version.template
    if not template:
        logger.warning(f'[remediation][skip] record={inspection_record.id} missing template')
        return None

    threshold = template.pass_threshold
    window_hours = template.remediation_window_hours

    if inspection_record.total_score is None:
        logger.warning(f'[remediation][skip] record={inspection_record.id} no total_score')
        return None

    if inspection_record.total_score >= threshold:
        logger.debug(f'[remediation][skip] record={inspection_record.id} '
                     f'score={inspection_record.total_score} >= threshold={threshold}')
        return None

    # Determine due date from finalized_at + window
    finalized_at = inspection_record.finalized_at or utcnow()
    due_at = finalized_at + timedelta(hours=window_hours)

    description = (
        f'Auto-created: inspection score {inspection_record.total_score:.1f} '
        f'below threshold {threshold}. '
        f'Room requires remediation within {window_hours} hours.'
    )

    task = RemediationTask(
        tenant_id=inspection_record.tenant_id,
        inspection_record_id=inspection_record.id,
        room_id=inspection_record.room_id,
        status='open',
        description=description,
        due_at=due_at,
    )
    db.session.add(task)
    db.session.flush()

    add_history_entry(
        task_id=task.id,
        action='created',
        old_value=None,
        new_value='open',
        user_id=inspection_record.inspector_id,
        note=f'Auto-created from inspection {inspection_record.id}',
        tenant_id=inspection_record.tenant_id,
    )

    log_action(
        tenant_id=inspection_record.tenant_id,
        user_id=inspection_record.inspector_id,
        action='remediation.auto_created',
        resource_type='remediation_task',
        resource_id=task.id,
        details=f'score={inspection_record.total_score} threshold={threshold}',
    )

    logger.info(f'[remediation][created] task={task.id} record={inspection_record.id} '
                f'due_at={due_at.isoformat()}')
    return task


def update_status(task_id, new_status, user_id, note=None):
    """Transition a remediation task to a new status.

    Args:
        task_id: The remediation task ID.
        new_status: Target status string.
        user_id: The user performing the action.
        note: Optional note explaining the change.

    Returns:
        The updated RemediationTask.

    Raises:
        ValueError: If the transition is invalid.
        LookupError: If the task is not found.
    """
    task = tenant_query(RemediationTask).filter_by(id=task_id).first()
    if not task:
        raise LookupError(f'Remediation task {task_id} not found')

    if new_status not in VALID_STATUSES:
        raise ValueError(f'Invalid status: {new_status}')

    allowed = STATUS_TRANSITIONS.get(task.status, ())
    if new_status not in allowed:
        raise ValueError(
            f'Cannot transition from {task.status} to {new_status}. '
            f'Allowed: {allowed}'
        )

    old_status = task.status
    task.status = new_status
    task.updated_at = utcnow()

    if new_status == 'completed':
        task.completed_at = utcnow()
    elif old_status == 'completed':
        task.completed_at = None

    add_history_entry(
        task_id=task.id,
        action='status_changed',
        old_value=old_status,
        new_value=new_status,
        user_id=user_id,
        note=note,
        tenant_id=task.tenant_id,
    )

    log_action(
        tenant_id=task.tenant_id,
        user_id=user_id,
        action='remediation.status_changed',
        resource_type='remediation_task',
        resource_id=task.id,
        details=f'{old_status} -> {new_status}',
    )

    logger.info(f'[remediation][status] task={task.id} {old_status} -> {new_status} '
                f'by user={user_id}')
    return task


def get_overdue_tasks(tenant_id):
    """Return all open/in-progress tasks that are past their due date.

    Args:
        tenant_id: The tenant to scope the query.

    Returns:
        List of overdue RemediationTask instances.
    """
    now = utcnow()
    return tenant_query(RemediationTask).filter(
        RemediationTask.status.in_(['open', 'in_progress']),
        RemediationTask.due_at < now,
    ).order_by(RemediationTask.due_at.asc()).all()


def add_history_entry(task_id, action, old_value, new_value, user_id,
                      note=None, tenant_id=None):
    """Append a history record to a remediation task.

    Args:
        task_id: The remediation task ID.
        action: Action type (created, status_changed, note_added, reassigned).
        old_value: Previous value (or None).
        new_value: New value (or None).
        user_id: User who performed the action.
        note: Optional descriptive note.
        tenant_id: Tenant ID (resolved from task if not provided).

    Returns:
        The new RemediationHistory entry.
    """
    if not tenant_id:
        task = tenant_query(RemediationTask).filter_by(id=task_id).first()
        if task:
            tenant_id = task.tenant_id
        else:
            tenant_id = g.get('tenant_id')

    entry = RemediationHistory(
        tenant_id=tenant_id,
        task_id=task_id,
        action=action,
        old_value=old_value,
        new_value=new_value,
        note=note,
        performed_by=user_id,
    )
    db.session.add(entry)
    db.session.flush()

    logger.debug(f'[remediation][history] task={task_id} action={action} '
                 f'by user={user_id}')
    return entry
