"""Inspection blueprint — templates, cycles, records, scoring."""
from datetime import datetime

from flask import (
    Blueprint, request, render_template, redirect, url_for, flash, g,
)

from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.middleware.tenant_middleware import tenant_query
from backend.models.inspection import (
    InspectionTemplate, TemplateVersion, TemplateItem,
    InspectionCycle, InspectionRecord, InspectionItemResult,
)
from backend.models.location import Room, Building
from backend.services import inspection_service as svc
from backend.utils.htmx import (
    is_htmx_request, htmx_redirect, validation_error_response,
    conflict_response, success_banner,
)
from backend.logging import get_logger

logger = get_logger('inspection_bp')

inspection_bp = Blueprint('inspection', __name__, url_prefix='/inspection')


# ---------------------------------------------------------------------------
# Template routes
# ---------------------------------------------------------------------------

@inspection_bp.route('/')
@inspection_bp.route('/templates')
@inspection_bp.route('/templates/')
@login_required
@requires_permission('inspection.template.view')
def templates_list():
    page = request.args.get('page', 1, type=int)
    category = request.args.get('category', None)
    logger.info(f'[inspection][templates_list] page={page} category={category}')
    pagination = svc.list_templates(page=page, category=category)

    logger.info(f'[inspection][render] templates_list.html — count={len(pagination.items)} total={pagination.total}')
    if is_htmx_request():
        return render_template('inspection/templates_list.html',
                               templates=pagination.items,
                               pagination=pagination)
    return render_template('inspection/templates_list.html',
                           templates=pagination.items,
                           pagination=pagination)


@inspection_bp.route('/templates/create', methods=['GET', 'POST'])
@login_required
@requires_permission('inspection.template.create')
def template_create():
    if request.method == 'GET':
        logger.info('[inspection][template_create] mode=GET rendering form')
        return render_template('inspection/template_form.html',
                               template=None, mode='create')

    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    category = request.form.get('category', 'hygiene').strip()
    pass_threshold = request.form.get('pass_threshold', 85, type=int)
    remediation_window = request.form.get('remediation_window_hours', 72, type=int)

    errors = []
    if not name:
        errors.append('Template name is required.')
    if pass_threshold < 0 or pass_threshold > 100:
        errors.append('Pass threshold must be between 0 and 100.')
    if errors:
        return validation_error_response(errors)

    logger.info(f'[inspection][template_create] mode=POST name={name} category={category} pass_threshold={pass_threshold}')

    template, version = svc.create_template(
        tenant_id=g.tenant_id,
        user_id=g.current_user.id,
        name=name,
        description=description or None,
        category=category,
        pass_threshold=pass_threshold,
        remediation_window_hours=remediation_window,
    )

    logger.info(f'[inspection][template_create] created template_id={template.id} version_id={version.id}')
    flash(f'Template "{name}" created.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('inspection.template_detail',
                                     template_id=template.id))
    return redirect(url_for('inspection.template_detail',
                            template_id=template.id))


@inspection_bp.route('/templates/<template_id>')
@login_required
@requires_permission('inspection.template.view')
def template_detail(template_id):
    logger.info(f'[inspection][template_detail] template_id={template_id}')
    template = svc.get_template(template_id)
    if not template:
        logger.warning(f'[inspection][template_detail] template not found: {template_id}')
        flash('Template not found.', 'error')
        return redirect(url_for('inspection.templates_list'))

    versions = template.versions.filter_by(is_deleted=False).all()
    logger.info(f'[inspection][render] template_detail.html — template_id={template_id} versions={len(versions)}')
    return render_template('inspection/template_detail.html',
                           template=template, versions=versions)


@inspection_bp.route('/templates/<template_id>/versions', methods=['POST'])
@login_required
@requires_permission('inspection.template.update')
def version_create(template_id):
    logger.info(f'[inspection][version_create] template_id={template_id}')
    clone = request.form.get('clone_items', 'true') == 'true'
    version, error = svc.create_version(
        tenant_id=g.tenant_id,
        user_id=g.current_user.id,
        template_id=template_id,
        clone_items=clone,
    )
    if error:
        logger.error(f'[inspection][version_create] error: {error}')
        return validation_error_response([error])

    logger.info(f'[inspection][version_create] created version_id={version.id} version_number={version.version_number}')
    flash(f'Version {version.version_number} created.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('inspection.template_detail',
                                     template_id=template_id))
    return redirect(url_for('inspection.template_detail',
                            template_id=template_id))


# ---------------------------------------------------------------------------
# Version item routes
# ---------------------------------------------------------------------------

