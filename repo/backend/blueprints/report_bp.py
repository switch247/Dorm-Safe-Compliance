"""Report blueprint: dashboards, trends, exports."""
from flask import (
    Blueprint, request, render_template, g, make_response,
)

from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.middleware.tenant_middleware import tenant_query
from backend.models.location import Building
from backend.models.inspection import InspectionRecord
from backend.models.risk import Case
from backend.services.reporting_service import (
    inspection_trends_by_building, moving_average_by_building,
    inspection_trends_by_floor, inspection_trends_by_club,
    top_deficiencies, generate_csv_data, generate_pdf_data,
    generate_case_export_zip,
)
from backend.logging import get_logger

logger = get_logger('report_bp')
report_bp = Blueprint('report', __name__, url_prefix='/reports')


@report_bp.route('/')
@login_required
@requires_permission('report.view')
def index():
    """Report dashboard with overview cards."""
    buildings = tenant_query(Building).filter_by(is_active=True).all()

    stats = {}
    finalized = tenant_query(InspectionRecord).filter_by(status='finalized')
    stats['total_inspections'] = finalized.count()
    scores = [r.total_score for r in finalized.all() if r.total_score is not None]
    stats['avg_score'] = sum(scores) / len(scores) if scores else 0
    passed = sum(1 for r in finalized.all() if r.passed)
    stats['pass_rate'] = (passed / len(scores) * 100) if scores else 0
    stats['open_cases'] = tenant_query(Case).filter(Case.status != 'closed').count()

    logger.info(f'[report][index] stats={stats} buildings={len(buildings)}')
    logger.info(f'[report][render] index.html — buildings={len(buildings)} stats={stats}')
    return render_template('reports/index.html', buildings=buildings, stats=stats)


@report_bp.route('/building-trends')
@login_required
@requires_permission('report.view')
def building_trends():
    """Building trend chart data (full page or HTMX partial)."""
    weeks = request.args.get('weeks', 12, type=int)
    building_id = request.args.get('building_id', None)
    logger.info(f'[report][building_trends] weeks={weeks} building_id={building_id}')

    raw_data = inspection_trends_by_building(g.tenant_id, weeks=weeks)
    raw_ma = moving_average_by_building(g.tenant_id, weeks=weeks + 4)

    if building_id:
        raw_data = [d for d in raw_data if d['building_id'] == building_id]
        raw_ma = [d for d in raw_ma if d['building_id'] == building_id]

    # Normalize to generic 'label' key for the chart template
    data = [{**d, 'label': d['building_name']} for d in raw_data]
    ma_data = [{**d, 'label': d['building_name']} for d in raw_ma]

    buildings = tenant_query(Building).filter_by(is_active=True).all()

    if request.headers.get('HX-Request') == 'true':
        logger.info(f'[report][render] _chart_fragment.html — data_points={len(data)} ma_points={len(ma_data)}')
        return render_template('reports/_chart_fragment.html',
                               data=data, ma_data=ma_data, column_header='Building')

    logger.info(f'[report][render] building_trends.html — data_points={len(data)} ma_points={len(ma_data)} buildings={len(buildings)}')
    return render_template('reports/building_trends.html',
                           data=data, ma_data=ma_data, buildings=buildings,
                           selected_building=building_id, weeks=weeks,
                           column_header='Building')


@report_bp.route('/deficiencies')
@login_required
@requires_permission('report.view')
def deficiencies():
    """Top recurring deficiencies."""
    limit = request.args.get('limit', 20, type=int)
    weeks = request.args.get('weeks', 12, type=int)
    logger.info(f'[report][deficiencies] limit={limit} weeks={weeks}')

    data = top_deficiencies(g.tenant_id, limit=limit, weeks=weeks)

    logger.info(f'[report][render] deficiency_ranking.html — deficiencies={len(data)}')
    return render_template(
        'reports/deficiency_ranking.html',
        deficiencies=data,
        limit=limit,
        weeks=weeks,
    )


