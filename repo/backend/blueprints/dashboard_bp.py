"""Dashboard blueprint."""
from flask import Blueprint, render_template, g

from backend.logging import get_logger
from backend.middleware.auth_middleware import login_required
from backend.middleware.tenant_middleware import tenant_query
from backend.models.inspection import InspectionRecord
from backend.models.remediation import RemediationTask
from backend.models.risk import Case
from backend.models.club import Club
from backend.models.system import AuditLog
from backend.models.base import utcnow

logger = get_logger('dashboard')

dashboard_bp = Blueprint('dashboard', __name__)

# Support both / and /dashboard/ for dashboard index
@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard/')
@login_required
def index():
    logger.info(f'[dashboard][load] user={g.current_user.display_name} tenant={g.tenant_id}')
    stats = {}
    overdue_tasks = []
    recent_activity = []

    try:
        stats['active_inspections'] = tenant_query(InspectionRecord).filter_by(
            status='in_progress').count()
    except Exception:
        stats['active_inspections'] = 0
        logger.error('[dashboard][stats] failed to fetch active_inspections')

    try:
        open_rem = tenant_query(RemediationTask).filter(
            RemediationTask.status.in_(['open', 'in_progress'])
        )
        stats['open_remediation'] = open_rem.count()

        now = utcnow()
        overdue_tasks = tenant_query(RemediationTask).filter(
            RemediationTask.status.in_(['open', 'in_progress']),
            RemediationTask.due_at < now
        ).limit(5).all()
        stats['overdue_remediation'] = len(overdue_tasks)
    except Exception:
        stats['open_remediation'] = 0
        stats['overdue_remediation'] = 0
        logger.error('[dashboard][stats] failed to fetch remediation stats')

    try:
        stats['open_cases'] = tenant_query(Case).filter(
            Case.status != 'closed'
        ).count()
    except Exception:
        stats['open_cases'] = 0
        logger.error('[dashboard][stats] failed to fetch open_cases')

    try:
        stats['active_clubs'] = tenant_query(Club).filter_by(status='active').count()
    except Exception:
        stats['active_clubs'] = 0
        logger.error('[dashboard][stats] failed to fetch active_clubs')

    try:
        recent_activity = tenant_query(AuditLog).order_by(
            AuditLog.created_at.desc()
        ).limit(10).all()
    except Exception:
        recent_activity = []
        logger.error('[dashboard][stats] failed to fetch recent_activity')

    logger.info(f'[dashboard][stats] active_inspections={stats.get("active_inspections", 0)}, open_remediation={stats.get("open_remediation", 0)}, open_cases={stats.get("open_cases", 0)}, active_clubs={stats.get("active_clubs", 0)}')
    logger.info(f'[dashboard][render] index.html — stats={stats}, overdue_tasks={len(overdue_tasks)}, recent_activity={len(recent_activity)}')
    return render_template('dashboard/index.html',
                           stats=stats,
                           overdue_tasks=overdue_tasks,
                           recent_activity=recent_activity)
