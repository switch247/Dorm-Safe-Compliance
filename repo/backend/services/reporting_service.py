"""Reporting service: inspection trends, deficiency rankings, CSV/PDF/ZIP data generation."""
import csv
import io
import zipfile
import json
from datetime import timedelta

try:
    import pyzipper
    HAS_PYZIPPER = True
except ImportError:
    HAS_PYZIPPER = False

from sqlalchemy import func, case as sql_case, and_

from backend.extensions import db
from backend.models.inspection import (
    InspectionRecord, InspectionItemResult, TemplateItem, InspectionCycle,
)
from backend.models.location import Building, Floor, Room
from backend.models.club import Membership, Club
from backend.models.base import utcnow
from backend.middleware.tenant_middleware import tenant_query
from backend.logging import get_logger

logger = get_logger('reporting')


# ---------------------------------------------------------------------------
# Inspection trends by building / floor / club affiliation
# ---------------------------------------------------------------------------

def inspection_trends_by_building(tenant_id, weeks=12):
    """Weekly pass/fail counts grouped by building for the last N weeks.

    Returns a list of dicts:
        [{ building_id, building_name, week_start, total, passed, failed, avg_score }]
    """
    cutoff = utcnow() - timedelta(weeks=weeks)

    # Use SQLAlchemy func to truncate to week
    week_expr = func.date(
        func.julianday(InspectionRecord.started_at)
        - func.strftime('%w', InspectionRecord.started_at)
        + 0.5  # adjust to start of week
    )

    # Fallback: simpler week grouping using strftime (SQLite-friendly)
    week_label = func.strftime('%Y-%W', InspectionRecord.started_at).label('week_label')

    results = (
        db.session.query(
            Building.id.label('building_id'),
            Building.name.label('building_name'),
            week_label,
            func.count(InspectionRecord.id).label('total'),
            func.sum(sql_case(
                (InspectionRecord.passed == True, 1), else_=0
            )).label('passed'),
            func.sum(sql_case(
                (InspectionRecord.passed == False, 1), else_=0
            )).label('failed'),
            func.avg(InspectionRecord.total_score).label('avg_score'),
        )
        .join(Room, InspectionRecord.room_id == Room.id)
        .join(Floor, Room.floor_id == Floor.id)
        .join(Building, Floor.building_id == Building.id)
        .filter(
            InspectionRecord.tenant_id == tenant_id,
            InspectionRecord.is_deleted == False,
            InspectionRecord.status == 'finalized',
            InspectionRecord.started_at >= cutoff,
        )
        .group_by(Building.id, Building.name, week_label)
        .order_by(Building.name, week_label)
        .all()
    )

    return [
        {
            'building_id': r.building_id,
            'building_name': r.building_name,
            'week': r.week_label,
            'total': r.total,
            'passed': int(r.passed or 0),
            'failed': int(r.failed or 0),
            'avg_score': round(float(r.avg_score or 0), 1),
        }
        for r in results
    ]


def inspection_trends_by_floor(tenant_id, building_id, weeks=12):
    """Weekly trends broken down by floor within a building."""
    cutoff = utcnow() - timedelta(weeks=weeks)
    week_label = func.strftime('%Y-%W', InspectionRecord.started_at).label('week_label')

    results = (
        db.session.query(
            Floor.id.label('floor_id'),
            Floor.number.label('floor_number'),
            Floor.label.label('floor_label'),
            week_label,
            func.count(InspectionRecord.id).label('total'),
            func.avg(InspectionRecord.total_score).label('avg_score'),
        )
        .join(Room, InspectionRecord.room_id == Room.id)
        .join(Floor, Room.floor_id == Floor.id)
        .filter(
            InspectionRecord.tenant_id == tenant_id,
            InspectionRecord.is_deleted == False,
            InspectionRecord.status == 'finalized',
            InspectionRecord.started_at >= cutoff,
            Floor.building_id == building_id,
        )
        .group_by(Floor.id, Floor.number, Floor.label, week_label)
        .order_by(Floor.number, week_label)
        .all()
    )

    return [
        {
            'floor_id': r.floor_id,
            'floor_number': r.floor_number,
            'floor_label': r.floor_label or f'Floor {r.floor_number}',
            'week': r.week_label,
            'total': r.total,
            'avg_score': round(float(r.avg_score or 0), 1),
        }
        for r in results
    ]