@report_bp.route('/floor-trends')
@login_required
@requires_permission('report.view')
def floor_trends():
    """Floor-level inspection trends."""
    building_id = request.args.get('building_id', None)
    weeks = request.args.get('weeks', 12, type=int)
    logger.info(f'[report][floor_trends] building_id={building_id} weeks={weeks}')
    raw = inspection_trends_by_floor(g.tenant_id, building_id=building_id, weeks=weeks)
    data = [{**d, 'label': d.get('floor_label', f"Floor {d.get('floor_number', '?')}")} for d in raw]
    buildings = tenant_query(Building).filter_by(is_active=True).all()
    logger.info(f'[report][render] building_trends.html (floor) — data={len(data)}')
    return render_template('reports/building_trends.html',
                           data=data, ma_data=[], buildings=buildings,
                           selected_building=building_id, weeks=weeks,
                           column_header='Floor', view_mode='floor')


@report_bp.route('/club-trends')
@login_required
@requires_permission('report.view')
def club_trends():
    """Club-affiliation inspection trends."""
    weeks = request.args.get('weeks', 12, type=int)
    logger.info(f'[report][club_trends] weeks={weeks}')
    raw = inspection_trends_by_club(g.tenant_id, weeks=weeks)
    data = [{**d, 'label': d.get('club_name', 'Unknown')} for d in raw]
    logger.info(f'[report][render] building_trends.html (club) — data={len(data)}')
    return render_template('reports/building_trends.html',
                           data=data, ma_data=[], buildings=[],
                           weeks=weeks, column_header='Club', view_mode='club')


@report_bp.route('/export/zip')
@login_required
@requires_permission('report.export')
def export_zip():
    """Export risk cases as a password-protected ZIP."""
    password = request.args.get('password', None)
    logger.info(f'[report][export_zip] password_protected={bool(password)}')
    zip_bytes = generate_case_export_zip(g.tenant_id, password=password)
    resp = make_response(zip_bytes)
    resp.headers['Content-Type'] = 'application/zip'
    resp.headers['Content-Disposition'] = 'attachment; filename=dormsafe_cases_export.zip'
    return resp


@report_bp.route('/export/csv')
@login_required
@requires_permission('report.export')
def export_csv():
    """Export report data as CSV download."""
    report_type = request.args.get('type', 'building_trends')
    weeks = request.args.get('weeks', 12, type=int)
    logger.info(f'[report][export_csv] type={report_type} weeks={weeks}')

    csv_content = generate_csv_data(
        g.tenant_id,
        report_type=report_type,
        weeks=weeks,
    )

    resp = make_response(csv_content)
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = f'attachment; filename=dormsafe_{report_type}.csv'
    return resp


@report_bp.route('/export/pdf')
@login_required
@requires_permission('report.export')
def export_pdf():
    """Export report data as a real PDF binary file using ReportLab."""
    from backend.utils.pdf_utils import generate_report_pdf

    report_type = request.args.get('type', 'building_trends')
    weeks = request.args.get('weeks', 12, type=int)
    logger.info(f'[report][export_pdf] type={report_type} weeks={weeks}')

    pdf_data = generate_pdf_data(
        g.tenant_id,
        report_type=report_type,
        weeks=weeks,
    )

    title = pdf_data.get('title', 'DormSafe Report')
    sections = pdf_data.get('sections', [])
    headers = sections[0]['headers'] if sections and 'headers' in sections[0] else []
    rows = sections[0]['rows'] if sections and 'rows' in sections[0] else []

    pdf_bytes = generate_report_pdf(
        title=title,
        headers=headers,
        rows=rows,
        summary=f"Generated: {pdf_data.get('generated_at', '')}",
    )

    logger.info(f'[report][export_pdf] generated {len(pdf_bytes)} bytes')
    resp = make_response(pdf_bytes)
    resp.headers['Content-Type'] = 'application/pdf'
    resp.headers['Content-Disposition'] = f'attachment; filename=dormsafe_{report_type}.pdf'
    return resp
