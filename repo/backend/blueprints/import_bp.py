
"""Import blueprint: CSV upload, preview, commit, history, CSV export."""
import csv
import io

from flask import Blueprint, request, render_template, redirect, url_for, flash, g, make_response

from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.middleware.tenant_middleware import tenant_query
from backend.services import import_service
from backend.utils.htmx import is_htmx_request, htmx_redirect, validation_error_response
from backend.logging import get_logger

logger = get_logger('import_bp')
import_bp = Blueprint('import', __name__)

# ---------------------------------------------------------------------------
# Upload page
# ---------------------------------------------------------------------------


# /import and /import/upload both render the upload page
@import_bp.route('/', strict_slashes=False)
@import_bp.route('/upload', strict_slashes=False)
@login_required
@requires_permission('admin.import.manage')
def import_upload_page():
    logger.info('[import][upload] loading upload page (alias)')
    entity_types = list(import_service.EXPECTED_HEADERS.keys())
    logger.info(f'[import][render] upload.html — entity_types={entity_types}')
    return render_template('import/upload.html', entity_types=entity_types)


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


# ---------------------------------------------------------------------------
# CSV Exports
# ---------------------------------------------------------------------------

@import_bp.route('/export-members')
@login_required
@requires_permission('report.export')
def export_members():
    """Export all members as CSV."""
    from backend.models.club import Member
    logger.info('[import][export_members] generating CSV')

    members = tenant_query(Member).all()
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=[
        'student_id', 'display_name', 'email', 'phone', 'emergency_contact',
    ], extrasaction='ignore')
    writer.writeheader()
    for m in members:
        writer.writerow({
            'student_id': m.student_id or '',
            'display_name': m.user.display_name if m.user else '',
            'email': m.user.email if m.user else '',
            'phone': m.phone or '',
            'emergency_contact': m.emergency_contact or '',
        })

    logger.info(f'[import][export_members] exported {len(members)} members')
    resp = make_response(output.getvalue())
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename=dormsafe_members.csv'
    return resp


@import_bp.route('/export-clubs')
@login_required
@requires_permission('report.export')
def export_clubs():
    """Export all clubs as CSV."""
    from backend.models.club import Club
    logger.info('[import][export_clubs] generating CSV')

    clubs = tenant_query(Club).all()
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=[
        'name', 'description', 'founded_date', 'status',
    ], extrasaction='ignore')
    writer.writeheader()
    for c in clubs:
        writer.writerow({
            'name': c.name,
            'description': c.description or '',
            'founded_date': str(c.founded_date) if c.founded_date else '',
            'status': c.status,
        })

    logger.info(f'[import][export_clubs] exported {len(clubs)} clubs')
    resp = make_response(output.getvalue())
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename=dormsafe_clubs.csv'
    return resp
