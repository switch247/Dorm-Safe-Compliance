"""Inspection service — business logic for templates, cycles, records, and scoring."""
from datetime import timedelta

from backend.extensions import db
from backend.models.inspection import (
    InspectionTemplate, TemplateVersion, TemplateItem,
    InspectionCycle, InspectionRecord, InspectionItemResult,
)
from backend.models.base import utcnow
from backend.middleware.tenant_middleware import tenant_query
from backend.services.audit_service import log_action
from backend.logging import get_logger

logger = get_logger('inspection_service')


# ---------------------------------------------------------------------------
# Template CRUD
# ---------------------------------------------------------------------------

def list_templates(page=1, per_page=20, category=None, is_active=None):
    """Return paginated templates for the current tenant."""
    q = tenant_query(InspectionTemplate)
    if category:
        q = q.filter(InspectionTemplate.category == category)
    if is_active is not None:
        q = q.filter(InspectionTemplate.is_active == is_active)
    q = q.order_by(InspectionTemplate.name)
    return q.paginate(page=page, per_page=per_page, error_out=False)


def get_template(template_id):
    """Fetch a single template by id within the current tenant."""
    return tenant_query(InspectionTemplate).filter_by(id=template_id).first()


def create_template(tenant_id, user_id, *, name, description=None,
                    category='hygiene', pass_threshold=85,
                    remediation_window_hours=72):
    """Create an InspectionTemplate and its first draft TemplateVersion."""
    template = InspectionTemplate(
        tenant_id=tenant_id,
        name=name,
        description=description,
        category=category,
        pass_threshold=pass_threshold,
        remediation_window_hours=remediation_window_hours,
    )
    db.session.add(template)
    db.session.flush()

    version = TemplateVersion(
        tenant_id=tenant_id,
        template_id=template.id,
        version_number=1,
        status='draft',
    )
    db.session.add(version)
    db.session.flush()

    log_action(tenant_id, user_id, 'inspection.template.create',
               resource_type='InspectionTemplate', resource_id=template.id,
               details=f'Created template "{name}"')
    db.session.commit()
    logger.info(f'[template][create] id={template.id} name={name}')
    return template, version


def update_template(template, user_id, **kwargs):
    """Update mutable template-level fields."""
    allowed = {'name', 'description', 'category', 'pass_threshold',
               'remediation_window_hours', 'is_active'}
    for key, value in kwargs.items():
        if key in allowed and value is not None:
            setattr(template, key, value)
    template.updated_at = utcnow()
    db.session.flush()
    log_action(template.tenant_id, user_id, 'inspection.template.update',
               resource_type='InspectionTemplate', resource_id=template.id)
    db.session.commit()
    return template


# ---------------------------------------------------------------------------
# Template Version management
# ---------------------------------------------------------------------------

def get_version(version_id):
    """Fetch a single version within the current tenant."""
    return tenant_query(TemplateVersion).filter_by(id=version_id).first()


def create_version(tenant_id, user_id, template_id, clone_items=True):
    """Create a new draft version for a template.

    If *clone_items* is True, copies items from the latest published version.
    """
    template = get_template(template_id)
    if not template:
        return None, 'Template not found.'

    latest = template.versions.first()
    next_number = (latest.version_number + 1) if latest else 1

    version = TemplateVersion(
        tenant_id=tenant_id,
        template_id=template_id,
        version_number=next_number,
        status='draft',
    )
    db.session.add(version)
    db.session.flush()

    if clone_items and latest:
        for item in latest.items.all():
            cloned = TemplateItem(
                tenant_id=tenant_id,
                version_id=version.id,
                name=item.name,
                description=item.description,
                weight=item.weight,
                sort_order=item.sort_order,
                scoring_criteria=item.scoring_criteria,
            )
            db.session.add(cloned)

    db.session.flush()
    log_action(tenant_id, user_id, 'inspection.version.create',
               resource_type='TemplateVersion', resource_id=version.id,
               details=f'v{next_number} for template {template_id}')
    db.session.commit()
    logger.info(f'[version][create] id={version.id} v{next_number}')
    return version, None


def validate_weights(version_id):
    """Check that items in a version sum to exactly 100.

    Returns (is_valid, total_weight).
    """
    version = get_version(version_id)
    if not version:
        return False, 0
    total = db.session.query(db.func.sum(TemplateItem.weight)).filter(
        TemplateItem.version_id == version_id,
        TemplateItem.is_deleted == False,
    ).scalar() or 0
    return total == 100, total