def inspection_trends_by_club(tenant_id, weeks=12):
    """Inspection trends by club affiliation (rooms occupied by club members)."""
    cutoff = utcnow() - timedelta(weeks=weeks)
    week_label = func.strftime('%Y-%W', InspectionRecord.started_at).label('week_label')

    from backend.models.location import Occupancy

    results = (
        db.session.query(
            Club.id.label('club_id'),
            Club.name.label('club_name'),
            week_label,
            func.count(InspectionRecord.id).label('total'),
            func.avg(InspectionRecord.total_score).label('avg_score'),
            func.sum(sql_case(
                (InspectionRecord.passed == True, 1), else_=0
            )).label('passed'),
        )
        .join(Room, InspectionRecord.room_id == Room.id)
        .join(Occupancy, and_(
            Occupancy.room_id == Room.id,
            Occupancy.is_current == True,
        ))
        .join(Membership, and_(
            Membership.member_id == Occupancy.user_id,
            Membership.status == 'active',
        ))
        .join(Club, Membership.club_id == Club.id)
        .filter(
            InspectionRecord.tenant_id == tenant_id,
            InspectionRecord.is_deleted == False,
            InspectionRecord.status == 'finalized',
            InspectionRecord.started_at >= cutoff,
        )
        .group_by(Club.id, Club.name, week_label)
        .order_by(Club.name, week_label)
        .all()
    )

    return [
        {
            'club_id': r.club_id,
            'club_name': r.club_name,
            'week': r.week_label,
            'total': r.total,
            'avg_score': round(float(r.avg_score or 0), 1),
            'passed': int(r.passed or 0),
        }
        for r in results
    ]


# ---------------------------------------------------------------------------
# 4-week moving averages (SQL via SQLAlchemy)
# ---------------------------------------------------------------------------

def moving_average_by_building(tenant_id, weeks=16):
    """Compute 4-week moving average of inspection scores per building.

    Uses a subquery approach: compute weekly averages, then average over a
    4-week window.
    """
    cutoff = utcnow() - timedelta(weeks=weeks)
    week_label = func.strftime('%Y-%W', InspectionRecord.started_at).label('week_label')

    # Step 1: weekly averages per building
    weekly = (
        db.session.query(
            Building.id.label('building_id'),
            Building.name.label('building_name'),
            week_label,
            func.avg(InspectionRecord.total_score).label('weekly_avg'),
            func.count(InspectionRecord.id).label('weekly_count'),
        )
        .join(Room, InspectionRecord.room_id == Room.id)
        .join(Floor, Room.floor_id == Floor.id)
        .join(Building, Floor.building_id == Building.id)
        .filter(
            InspectionRecord.tenant_id == tenant_id,
            InspectionRecord.is_deleted == False,
            InspectionRecord.status == 'finalized',
            InspectionRecord.started_at >= cutoff,
        )
        .group_by(Building.id, Building.name, week_label)
        .order_by(Building.name, week_label)
        .all()
    )

    # Step 2: compute 4-week moving average in Python (SQLite lacks window functions
    # with ROWS BETWEEN in older versions)
    by_building = {}
    for row in weekly:
        by_building.setdefault(row.building_id, []).append({
            'building_id': row.building_id,
            'building_name': row.building_name,
            'week': row.week_label,
            'weekly_avg': float(row.weekly_avg or 0),
            'weekly_count': row.weekly_count,
        })

    results = []
    for building_id, weeks_data in by_building.items():
        for i, w in enumerate(weeks_data):
            window = weeks_data[max(0, i - 3):i + 1]
            ma = sum(x['weekly_avg'] for x in window) / len(window)
            results.append({
                **w,
                'moving_avg_4w': round(ma, 1),
            })

    return results


# ---------------------------------------------------------------------------
# Top recurring deficiencies
# ---------------------------------------------------------------------------