@inspection_bp.route('/versions/<version_id>/items')
@login_required
@requires_permission('inspection.template.view')
def version_items(version_id):
    logger.info(f'[inspection][version_items] version_id={version_id}')
    version = svc.get_version(version_id)
    if not version:
        logger.warning(f'[inspection][version_items] version not found: {version_id}')
        return validation_error_response(['Version not found.'])

    items = svc.get_items_for_version(version_id)
    valid, total = svc.validate_weights(version_id)

    logger.info(f'[inspection][render] _template_items.html — version_id={version_id} items={len(items)} weight_total={total}')
    return render_template('inspection/_template_items.html',
                           version=version, items=items,
                           weight_total=total, weights_valid=valid)


@inspection_bp.route('/versions/<version_id>/items', methods=['POST'])
@login_required
@requires_permission('inspection.template.update')
def item_add(version_id):
    logger.info(f'[inspection][item_add] version_id={version_id}')
    name = request.form.get('name', '').strip()
    weight = request.form.get('weight', 0, type=int)
    description = request.form.get('description', '').strip()
    scoring_criteria = request.form.get('scoring_criteria', '').strip()

    errors = []
    if not name:
        errors.append('Item name is required.')
    if weight < 1 or weight > 100:
        errors.append('Weight must be between 1 and 100.')
    if errors:
        return validation_error_response(errors)

    logger.info(f'[inspection][item_add] version_id={version_id} name={name} weight={weight}')

    item, error = svc.add_item(
        tenant_id=g.tenant_id,
        user_id=g.current_user.id,
        version_id=version_id,
        name=name,
        weight=weight,
        description=description or None,
        scoring_criteria=scoring_criteria or None,
    )
    if error:
        logger.error(f'[inspection][item_add] error: {error}')
        return validation_error_response([error])

    # Return the refreshed items partial
    items = svc.get_items_for_version(version_id)
    version = svc.get_version(version_id)
    valid, total = svc.validate_weights(version_id)
    logger.info(f'[inspection][render] _template_items.html — version_id={version_id} items={len(items)} weight_total={total}')
    return render_template('inspection/_template_items.html',
                           version=version, items=items,
                           weight_total=total, weights_valid=valid)


@inspection_bp.route('/items/<item_id>', methods=['DELETE'])
@login_required
@requires_permission('inspection.template.update')
def item_delete(item_id):
    logger.info(f'[inspection][item_delete] item_id={item_id}')
    item = svc.get_item(item_id)
    if not item:
        logger.warning(f'[inspection][item_delete] item not found: {item_id}')
        return validation_error_response(['Item not found.'])

    version_id = item.version_id
    success, error = svc.remove_item(item_id, g.current_user.id)
    if not success:
        logger.error(f'[inspection][item_delete] error: {error}')
        return validation_error_response([error])

    items = svc.get_items_for_version(version_id)
    version = svc.get_version(version_id)
    valid, total = svc.validate_weights(version_id)
    logger.info(f'[inspection][render] _template_items.html — version_id={version_id} items={len(items)} weight_total={total}')
    return render_template('inspection/_template_items.html',
                           version=version, items=items,
                           weight_total=total, weights_valid=valid)


@inspection_bp.route('/versions/<version_id>/publish', methods=['POST'])
@login_required
@requires_permission('inspection.template.update')
def version_publish(version_id):
    logger.info(f'[inspection][version_publish] version_id={version_id}')
    version, error = svc.publish_version(version_id, g.current_user.id)
    if error:
        logger.error(f'[inspection][version_publish] error: {error}')
        return validation_error_response([error])

    logger.info(f'[inspection][version_publish] success version_id={version_id} version_number={version.version_number}')
    flash(f'Version {version.version_number} published.', 'success')
    template = svc.get_template(version.template_id)
    if is_htmx_request():
        return htmx_redirect(url_for('inspection.template_detail',
                                     template_id=version.template_id))
    return redirect(url_for('inspection.template_detail',
                            template_id=version.template_id))


# ---------------------------------------------------------------------------
# Cycle routes
# ---------------------------------------------------------------------------

@inspection_bp.route('/cycles')
@login_required
@requires_permission('inspection.cycle.view')
def cycles_list():
    page = request.args.get('page', 1, type=int)
    logger.info(f'[inspection][cycles_list] page={page}')
    pagination = svc.list_cycles(page=page)
    logger.info(f'[inspection][render] cycles_list.html — count={len(pagination.items)} total={pagination.total}')
    return render_template('inspection/cycles_list.html',
                           cycles=pagination.items, pagination=pagination)


