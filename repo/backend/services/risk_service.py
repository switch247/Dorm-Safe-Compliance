"""Risk management service: RiskEvent CRUD, Case lifecycle, Evidence handling."""
import hashlib
import os
from datetime import datetime

from flask import current_app, g

from backend.extensions import db
from backend.models.risk import (
    RiskEvent, Case, CaseHistory, EvidenceAttachment, VALID_TRANSITIONS
)
from backend.models.base import utcnow, generate_uuid
from backend.middleware.tenant_middleware import tenant_query
from backend.services.audit_service import log_action
from backend.services.encryption_service import encrypt
from backend.logging import get_logger

logger = get_logger('risk')


# ---------------------------------------------------------------------------
# RiskEvent CRUD
# ---------------------------------------------------------------------------

def list_risk_events(page=1, per_page=25, severity=None, search=None):
    """List risk events with optional filters."""
    query = tenant_query(RiskEvent).order_by(RiskEvent.reported_at.desc())

    if severity:
        query = query.filter(RiskEvent.severity == severity)
    if search:
        query = query.filter(
            db.or_(
                RiskEvent.title.ilike(f'%{search}%'),
                RiskEvent.description.ilike(f'%{search}%'),
            )
        )

    return query.paginate(page=page, per_page=per_page, error_out=False)


def get_risk_event(event_id):
    """Get a single risk event by ID."""
    return tenant_query(RiskEvent).filter_by(id=event_id).first()


def _validate_tenant_fk(model_class, fk_id, field_name):
    """Validate that a foreign key ID belongs to the current tenant.
    Raises ValueError if not found or wrong tenant.
    """
    if not fk_id:
        return
    record = model_class.query.filter_by(id=fk_id, tenant_id=g.tenant_id, is_deleted=False).first()
    if not record:
        raise ValueError(f'Invalid {field_name}: entity not found in your organization.')


def create_risk_event(title, severity, reported_by, description=None, location=None,
                      room_id=None, member_id=None, club_id=None):
    """Create a new risk event with optional entity linkage.
    Validates that all linked entity IDs belong to the current tenant.
    Raises ValueError on invalid cross-tenant references.
    """
    from backend.models.location import Room
    from backend.models.club import Member, Club

    _validate_tenant_fk(Room, room_id, 'Room ID')
    _validate_tenant_fk(Member, member_id, 'Member ID')
    _validate_tenant_fk(Club, club_id, 'Club ID')

    event = RiskEvent(
        tenant_id=g.tenant_id,
        title=title,
        description=description,
        severity=severity,
        location=location,
        reported_by=reported_by,
        reported_at=utcnow(),
        room_id=room_id,
        member_id=member_id,
        club_id=club_id,
    )
    db.session.add(event)
    db.session.flush()

    log_action(
        g.tenant_id, reported_by, 'risk_event.created',
        'risk_event', event.id, f'Severity: {severity} — {title}',
        ip_address=getattr(g, 'ip_address', None),
    )
    logger.info(f'[risk][event] Created risk event {event.id}: {title}')
    db.session.commit()
    return event


def update_risk_event(event_id, **kwargs):
    """Update a risk event's editable fields."""
    event = get_risk_event(event_id)
    if not event:
        return None, 'Risk event not found.'

    allowed = {'title', 'description', 'severity', 'location'}
    for key, value in kwargs.items():
        if key in allowed and value is not None:
            setattr(event, key, value)

    event.updated_at = utcnow()
    db.session.commit()

    log_action(
        g.tenant_id, g.current_user.id, 'risk_event.updated',
        'risk_event', event.id, f'Updated fields: {", ".join(kwargs.keys())}',
    )
    return event, None


def delete_risk_event(event_id):
    """Soft-delete a risk event."""
    event = get_risk_event(event_id)
    if not event:
        return False, 'Risk event not found.'

    event.soft_delete()
    db.session.commit()

    log_action(
        g.tenant_id, g.current_user.id, 'risk_event.deleted',
        'risk_event', event.id, 'Soft-deleted',
    )
    return True, None


# ---------------------------------------------------------------------------
# Case lifecycle
# ---------------------------------------------------------------------------

def _generate_case_number():
    """Generate a unique case number: CASE-YYYYMMDD-XXXX."""
    now = utcnow()
    date_part = now.strftime('%Y%m%d')
    prefix = f'CASE-{date_part}-'

    last = (
        Case.query
        .filter(Case.case_number.like(f'{prefix}%'))
        .order_by(Case.case_number.desc())
        .first()
    )
    if last:
        seq = int(last.case_number.split('-')[-1]) + 1
    else:
        seq = 1

    return f'{prefix}{seq:04d}'


def list_cases(page=1, per_page=25, status=None, search=None):
    """List cases with optional filters."""
    query = tenant_query(Case).order_by(Case.created_at.desc())

    if status:
        query = query.filter(Case.status == status)
    if search:
        query = query.filter(
            db.or_(
                Case.case_number.ilike(f'%{search}%'),
                Case.summary.ilike(f'%{search}%'),
            )
        )

    return query.paginate(page=page, per_page=per_page, error_out=False)


def get_case(case_id):
    """Get a single case by ID."""
    return tenant_query(Case).filter_by(id=case_id).first()