def publish_version(version_id, user_id):
    """Publish a draft version (makes it immutable).

    Validates that weights sum to 100 before publishing.
    Returns (version, error_string).
    """
    version = get_version(version_id)
    if not version:
        return None, 'Version not found.'
    if version.status == 'published':
        return None, 'Version is already published.'

    valid, total = validate_weights(version_id)
    if not valid:
        return None, f'Item weights must sum to 100 (currently {total}).'

    items_count = version.items.filter_by(is_deleted=False).count()
    if items_count == 0:
        return None, 'Cannot publish a version with no items.'

    version.status = 'published'
    version.published_at = utcnow()
    version.published_by = user_id
    db.session.flush()

    log_action(version.tenant_id, user_id, 'inspection.version.publish',
               resource_type='TemplateVersion', resource_id=version.id,
               details=f'Published v{version.version_number}')
    db.session.commit()
    logger.info(f'[version][publish] id={version.id}')
    return version, None


# ---------------------------------------------------------------------------
# Template Item CRUD
# ---------------------------------------------------------------------------

def get_items_for_version(version_id):
    """Return all non-deleted items for a version, ordered by sort_order."""
    return tenant_query(TemplateItem).filter_by(
        version_id=version_id
    ).order_by(TemplateItem.sort_order).all()


def get_item(item_id):
    """Fetch a single template item within the current tenant."""
    return tenant_query(TemplateItem).filter_by(id=item_id).first()


def add_item(tenant_id, user_id, version_id, *, name, weight,
             description=None, scoring_criteria=None, sort_order=None):
    """Add an item to a draft version.

    Returns (item, error_string).
    """
    version = get_version(version_id)
    if not version:
        return None, 'Version not found.'
    if version.status == 'published':
        return None, 'Cannot modify a published version.'

    if sort_order is None:
        max_order = db.session.query(db.func.max(TemplateItem.sort_order)).filter(
            TemplateItem.version_id == version_id,
            TemplateItem.is_deleted == False,
        ).scalar()
        sort_order = (max_order or 0) + 10

    item = TemplateItem(
        tenant_id=tenant_id,
        version_id=version_id,
        name=name,
        description=description,
        weight=weight,
        sort_order=sort_order,
        scoring_criteria=scoring_criteria,
    )
    db.session.add(item)
    db.session.flush()

    log_action(tenant_id, user_id, 'inspection.item.add',
               resource_type='TemplateItem', resource_id=item.id,
               details=f'Added "{name}" (weight={weight}) to version {version_id}')
    db.session.commit()
    logger.info(f'[item][add] id={item.id} version={version_id}')
    return item, None


def remove_item(item_id, user_id):
    """Soft-delete an item from a draft version.

    Returns (success, error_string).
    """
    item = get_item(item_id)
    if not item:
        return False, 'Item not found.'

    version = get_version(item.version_id)
    if version and version.status == 'published':
        return False, 'Cannot modify a published version.'

    item.soft_delete()
    db.session.flush()
    log_action(item.tenant_id, user_id, 'inspection.item.remove',
               resource_type='TemplateItem', resource_id=item.id)
    db.session.commit()
    logger.info(f'[item][remove] id={item.id}')
    return True, None


def reorder_items(version_id, ordered_ids):
    """Reorder items by the given list of item ids.

    Returns (success, error_string).
    """
    version = get_version(version_id)
    if not version:
        return False, 'Version not found.'
    if version.status == 'published':
        return False, 'Cannot modify a published version.'

    for idx, item_id in enumerate(ordered_ids):
        item = get_item(item_id)
        if item and item.version_id == version_id:
            item.sort_order = (idx + 1) * 10
    db.session.commit()
    return True, None


# ---------------------------------------------------------------------------
# Inspection Cycle management
# ---------------------------------------------------------------------------

def list_cycles(page=1, per_page=20, is_active=None):
    """Return paginated cycles for the current tenant."""
    q = tenant_query(InspectionCycle)
    if is_active is not None:
        q = q.filter(InspectionCycle.is_active == is_active)
    q = q.order_by(InspectionCycle.start_date.desc())
    return q.paginate(page=page, per_page=per_page, error_out=False)


def get_cycle(cycle_id):
    """Fetch a single cycle within the current tenant."""
    return tenant_query(InspectionCycle).filter_by(id=cycle_id).first()


def create_cycle(tenant_id, user_id, *, name, template_version_id,
                 frequency, start_date, end_date=None):
    """Create an inspection cycle.

    Returns (cycle, error_string).
    """
    version = get_version(template_version_id)
    if not version:
        return None, 'Template version not found.'
    if version.status != 'published':
        return None, 'Only published versions can be used for cycles.'

    cycle = InspectionCycle(
        tenant_id=tenant_id,
        name=name,
        template_version_id=template_version_id,
        frequency=frequency,
        start_date=start_date,
        end_date=end_date,
    )
    db.session.add(cycle)
    db.session.flush()

    log_action(tenant_id, user_id, 'inspection.cycle.create',
               resource_type='InspectionCycle', resource_id=cycle.id,
               details=f'Created cycle "{name}"')
    db.session.commit()
    logger.info(f'[cycle][create] id={cycle.id} name={name}')
    return cycle, None