@inspection_bp.route('/cycles/create', methods=['GET', 'POST'])
@login_required
@requires_permission('inspection.cycle.create')
def cycle_create():
    logger.info('[inspection][cycle_create] loading published versions')
    published_versions = svc.get_published_versions()

    if request.method == 'GET':
        logger.info(f'[inspection][render] cycle_form.html — mode=create published_versions={len(published_versions)}')
        return render_template('inspection/cycle_form.html',
                               cycle=None, published_versions=published_versions,
                               mode='create')

    name = request.form.get('name', '').strip()
    template_version_id = request.form.get('template_version_id', '').strip()
    frequency = request.form.get('frequency', '').strip()
    start_date_str = request.form.get('start_date', '').strip()
    end_date_str = request.form.get('end_date', '').strip()

    ALLOWED_FREQUENCIES = ('weekly', 'monthly', 'custom')

    errors = []
    if not name:
        errors.append('Cycle name is required.')
    if not template_version_id:
        errors.append('A published template version is required.')
    if not frequency:
        errors.append('Frequency is required.')
    elif frequency not in ALLOWED_FREQUENCIES:
        errors.append(f'Frequency must be one of: {", ".join(ALLOWED_FREQUENCIES)}.')
    if not start_date_str:
        errors.append('Start date is required.')
    if errors:
        return validation_error_response(errors)

    try:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
    except ValueError:
        return validation_error_response(['Invalid start date format.'])

    end_date = None
    if end_date_str:
        try:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except ValueError:
            return validation_error_response(['Invalid end date format.'])

    logger.info(f'[inspection][cycle_create] name={name} frequency={frequency} version_id={template_version_id}')

    cycle, error = svc.create_cycle(
        tenant_id=g.tenant_id,
        user_id=g.current_user.id,
        name=name,
        template_version_id=template_version_id,
        frequency=frequency,
        start_date=start_date,
        end_date=end_date,
    )
    if error:
        logger.error(f'[inspection][cycle_create] error: {error}')
        return validation_error_response([error])

    logger.info(f'[inspection][cycle_create] created cycle_id={cycle.id}')
    flash(f'Cycle "{name}" created.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('inspection.cycles_list'))
    return redirect(url_for('inspection.cycles_list'))


# ---------------------------------------------------------------------------
# Record routes
# ---------------------------------------------------------------------------

@inspection_bp.route('/records')
@login_required
@requires_permission('inspection.record.view')
def records_list():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', None)
    cycle_id = request.args.get('cycle_id', None)
    logger.info(f'[inspection][records_list] page={page} status={status} cycle_id={cycle_id}')
    pagination = svc.list_records(page=page, status=status, cycle_id=cycle_id)
    logger.info(f'[inspection][render] records_list.html — count={len(pagination.items)} total={pagination.total}')
    return render_template('inspection/records_list.html',
                           records=pagination.items, pagination=pagination)


@inspection_bp.route('/records/start', methods=['POST'])
@login_required
@requires_permission('inspection.record.create')
def record_start():
    logger.info('[inspection][record_start] initiating new inspection record')
    template_version_id = request.form.get('template_version_id', '').strip()
    room_id = request.form.get('room_id', '').strip()
    cycle_id = request.form.get('cycle_id', '').strip() or None
    force = request.form.get('force', 'false') == 'true'

    errors = []
    if not template_version_id:
        errors.append('Template version is required.')
    if not room_id:
        errors.append('Room is required.')
    if errors:
        return validation_error_response(errors)

    record, error = svc.start_inspection(
        tenant_id=g.tenant_id,
        user_id=g.current_user.id,
        template_version_id=template_version_id,
        room_id=room_id,
        cycle_id=cycle_id,
        force=force,
    )

    if error:
        logger.error(f'[inspection][record_start] error: {error}')
        if 'Conflict' in error:
            return conflict_response(error)
        return validation_error_response([error])

    logger.info(f'[inspection][record_start] created record_id={record.id}')
    if is_htmx_request():
        return htmx_redirect(url_for('inspection.conduct',
                                     record_id=record.id))
    return redirect(url_for('inspection.conduct', record_id=record.id))


@inspection_bp.route('/records/<record_id>')
@login_required
@requires_permission('inspection.record.view')
def record_detail(record_id):
    logger.info(f'[inspection][record_detail] record_id={record_id}')
    record = svc.get_record(record_id)
    if not record:
        logger.warning(f'[inspection][record_detail] record not found: {record_id}')
        flash('Record not found.', 'error')
        return redirect(url_for('inspection.records_list'))

    summary = svc.get_score_summary(record_id)

    if record.status == 'in_progress':
        return redirect(url_for('inspection.conduct', record_id=record_id))

    # Fetch itemized results for the detail view
    from backend.models.inspection import InspectionItemResult
    from backend.middleware.tenant_middleware import tenant_query as tq
    item_results = tq(InspectionItemResult).filter_by(
        record_id=record_id
    ).order_by(InspectionItemResult.created_at).all()

    logger.info(f'[inspection][render] record_detail.html — record={record_id} status={record.status} score={record.total_score} items={len(item_results)}')
    return render_template('inspection/record_detail.html',
                           record=record, summary=summary,
                           item_results=item_results)


@inspection_bp.route('/records/<record_id>/conduct')
@login_required
@requires_permission('inspection.record.create')
def conduct(record_id):
    logger.info(f'[inspection][conduct] record_id={record_id}')
    record = svc.get_record(record_id)
    if not record:
        logger.warning(f'[inspection][conduct] record not found: {record_id}')
        flash('Record not found.', 'error')
        return redirect(url_for('inspection.records_list'))

    if record.status == 'finalized':
        return redirect(url_for('inspection.record_detail',
                                record_id=record_id))

    summary = svc.get_score_summary(record_id)
    items = svc.get_items_for_version(record.template_version_id)

    # Build a mapping from template_item_id to item_result for the form
    result_map = {}
    if summary and summary.get('results'):
        for result, item in summary['results']:
            result_map[item.id] = result

    logger.info(f'[inspection][render] conduct.html — record_id={record_id} items={len(items)} scored={len(result_map)}')
    return render_template('inspection/conduct.html',
                           record=record, summary=summary,
                           items=items, result_map=result_map)


@inspection_bp.route('/records/<record_id>/items/<item_id>/score',
                     methods=['POST'])
@login_required
@requires_permission('inspection.record.create')
def score_item(record_id, item_id):
    logger.info(f'[inspection][score_item] record_id={record_id} item_id={item_id}')
    score_val = request.form.get('score', 0, type=float)
    notes = request.form.get('notes', '').strip() or None

    # Handle optional photo upload
    photo_path = None
    photo = request.files.get('photo')
    if photo and photo.filename:
        import os
        from werkzeug.utils import secure_filename
        from flask import current_app
        upload_dir = os.path.join(
            current_app.config['INSPECTION_UPLOAD_DIR'], record_id
        )
        os.makedirs(upload_dir, exist_ok=True)
        safe_name = secure_filename(photo.filename)
        from backend.models.base import generate_uuid
        stored_name = f'{generate_uuid()}_{safe_name}'
        photo_path = os.path.join(upload_dir, stored_name)
        photo.save(photo_path)
        logger.info(f'[inspection][score_item] photo saved: {stored_name}')

    logger.info(f'[inspection][score_item] record_id={record_id} item_id={item_id} score={score_val} photo={bool(photo_path)}')

    result, error = svc.score_item(
        record_id=record_id,
        item_id=item_id,
        score=score_val,
        notes=notes,
        user_id=g.current_user.id,
        photo_path=photo_path,
    )
    if error:
        logger.error(f'[inspection][score_item] error: {error}')
        return validation_error_response([error])

    # Return the updated step partial and score summary via OOB
    record = svc.get_record(record_id)
    summary = svc.get_score_summary(record_id)
    item = svc.get_item(item_id)

    step_html = render_template('inspection/_conduct_step.html',
                                record=record, item=item,
                                result=result)
    summary_html = render_template('inspection/_score_summary.html',
                                   record=record, summary=summary)
    oob = f'<div id="score-summary" hx-swap-oob="true">{summary_html}</div>'
    return step_html + oob


@inspection_bp.route('/records/<record_id>/finalize', methods=['POST'])
@login_required
@requires_permission('inspection.record.create')
def record_finalize(record_id):
    logger.info(f'[inspection][record_finalize] record_id={record_id}')
    notes = request.form.get('notes', '').strip() or None

    record, error = svc.finalize_inspection(
        record_id=record_id,
        user_id=g.current_user.id,
        notes=notes,
    )
    if error:
        logger.error(f'[inspection][record_finalize] error: {error}')
        return validation_error_response([error])

    logger.info(f'[inspection][record_finalize] record_id={record_id} final_score={record.total_score}')
    flash('Inspection finalized.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('inspection.record_detail',
                                     record_id=record.id))
    return redirect(url_for('inspection.record_detail',
                            record_id=record.id))


@inspection_bp.route('/records/<record_id>/reinspect', methods=['POST'])
@login_required
@requires_permission('inspection.record.create')
def record_reinspect(record_id):
    logger.info(f'[inspection][record_reinspect] original_record_id={record_id}')
    new_record, error = svc.start_reinspection(
        original_record_id=record_id,
        user_id=g.current_user.id,
    )
    if error:
        logger.error(f'[inspection][record_reinspect] error: {error}')
        return validation_error_response([error])

    logger.info(f'[inspection][record_reinspect] original_record_id={record_id} new_record_id={new_record.id}')
    flash('Reinspection started. Failed items require re-scoring.', 'info')
    if is_htmx_request():
        return htmx_redirect(url_for('inspection.conduct',
                                     record_id=new_record.id))
    return redirect(url_for('inspection.conduct',
                            record_id=new_record.id))