def top_deficiencies(tenant_id, limit=20, weeks=12):
    """Return the most frequently failed inspection items."""
    cutoff = utcnow() - timedelta(weeks=weeks)

    results = (
        db.session.query(
            TemplateItem.id.label('item_id'),
            TemplateItem.name.label('item_name'),
            func.count(InspectionItemResult.id).label('fail_count'),
            func.avg(InspectionItemResult.score).label('avg_score'),
        )
        .join(TemplateItem, InspectionItemResult.template_item_id == TemplateItem.id)
        .join(InspectionRecord, InspectionItemResult.record_id == InspectionRecord.id)
        .filter(
            InspectionRecord.tenant_id == tenant_id,
            InspectionRecord.is_deleted == False,
            InspectionRecord.status == 'finalized',
            InspectionRecord.started_at >= cutoff,
            InspectionItemResult.score < 1.0,
        )
        .group_by(TemplateItem.id, TemplateItem.name)
        .order_by(func.count(InspectionItemResult.id).desc())
        .limit(limit)
        .all()
    )

    return [
        {
            'item_id': r.item_id,
            'item_name': r.item_name,
            'fail_count': r.fail_count,
            'avg_score': round(float(r.avg_score or 0), 2),
        }
        for r in results
    ]


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------

def generate_csv_data(tenant_id, report_type='building_trends', **kwargs):
    """Generate CSV content as a string for download.

    Supported report_type values:
        - building_trends
        - deficiencies
        - moving_averages
    """
    output = io.StringIO()
    writer = csv.writer(output)

    if report_type == 'building_trends':
        data = inspection_trends_by_building(tenant_id, weeks=kwargs.get('weeks', 12))
        writer.writerow([
            'Building', 'Week', 'Total Inspections', 'Passed', 'Failed', 'Avg Score',
        ])
        for row in data:
            writer.writerow([
                row['building_name'], row['week'], row['total'],
                row['passed'], row['failed'], row['avg_score'],
            ])

    elif report_type == 'deficiencies':
        data = top_deficiencies(tenant_id, limit=kwargs.get('limit', 50))
        writer.writerow(['Item Name', 'Fail Count', 'Avg Score'])
        for row in data:
            writer.writerow([row['item_name'], row['fail_count'], row['avg_score']])

    elif report_type == 'moving_averages':
        data = moving_average_by_building(tenant_id, weeks=kwargs.get('weeks', 16))
        writer.writerow([
            'Building', 'Week', 'Weekly Avg', 'Weekly Count', '4-Week Moving Avg',
        ])
        for row in data:
            writer.writerow([
                row['building_name'], row['week'], row['weekly_avg'],
                row['weekly_count'], row['moving_avg_4w'],
            ])

    else:
        writer.writerow(['Error'])
        writer.writerow([f'Unknown report type: {report_type}'])

    return output.getvalue()


# ---------------------------------------------------------------------------
# PDF export data
# ---------------------------------------------------------------------------

def generate_pdf_data(tenant_id, report_type='building_trends', **kwargs):
    """Generate structured data suitable for PDF rendering.

    Returns a dict with title, headers, rows, and summary suitable for
    a PDF template or library like ReportLab / WeasyPrint.
    """
    if report_type == 'building_trends':
        data = inspection_trends_by_building(tenant_id, weeks=kwargs.get('weeks', 12))
        total_inspections = sum(r['total'] for r in data)
        total_passed = sum(r['passed'] for r in data)
        pass_rate = f'{(total_passed / total_inspections * 100):.1f}%' if total_inspections else 'N/A'
        return {
            'title': 'Inspection Trends by Building',
            'generated_at': utcnow().strftime('%Y-%m-%d %H:%M UTC'),
            'tenant_name': '',
            'summary': [
                {'label': 'Total Inspections', 'value': total_inspections},
                {'label': 'Pass Rate', 'value': pass_rate, 'css_class': 'pass' if total_passed > total_inspections * 0.8 else 'fail'},
            ],
            'sections': [{
                'title': 'Trends by Building',
                'headers': ['Building', 'Week', 'Total', 'Passed', 'Failed', 'Avg Score'],
                'rows': [[r['building_name'], r['week'], r['total'],
                          r['passed'], r['failed'], r['avg_score']] for r in data],
            }],
        }

    elif report_type == 'deficiencies':
        data = top_deficiencies(tenant_id, limit=kwargs.get('limit', 50))
        return {
            'title': 'Top Recurring Deficiencies',
            'generated_at': utcnow().strftime('%Y-%m-%d %H:%M UTC'),
            'tenant_name': '',
            'summary': [
                {'label': 'Deficiency Types', 'value': len(data)},
            ],
            'sections': [{
                'title': 'Ranked Deficiencies',
                'headers': ['Item Name', 'Fail Count', 'Avg Score'],
                'rows': [[r['item_name'], r['fail_count'], r['avg_score']] for r in data],
            }],
        }

    return {
        'title': 'Unknown Report',
        'generated_at': utcnow().strftime('%Y-%m-%d %H:%M UTC'),
        'sections': [],
        'summary': [],
    }