# ---------------------------------------------------------------------------
# Inspection Record — creation, scoring, finalization
# ---------------------------------------------------------------------------

def list_records(page=1, per_page=20, status=None, cycle_id=None,
                 inspector_id=None):
    """Return paginated inspection records for the current tenant."""
    q = tenant_query(InspectionRecord)
    if status:
        q = q.filter(InspectionRecord.status == status)
    if cycle_id:
        q = q.filter(InspectionRecord.cycle_id == cycle_id)
    if inspector_id:
        q = q.filter(InspectionRecord.inspector_id == inspector_id)
    q = q.order_by(InspectionRecord.started_at.desc())
    return q.paginate(page=page, per_page=per_page, error_out=False)


def get_record(record_id):
    """Fetch a single inspection record within the current tenant."""
    return tenant_query(InspectionRecord).filter_by(id=record_id).first()


def detect_conflict(tenant_id, room_id, inspector_id):
    """Check if another inspector has an in-progress or recently finalized
    inspection for the same room within the last hour.

    Returns (has_conflict, existing_record_or_None).
    """
    one_hour_ago = utcnow() - timedelta(hours=1)

    existing = tenant_query(InspectionRecord).filter(
        InspectionRecord.room_id == room_id,
        InspectionRecord.inspector_id != inspector_id,
        db.or_(
            InspectionRecord.status == 'in_progress',
            db.and_(
                InspectionRecord.status == 'finalized',
                InspectionRecord.finalized_at >= one_hour_ago,
            ),
        ),
    ).first()

    if existing:
        return True, existing
    return False, None


def start_inspection(tenant_id, user_id, *, template_version_id, room_id,
                     cycle_id=None, force=False):
    """Start a new inspection record.

    Performs conflict detection first. Pass *force=True* to bypass.
    Returns (record, error_string).
    """
    version = get_version(template_version_id)
    if not version:
        return None, 'Template version not found.'
    if version.status != 'published':
        return None, 'Only published versions can be used for inspections.'

    if not force:
        has_conflict, existing = detect_conflict(tenant_id, room_id, user_id)
        if has_conflict:
            inspector_name = getattr(existing.inspector, 'display_name',
                                     existing.inspector_id)
            return None, (f'Conflict: {inspector_name} inspected this room at '
                          f'{existing.started_at.strftime("%H:%M")}. '
                          f'Use force to override.')

    now = utcnow()
    record = InspectionRecord(
        tenant_id=tenant_id,
        cycle_id=cycle_id,
        template_version_id=template_version_id,
        room_id=room_id,
        inspector_id=user_id,
        status='in_progress',
        started_at=now,
    )
    db.session.add(record)
    db.session.flush()

    # Pre-create item result rows so the UI can iterate them
    items = get_items_for_version(template_version_id)
    for item in items:
        result = InspectionItemResult(
            tenant_id=tenant_id,
            record_id=record.id,
            template_item_id=item.id,
            score=0.0,
        )
        db.session.add(result)

    db.session.flush()
    log_action(tenant_id, user_id, 'inspection.record.start',
               resource_type='InspectionRecord', resource_id=record.id,
               details=f'Started inspection for room {room_id}')
    db.session.commit()
    logger.info(f'[record][start] id={record.id} room={room_id}')
    return record, None


def score_item(record_id, item_id, score, notes=None, user_id=None, photo_path=None):
    """Score a single inspection item.

    *score* must be 0, 0.5, or 1.0.
    Returns (item_result, error_string).
    """
    if score not in (0, 0.5, 1.0):
        return None, 'Score must be 0, 0.5, or 1.0.'

    record = get_record(record_id)
    if not record:
        return None, 'Record not found.'
    if record.status != 'in_progress':
        return None, 'Cannot score a finalized inspection.'

    result = tenant_query(InspectionItemResult).filter_by(
        record_id=record_id,
        template_item_id=item_id,
    ).first()

    if not result:
        return None, 'Item result not found.'

    result.score = score
    result.notes = notes
    if photo_path:
        result.photo_path = photo_path
    result.updated_at = utcnow()
    db.session.flush()
    db.session.commit()
    logger.info(f'[record][score] record={record_id} item={item_id} '
                f'score={score}')
    return result, None


def compute_total_score(record_id):
    """Calculate the weighted total score for a record.

    total = sum(item.weight * item_result.score) for all items.
    Score is 0-100.
    """
    results = db.session.query(
        InspectionItemResult, TemplateItem
    ).join(
        TemplateItem,
        InspectionItemResult.template_item_id == TemplateItem.id
    ).filter(
        InspectionItemResult.record_id == record_id,
        InspectionItemResult.is_deleted == False,
    ).all()

    total = sum(item.weight * result.score for result, item in results)
    return round(total, 2)


