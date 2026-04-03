"""Report blueprint: dashboards, trends, exports."""
from flask import (
    Blueprint, request, render_template, g, make_response,
)

from backend.middleware.auth_middleware import login_required
from backend.middleware.tenant_middleware import tenant_query
from backend.models.location import Building
from backend.models.inspection import InspectionRecord
from backend.models.risk import Case
from backend.services.reporting_service import (
    inspection_trends_by_building, moving_average_by_building,
    top_deficiencies, generate_csv_data, generate_pdf_data,
)
from backend.logging import get_logger

logger = get_logger('report_bp')
report_bp = Blueprint('report', __name__, url_prefix='/reports')


@report_bp.route('/')
@login_required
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
def building_trends():
    """Building trend chart data (full page or HTMX partial)."""
    weeks = request.args.get('weeks', 12, type=int)
    building_id = request.args.get('building_id', None)
    logger.info(f'[report][building_trends] weeks={weeks} building_id={building_id}')

    data = inspection_trends_by_building(g.tenant_id, weeks=weeks)
    ma_data = moving_average_by_building(g.tenant_id, weeks=weeks + 4)

    # Filter by building if specified
    if building_id:
        data = [d for d in data if d['building_id'] == building_id]
        ma_data = [d for d in ma_data if d['building_id'] == building_id]

    buildings = tenant_query(Building).filter_by(is_active=True).all()

    if request.headers.get('HX-Request') == 'true':
        logger.info(f'[report][render] _chart_fragment.html — data_points={len(data)} ma_points={len(ma_data)}')
        return render_template(
            'reports/_chart_fragment.html',
            data=data,
            ma_data=ma_data,
        )

    logger.info(f'[report][render] building_trends.html — data_points={len(data)} ma_points={len(ma_data)} buildings={len(buildings)}')
    return render_template(
        'reports/building_trends.html',
        data=data,
        ma_data=ma_data,
        buildings=buildings,
        selected_building=building_id,
        weeks=weeks,
    )


@report_bp.route('/deficiencies')
@login_required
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


@report_bp.route('/export/csv')
@login_required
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
def export_pdf():
    """Export report data as a styled HTML page suitable for print/PDF."""
    report_type = request.args.get('type', 'building_trends')
    weeks = request.args.get('weeks', 12, type=int)
    logger.info(f'[report][export_pdf] type={report_type} weeks={weeks}')

    pdf_data = generate_pdf_data(
        g.tenant_id,
        report_type=report_type,
        weeks=weeks,
    )

    # Render a print-friendly page (user can Ctrl+P or use a PDF library)
    logger.info(f'[report][render] pdf_export.html — type={report_type} weeks={weeks}')
    return render_template(
        'reports/pdf_export.html',
        report=pdf_data,
    )