# ---------------------------------------------------------------------------
# ZIP export for risk cases (password-protected)
# ---------------------------------------------------------------------------

def generate_case_export_zip(tenant_id, password=None):
    """Export all risk cases and their history as a ZIP file.

    Includes a cases.csv, a case_history.csv, and an evidence_manifest.csv.
    Optionally password-protected using standard ZIP encryption.
    """
    from backend.models.risk import Case, CaseHistory, EvidenceAttachment

    cases = Case.query.filter_by(tenant_id=tenant_id, is_deleted=False).all()
    history = CaseHistory.query.filter_by(tenant_id=tenant_id, is_deleted=False).all()
    evidence = EvidenceAttachment.query.filter_by(tenant_id=tenant_id, is_deleted=False).all()

    # Build CSV content first, then write to ZIP
    files_to_zip = {}

    buf = io.BytesIO()

    # Use pyzipper for AES-256 encryption when password is requested;
    # fall back to standard zipfile (unencrypted) otherwise.
    if password and HAS_PYZIPPER:
        zf_ctx = pyzipper.AESZipFile(
            buf, 'w', compression=pyzipper.ZIP_DEFLATED,
            encryption=pyzipper.WZ_AES,
        )
        zf_ctx.setpassword(password.encode('utf-8'))
    else:
        zf_ctx = zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED)
        if password and not HAS_PYZIPPER:
            logger.warning('[reporting][zip] pyzipper not installed — '
                           'ZIP will NOT be password-protected. '
                           'Install pyzipper for AES-256 encryption.')

    with zf_ctx as zf:

        # cases.csv
        cases_csv = io.StringIO()
        w = csv.writer(cases_csv)
        w.writerow(['case_number', 'status', 'assigned_to', 'summary', 'resolution',
                     'created_at', 'closed_at'])
        for c in cases:
            w.writerow([c.case_number, c.status,
                        c.assignee.display_name if c.assignee else '',
                        c.summary or '', c.resolution or '',
                        str(c.created_at), str(c.closed_at or '')])
        zf.writestr('cases.csv', cases_csv.getvalue())

        # case_history.csv
        hist_csv = io.StringIO()
        w = csv.writer(hist_csv)
        w.writerow(['case_id', 'action', 'old_status', 'new_status', 'comment',
                     'performed_by', 'created_at'])
        for h in history:
            w.writerow([h.case_id, h.action, h.old_status or '', h.new_status or '',
                        h.comment or '',
                        h.performer.display_name if h.performer else '',
                        str(h.created_at)])
        zf.writestr('case_history.csv', hist_csv.getvalue())

        # evidence_manifest.csv
        ev_csv = io.StringIO()
        w = csv.writer(ev_csv)
        w.writerow(['case_id', 'file_name', 'file_path', 'file_size',
                     'content_type', 'sha256', 'uploaded_by', 'is_archived'])
        for e in evidence:
            w.writerow([e.case_id, e.decrypted_file_name, e.decrypted_file_path,
                        e.file_size or '', e.decrypted_content_type or '',
                        e.decrypted_sha256 or '',
                        e.uploader.display_name if e.uploader else '',
                        e.is_archived])
        zf.writestr('evidence_manifest.csv', ev_csv.getvalue())

        # metadata.json
        zf.writestr('metadata.json', json.dumps({
            'exported_at': utcnow().isoformat(),
            'tenant_id': tenant_id,
            'total_cases': len(cases),
            'total_history': len(history),
            'total_evidence': len(evidence),
        }, indent=2))

    logger.info(f'[reporting][zip] Exported {len(cases)} cases, '
                f'{len(history)} history, {len(evidence)} evidence')
    return buf.getvalue()
