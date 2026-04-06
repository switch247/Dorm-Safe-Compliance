"""Roll-call blueprint — floor selection, conducting, and history."""
from flask import Blueprint, render_template, request, g, flash, redirect, url_for

from backend.extensions import db
from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.middleware.tenant_middleware import tenant_query
from backend.models.location import Building, Floor, Room, Occupancy
from backend.models.inspection import RollCallRecord, RollCallReason
from backend.models.base import utcnow
from backend.services.audit_service import log_action
from backend.utils.htmx import is_htmx_request, htmx_redirect
from backend.logging import get_logger

logger = get_logger('rollcall')

rollcall_bp = Blueprint('rollcall', __name__, url_prefix='/rollcall')


@rollcall_bp.route('/')
@login_required
@requires_permission('rollcall.conduct')
def index():
    """Floor selection page — grid of buildings with their floors."""
    logger.info('[rollcall][index] loading floor selection')
    buildings = tenant_query(Building).filter_by(
        is_active=True
    ).order_by(Building.name).all()

    building_floors = []
    for building in buildings:
        floors = tenant_query(Floor).filter_by(
            building_id=building.id
        ).order_by(Floor.number).all()
        if floors:
            building_floors.append({
                'building': building,
                'floors': floors,
            })

    logger.info(f'[rollcall][render] index.html — buildings={len(building_floors)}')
    return render_template('rollcall/index.html',
                           building_floors=building_floors)


@rollcall_bp.route('/floor/<floor_id>')
@login_required
@requires_permission('rollcall.conduct')
def conduct(floor_id):
    """List occupants on a floor for roll call."""
    logger.info(f'[rollcall][conduct] floor_id={floor_id}')
    floor = tenant_query(Floor).filter_by(id=floor_id).first_or_404()

    rooms = tenant_query(Room).filter_by(
        floor_id=floor.id,
        is_active=True,
    ).order_by(Room.number).all()

    room_ids = [r.id for r in rooms]

    occupants = []
    if room_ids:
        occ_query = tenant_query(Occupancy).filter(
            Occupancy.room_id.in_(room_ids),
            Occupancy.is_current == True,
        ).all()

        for occ in occ_query:
            occupants.append({
                'occupancy': occ,
                'user': occ.user,
                'room': next((r for r in rooms if r.id == occ.room_id), None),
            })

    occupants.sort(key=lambda o: (
        o['room'].number if o['room'] else '',
        o['user'].last_name if hasattr(o['user'], 'last_name') else '',
    ))

    # Load tenant-configurable reason codes from DB, with system defaults as fallback
    db_reasons = tenant_query(RollCallReason).filter_by(
        is_active=True
    ).order_by(RollCallReason.sort_order).all()

    if db_reasons:
        reason_codes = [{'code': r.code, 'label': r.label} for r in db_reasons]
    else:
        reason_codes = [
            {'code': 'class', 'label': 'In Class'},
            {'code': 'medical', 'label': 'Medical'},
            {'code': 'leave', 'label': 'On Leave'},
            {'code': 'sports', 'label': 'Sports / Activity'},
            {'code': 'unexcused', 'label': 'Unexcused'},
            {'code': 'other', 'label': 'Other'},
        ]

    logger.info(f'[rollcall][render] conduct.html — floor={floor_id} occupants={len(occupants)} reason_codes={len(reason_codes)}')
    return render_template('rollcall/conduct.html',
                           floor=floor,
                           building=floor.building,
                           occupants=occupants,
                           reason_codes=reason_codes)


@rollcall_bp.route('/floor/<floor_id>/submit', methods=['POST'])
@login_required
@requires_permission('rollcall.conduct')
def submit(floor_id):
    """Submit bulk roll call for a floor."""
    logger.info(f'[rollcall][submit] floor_id={floor_id}')
    floor = tenant_query(Floor).filter_by(id=floor_id).first_or_404()
    now = utcnow()
    conductor_id = g.current_user.id
    tenant_id = g.tenant_id

    form = request.form
    user_ids = form.getlist('user_ids')

    if not user_ids:
        flash('No occupants found for this floor.', 'warning')
        return redirect(url_for('rollcall.conduct', floor_id=floor_id))

    # Build the set of valid reason codes for this tenant
    db_reasons = tenant_query(RollCallReason).filter_by(is_active=True).all()
    if db_reasons:
        valid_codes = {r.code for r in db_reasons}
    else:
        valid_codes = {'class', 'medical', 'leave', 'sports', 'unexcused', 'other'}

    records_created = 0
    for user_id in user_ids:
        status = form.get(f'status_{user_id}', 'present')
        reason_code = form.get(f'reason_{user_id}', '') or None
        reason_note = form.get(f'note_{user_id}', '').strip() or None

        if status not in ('present', 'absent'):
            status = 'present'

        if status == 'present':
            reason_code = None
            reason_note = None
        elif reason_code and reason_code not in valid_codes:
            logger.warning(f'[rollcall][submit] Rejected Validation: reason_code={reason_code} '
                           f'not in tenant taxonomy for user={user_id}')
            log_action(tenant_id, conductor_id, 'rollcall.reason_rejected',
                       'roll_call_record', None,
                       f'Invalid reason_code "{reason_code}" rejected for user {user_id}')
            reason_code = None

        record = RollCallRecord(
            tenant_id=tenant_id,
            floor_id=floor.id,
            user_id=user_id,
            conductor_id=conductor_id,
            status=status,
            reason_code=reason_code,
            reason_note=reason_note,
            recorded_at=now,
        )
        db.session.add(record)
        records_created += 1

    db.session.commit()

    log_action(
        tenant_id=tenant_id,
        user_id=conductor_id,
        action='rollcall.submitted',
        resource_type='floor',
        resource_id=floor.id,
        details=f'{records_created} records for floor {floor.label or floor.number}',
    )

    logger.info(f'[rollcall][submit] floor={floor.id} records={records_created} '
                f'conductor={conductor_id}')

    flash(f'Roll call submitted: {records_created} occupants recorded.', 'success')

    if is_htmx_request():
        return htmx_redirect(url_for('rollcall.index'))
    return redirect(url_for('rollcall.index'))


@rollcall_bp.route('/history')
@login_required
@requires_permission('rollcall.conduct')
def history():
    """Roll call history with optional date/floor filters."""
    page = request.args.get('page', 1, type=int)
    per_page = 25
    floor_filter = request.args.get('floor_id', '')
    logger.info(f'[rollcall][history] page={page} floor_filter={floor_filter}')

    query = tenant_query(RollCallRecord).order_by(
        RollCallRecord.recorded_at.desc()
    )

    if floor_filter:
        query = query.filter_by(floor_id=floor_filter)

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    records = pagination.items

    floors = tenant_query(Floor).order_by(Floor.number).all()

    logger.info(f'[rollcall][render] history.html — count={len(records)} total={pagination.total} floors={len(floors)}')
    return render_template('rollcall/history.html',
                           records=records,
                           pagination=pagination,
                           floors=floors,
                           floor_filter=floor_filter)
