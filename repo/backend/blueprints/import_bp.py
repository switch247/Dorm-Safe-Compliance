"""Import blueprint: CSV upload, preview, commit, history."""
from flask import Blueprint, request, render_template, redirect, url_for, flash, g

from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.services import import_service
from backend.utils.htmx import is_htmx_request, htmx_redirect, validation_error_response
from backend.logging import get_logger

logger = get_logger('import_bp')
import_bp = Blueprint('import_data', __name__)


# ---------------------------------------------------------------------------
# Upload page
# ---------------------------------------------------------------------------

@import_bp.route('/upload')
@login_required
@requires_permission('admin.import.manage')
def upload():
    logger.info('[import][upload] loading upload page')
    entity_types = list(import_service.EXPECTED_HEADERS.keys())
    logger.info(f'[import][render] upload.html — entity_types={entity_types}')
    return render_template('import/upload.html', entity_types=entity_types)


# ---------------------------------------------------------------------------
# Preview (HTMX)
# ---------------------------------------------------------------------------

@import_bp.route('/preview', methods=['POST'])
@login_required
@requires_permission('admin.import.manage')
def preview():
    logger.info('[import][preview] starting CSV preview')
    entity_type = request.form.get('entity_type', '').strip()
    file = request.files.get('csv_file')

    errors = []
    if not entity_type:
        errors.append('Entity type is required.')
    if not file or file.filename == '':
        errors.append('Please select a CSV file.')
    if errors:
        return validation_error_response(errors)

    file_content = file.read()

    logger.info(f'[import][preview] entity_type={entity_type} file={file.filename}')
    result = import_service.preview_csv(
        file_content=file_content,
        entity_type=entity_type,
        tenant_id=g.tenant_id,
        user_id=g.current_user.id,
        file_name=file.filename,
    )

    logger.info(f'[import][render] _preview_table.html — entity_type={entity_type}')
    return render_template('import/_preview_table.html',
                           result=result,
                           entity_type=entity_type)


# ---------------------------------------------------------------------------
# Commit import
# ---------------------------------------------------------------------------

@import_bp.route('/commit/<job_id>', methods=['POST'])
@login_required
@requires_permission('admin.import.manage')
def commit(job_id):
    logger.info(f'[import][commit] job_id={job_id}')
    outcome = import_service.commit_import(
        import_job_id=job_id,
        tenant_id=g.tenant_id,
        user_id=g.current_user.id,
    )

    logger.info(f'[import][render] _import_result.html — job_id={job_id}')
    return render_template('import/_import_result.html', outcome=outcome)


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

@import_bp.route('/history')
@login_required
@requires_permission('admin.import.manage')
def history():
    logger.info('[import][history] loading import history')
    jobs = import_service.get_import_history()
    logger.info(f'[import][render] upload.html (history) — jobs={len(jobs) if jobs else 0}')
    return render_template('import/upload.html',
                           entity_types=list(import_service.EXPECTED_HEADERS.keys()),
                           jobs=jobs,
                           show_history=True)