def create_case_from_event(event_id, user_id, summary=None, assigned_to=None):
    """Create a new case from a risk event, auto-generating a case number."""
    event = get_risk_event(event_id)
    if not event:
        return None, 'Risk event not found.'

    case_number = _generate_case_number()
    case = Case(
        tenant_id=g.tenant_id,
        risk_event_id=event_id,
        case_number=case_number,
        status='new',
        summary=summary or event.title,
        assigned_to=assigned_to,
    )
    db.session.add(case)
    db.session.flush()

    # Initial history entry
    history = CaseHistory(
        tenant_id=g.tenant_id,
        case_id=case.id,
        action='case_created',
        old_status=None,
        new_status='new',
        comment=f'Case created from risk event: {event.title}',
        performed_by=user_id,
    )
    db.session.add(history)

    log_action(
        g.tenant_id, user_id, 'case.created',
        'case', case.id, f'Case {case_number} from event {event_id}',
    )
    logger.info(f'[risk][case] Created case {case_number} from event {event_id}')
    db.session.commit()
    return case, None


def transition_case(case_id, new_status, user_id, comment=None):
    """Transition a case to a new status with validation.

    Valid transitions (no skipping):
        new -> under_review
        under_review -> action_required | closed
        action_required -> closed
    """
    case = get_case(case_id)
    if not case:
        return None, 'Case not found.'

    if not case.can_transition_to(new_status):
        allowed = VALID_TRANSITIONS.get(case.status, [])
        return None, (
            f'Cannot transition from "{case.status}" to "{new_status}". '
            f'Valid transitions: {", ".join(allowed) or "none"}.'
        )

    old_status = case.status
    case.status = new_status
    case.updated_at = utcnow()

    if new_status == 'closed':
        case.closed_at = utcnow()

    # Immutable history record
    history = CaseHistory(
        tenant_id=g.tenant_id,
        case_id=case.id,
        action='status_transition',
        old_status=old_status,
        new_status=new_status,
        comment=comment,
        performed_by=user_id,
    )
    db.session.add(history)

    log_action(
        g.tenant_id, user_id, 'case.transitioned',
        'case', case.id,
        f'{old_status} -> {new_status}' + (f' — {comment}' if comment else ''),
    )
    logger.info(f'[risk][case] {case.case_number}: {old_status} -> {new_status}')
    db.session.commit()
    return case, None


def get_case_history(case_id):
    """Get the immutable timeline for a case."""
    case = get_case(case_id)
    if not case:
        return []
    return case.history.order_by(CaseHistory.created_at.asc()).all()


# ---------------------------------------------------------------------------
# Evidence handling
# ---------------------------------------------------------------------------

def _evidence_upload_dir():
    """Get the base evidence upload directory from config."""
    base = current_app.config.get('EVIDENCE_UPLOAD_DIR', 'uploads/evidence')
    os.makedirs(base, exist_ok=True)
    return base


def upload_evidence(case_id, file, uploaded_by):
    """Save an evidence file to the filesystem and record metadata in the DB.

    Evidence is NEVER deleted, only soft-archived.
    """
    case = get_case(case_id)
    if not case:
        return None, 'Case not found.'

    # Compute SHA-256 hash for integrity
    file_data = file.read()
    sha256 = hashlib.sha256(file_data).hexdigest()
    file.seek(0)

    # Build storage path: uploads/evidence/<tenant>/<case_id>/<uuid>_<filename>
    upload_dir = os.path.join(
        _evidence_upload_dir(), g.tenant_id, case_id,
    )
    os.makedirs(upload_dir, exist_ok=True)

    safe_name = file.filename.replace('/', '_').replace('\\', '_')
    stored_name = f'{generate_uuid()}_{safe_name}'
    file_path = os.path.join(upload_dir, stored_name)
    file.save(file_path)

    # Encrypt ALL sensitive evidence metadata at rest — no plaintext leakage
    attachment = EvidenceAttachment(
        tenant_id=g.tenant_id,
        case_id=case_id,
        file_name=encrypt(file.filename),
        file_path=encrypt(file_path),
        file_size=len(file_data),
        content_type=encrypt(file.content_type or 'application/octet-stream'),
        sha256_hash=encrypt(sha256),
        uploaded_by=uploaded_by,
        is_archived=False,
    )
    db.session.add(attachment)
    db.session.flush()

    # History entry for evidence upload
    history = CaseHistory(
        tenant_id=g.tenant_id,
        case_id=case_id,
        action='evidence_uploaded',
        comment=f'File: {file.filename} ({len(file_data)} bytes)',
        performed_by=uploaded_by,
    )
    db.session.add(history)

    log_action(
        g.tenant_id, uploaded_by, 'evidence.uploaded',
        'evidence_attachment', attachment.id,
        f'File: {file.filename}, SHA256: {sha256[:16]}...',
    )
    logger.info(f'[risk][evidence] Uploaded {file.filename} to case {case_id}')
    db.session.commit()
    return attachment, None


def archive_evidence(attachment_id, user_id):
    """Soft-archive an evidence attachment (never delete)."""
    attachment = tenant_query(EvidenceAttachment).filter_by(id=attachment_id).first()
    if not attachment:
        return False, 'Evidence attachment not found.'

    attachment.is_archived = True
    attachment.updated_at = utcnow()
    db.session.flush()

    history = CaseHistory(
        tenant_id=g.tenant_id,
        case_id=attachment.case_id,
        action='evidence_archived',
        comment=f'Archived file: {attachment.file_name}',
        performed_by=user_id,
    )
    db.session.add(history)

    log_action(
        g.tenant_id, user_id, 'evidence.archived',
        'evidence_attachment', attachment_id,
        f'Archived: {attachment.file_name}',
    )
    db.session.commit()
    return True, None


def get_case_evidence(case_id, include_archived=False):
    """Get evidence attachments for a case."""
    query = tenant_query(EvidenceAttachment).filter_by(case_id=case_id)
    if not include_archived:
        query = query.filter_by(is_archived=False)
    return query.order_by(EvidenceAttachment.created_at.desc()).all()