def get_score_summary(record_id):
    """Return a summary dict with score breakdown."""
    record = get_record(record_id)
    if not record:
        return None

    results = db.session.query(
        InspectionItemResult, TemplateItem
    ).join(
        TemplateItem,
        InspectionItemResult.template_item_id == TemplateItem.id
    ).filter(
        InspectionItemResult.record_id == record_id,
        InspectionItemResult.is_deleted == False,
    ).order_by(TemplateItem.sort_order).all()

    total = sum(item.weight * result.score for result, item in results)
    total = round(total, 2)

    template = record.template_version.template
    threshold = template.pass_threshold if template else 85
    passed = total >= threshold

    items_scored = sum(1 for result, _ in results if result.score > 0)
    total_items = len(results)

    return {
        'total_score': total,
        'threshold': threshold,
        'passed': passed,
        'items_scored': items_scored,
        'total_items': total_items,
        'results': results,
    }


def finalize_inspection(record_id, user_id, notes=None):
    """Finalize an inspection, compute the total score and pass/fail.

    Returns (record, error_string).
    """
    record = get_record(record_id)
    if not record:
        return None, 'Record not found.'
    if record.status == 'finalized':
        return None, 'Inspection is already finalized.'

    total_score = compute_total_score(record_id)

    template = record.template_version.template
    threshold = template.pass_threshold if template else 85

    record.total_score = total_score
    record.passed = total_score >= threshold
    record.status = 'finalized'
    record.finalized_at = utcnow()
    if notes:
        record.notes = notes

    db.session.flush()
    log_action(record.tenant_id, user_id, 'inspection.record.finalize',
               resource_type='InspectionRecord', resource_id=record.id,
               details=f'Score={total_score} passed={record.passed}')

    # Auto-create remediation task for failed inspections
    if not record.passed:
        from backend.services.remediation_service import auto_create_remediation
        task = auto_create_remediation(record)
        if task:
            logger.info(f'[record][finalize] Auto-created remediation task={task.id} for record={record.id}')
        else:
            logger.info(f'[record][finalize] No remediation task created for record={record.id}')

    db.session.commit()
    logger.info(f'[record][finalize] id={record.id} score={total_score} '
                f'passed={record.passed}')
    return record, None


# ---------------------------------------------------------------------------
# Reinspection
# ---------------------------------------------------------------------------

def start_reinspection(original_record_id, user_id):
    """Create a reinspection record pre-populated with failed items.

    Only items that scored < 1.0 are carried over (with score reset to 0).
    Items that scored 1.0 keep their score.
    Returns (new_record, error_string).
    """
    original = get_record(original_record_id)
    if not original:
        return None, 'Original record not found.'
    if original.status != 'finalized':
        return None, 'Can only reinspect finalized inspections.'

    now = utcnow()
    record = InspectionRecord(
        tenant_id=original.tenant_id,
        cycle_id=original.cycle_id,
        template_version_id=original.template_version_id,
        room_id=original.room_id,
        inspector_id=user_id,
        status='in_progress',
        started_at=now,
        original_record_id=original.id,
        is_reinspection=True,
    )
    db.session.add(record)
    db.session.flush()

    # Carry over results: passed items keep score, failed items reset to 0
    original_results = db.session.query(
        InspectionItemResult, TemplateItem
    ).join(
        TemplateItem,
        InspectionItemResult.template_item_id == TemplateItem.id,
    ).filter(
        InspectionItemResult.record_id == original.id,
        InspectionItemResult.is_deleted == False,
    ).all()

    for orig_result, item in original_results:
        new_result = InspectionItemResult(
            tenant_id=original.tenant_id,
            record_id=record.id,
            template_item_id=item.id,
            score=orig_result.score if orig_result.score >= 1.0 else 0.0,
            notes=(f'Carried from original: {orig_result.notes}'
                   if orig_result.score >= 1.0 and orig_result.notes
                   else None),
        )
        db.session.add(new_result)

    db.session.flush()
    log_action(original.tenant_id, user_id, 'inspection.record.reinspect',
               resource_type='InspectionRecord', resource_id=record.id,
               details=f'Reinspection of {original.id}')
    db.session.commit()
    logger.info(f'[record][reinspect] new={record.id} original={original.id}')
    return record, None


# ---------------------------------------------------------------------------
# Helpers for blueprints
# ---------------------------------------------------------------------------

def get_published_versions():
    """Return all published versions for the current tenant (for dropdowns)."""
    return tenant_query(TemplateVersion).filter_by(
        status='published'
    ).order_by(TemplateVersion.created_at.desc()).all()
