"""Import service: CSV preview, validation, and commit for bulk data imports."""
import json
from datetime import date

from flask import g

from backend.extensions import db
from backend.models.system import ImportJob, ImportRowError
from backend.utils.csv_utils import parse_csv
from backend.middleware.tenant_middleware import tenant_query
from backend.logging import get_logger

logger = get_logger('import_service')

EXPECTED_HEADERS = {
    'members': ['student_id', 'display_name', 'email', 'phone', 'emergency_contact'],
    'clubs': ['name', 'description', 'founded_date', 'status'],
    'rooms': ['building', 'floor', 'number', 'capacity', 'room_type'],
}

REQUIRED_FIELDS = {
    'members': ['student_id', 'display_name', 'email'],
    'clubs': ['name'],
    'rooms': ['building', 'number'],
}


# ---------------------------------------------------------------------------
# Row-level validators
# ---------------------------------------------------------------------------

def _validate_member_row(row, row_num):
    errors = []
    for field in REQUIRED_FIELDS['members']:
        if not row.get(field, '').strip():
            errors.append({'row': row_num, 'field': field, 'message': f'{field} is required'})
    email = row.get('email', '').strip()
    if email and '@' not in email:
        errors.append({'row': row_num, 'field': 'email', 'message': 'Invalid email format'})
    return errors


def _validate_club_row(row, row_num):
    errors = []
    for field in REQUIRED_FIELDS['clubs']:
        if not row.get(field, '').strip():
            errors.append({'row': row_num, 'field': field, 'message': f'{field} is required'})
    status = row.get('status', '').strip().lower()
    if status and status not in ('active', 'suspended', 'dissolved'):
        errors.append({'row': row_num, 'field': 'status', 'message': 'Status must be active, suspended, or dissolved'})
    fd = row.get('founded_date', '').strip()
    if fd:
        try:
            date.fromisoformat(fd)
        except ValueError:
            errors.append({'row': row_num, 'field': 'founded_date', 'message': 'Date must be YYYY-MM-DD'})
    return errors


def _validate_room_row(row, row_num):
    errors = []
    for field in REQUIRED_FIELDS['rooms']:
        if not row.get(field, '').strip():
            errors.append({'row': row_num, 'field': field, 'message': f'{field} is required'})
    cap = row.get('capacity', '').strip()
    if cap:
        try:
            int(cap)
        except ValueError:
            errors.append({'row': row_num, 'field': 'capacity', 'message': 'Capacity must be an integer'})
    return errors


_VALIDATORS = {
    'members': _validate_member_row,
    'clubs': _validate_club_row,
    'rooms': _validate_room_row,
}


# ---------------------------------------------------------------------------
# Preview — parse, validate, stash rows for commit
# ---------------------------------------------------------------------------

def preview_csv(file_content, entity_type, tenant_id, user_id, file_name='upload.csv'):
    """Parse CSV, validate every row, persist ImportJob with stashed row data.

    Returns dict with: job_id, headers, rows, row_errors, global_errors, total, error_count
    """
    if entity_type not in EXPECTED_HEADERS:
        return {'job_id': None, 'headers': [], 'rows': [], 'row_errors': {},
                'global_errors': [f'Unknown entity type: {entity_type}'],
                'total': 0, 'error_count': 0}

    expected = EXPECTED_HEADERS[entity_type]
    headers, rows, parse_errors = parse_csv(file_content, expected_headers=expected)

    global_errors = [e['message'] for e in parse_errors]
    if global_errors:
        return {'job_id': None, 'headers': headers, 'rows': [], 'row_errors': {},
                'global_errors': global_errors, 'total': 0, 'error_count': 0}

    validator = _VALIDATORS[entity_type]
    row_errors = {}
    all_errors = []
    for i, row in enumerate(rows, start=2):
        errs = validator(row, i)
        if errs:
            row_errors[i] = errs
            all_errors.extend(errs)

    job = ImportJob(
        tenant_id=tenant_id, file_name=file_name, entity_type=entity_type,
        status='preview', total_rows=len(rows), error_rows=len(row_errors),
        imported_by=user_id,
    )
    db.session.add(job)
    db.session.flush()

    for err in all_errors:
        db.session.add(ImportRowError(
            import_job_id=job.id, row_number=err['row'],
            field_name=err.get('field'), error_message=err['message'],
            row_data=json.dumps(rows[err['row'] - 2]) if err['row'] - 2 < len(rows) else None,
        ))

    # Stash ALL rows as JSON on the first error record placeholder for retrieval at commit
    # Using a dedicated ImportRowError with row_number=0 to store the full dataset
    db.session.add(ImportRowError(
        import_job_id=job.id, row_number=0, field_name='__stashed_rows__',
        error_message='Preview row data stash', row_data=json.dumps(rows),
    ))

    db.session.commit()
    logger.info(f'[import][preview] job={job.id} entity={entity_type} rows={len(rows)} errors={len(row_errors)}')

    return {'job_id': job.id, 'headers': headers, 'rows': rows, 'row_errors': row_errors,
            'global_errors': [], 'total': len(rows), 'error_count': len(row_errors)}


# ---------------------------------------------------------------------------
# Commit — actually INSERT rows into the database
# ---------------------------------------------------------------------------

def commit_import(import_job_id, tenant_id, user_id):
    """Insert validated rows from a previewed import job.

    Returns dict with: success, inserted, skipped, errors
    """
    job = tenant_query(ImportJob).filter_by(id=import_job_id).first()
    if not job:
        return {'success': False, 'inserted': 0, 'skipped': 0, 'errors': ['Import job not found.']}
    if job.status not in ('preview', 'pending'):
        return {'success': False, 'inserted': 0, 'skipped': 0, 'errors': [f'Job is already {job.status}.']}

    job.status = 'processing'
    db.session.flush()

    # Retrieve stashed rows
    stash = ImportRowError.query.filter_by(
        import_job_id=job.id, row_number=0, field_name='__stashed_rows__'
    ).first()
    if not stash or not stash.row_data:
        job.status = 'failed'
        db.session.commit()
        return {'success': False, 'inserted': 0, 'skipped': 0,
                'errors': ['No preview data found. Please re-upload the CSV.']}

    rows = json.loads(stash.row_data)
    error_row_nums = {e.row_number for e in job.errors if e.field_name != '__stashed_rows__'}

    inserted = 0
    skipped = 0
    commit_errors = []

    try:
        for i, row in enumerate(rows, start=2):
            if i in error_row_nums:
                skipped += 1
                continue
            try:
                _insert_row(job.entity_type, row, tenant_id, user_id)
                inserted += 1
            except Exception as exc:
                skipped += 1
                commit_errors.append(f'Row {i}: {str(exc)}')
                db.session.add(ImportRowError(
                    import_job_id=job.id, row_number=i,
                    error_message=f'Insert failed: {str(exc)}',
                    row_data=json.dumps(row),
                ))

        from backend.models.base import utcnow
        job.success_rows = inserted
        job.error_rows = skipped
        job.status = 'completed'
        job.completed_at = utcnow()
        db.session.commit()
        logger.info(f'[import][commit] job={job.id} inserted={inserted} skipped={skipped}')

    except Exception as exc:
        db.session.rollback()
        job.status = 'failed'
        db.session.commit()
        logger.error(f'[import][commit] job={job.id} failed: {exc}')
        return {'success': False, 'inserted': 0, 'skipped': 0, 'errors': [str(exc)]}

    return {'success': True, 'inserted': inserted, 'skipped': skipped, 'errors': commit_errors}


def _insert_row(entity_type, row, tenant_id, user_id):
    """Insert a single row into the appropriate table."""
    if entity_type == 'members':
        _insert_member(row, tenant_id, user_id)
    elif entity_type == 'clubs':
        _insert_club(row, tenant_id)
    elif entity_type == 'rooms':
        _insert_room(row, tenant_id)


def _insert_member(row, tenant_id, user_id):
    """Insert a member record (and backing user if needed)."""
    from backend.models.tenancy import User
    from backend.models.club import Member
    import bcrypt

    student_id = row.get('student_id', '').strip()
    display_name = row.get('display_name', '').strip()
    email = row.get('email', '').strip()
    phone = row.get('phone', '').strip()
    emergency_contact = row.get('emergency_contact', '').strip()

    # Check if user with this email already exists
    existing_user = User.query.filter_by(email=email, tenant_id=tenant_id, is_deleted=False).first()
    if existing_user:
        user = existing_user
    else:
        username = email.split('@')[0] if email else f'imported_{student_id}'
        # Avoid duplicate usernames
        base_username = username
        counter = 1
        while User.query.filter_by(username=username).first():
            username = f'{base_username}_{counter}'
            counter += 1

        pw = bcrypt.hashpw('Imported@12345678'.encode(), bcrypt.gensalt(4)).decode()
        user = User(
            tenant_id=tenant_id, username=username, password_hash=pw,
            display_name=display_name, email=email, is_active=True,
            force_password_change=True,
        )
        db.session.add(user)
        db.session.flush()

    # Check if member already exists for this user
    existing_member = Member.query.filter_by(user_id=user.id, tenant_id=tenant_id, is_deleted=False).first()
    if existing_member:
        existing_member.student_id = student_id or existing_member.student_id
        existing_member.phone = phone or existing_member.phone
        existing_member.emergency_contact = emergency_contact or existing_member.emergency_contact
    else:
        db.session.add(Member(
            tenant_id=tenant_id, user_id=user.id, student_id=student_id,
            phone=phone, emergency_contact=emergency_contact,
        ))
    db.session.flush()


def _insert_club(row, tenant_id):
    """Insert a club record."""
    from backend.models.club import Club

    name = row.get('name', '').strip()
    existing = Club.query.filter_by(name=name, tenant_id=tenant_id, is_deleted=False).first()
    if existing:
        raise ValueError(f'Club "{name}" already exists')

    founded = None
    fd = row.get('founded_date', '').strip()
    if fd:
        founded = date.fromisoformat(fd)

    db.session.add(Club(
        tenant_id=tenant_id, name=name,
        description=row.get('description', '').strip() or None,
        founded_date=founded,
        status=row.get('status', 'active').strip().lower() or 'active',
    ))
    db.session.flush()


def _insert_room(row, tenant_id):
    """Insert a room record, resolving building/floor references."""
    from backend.models.location import Building, Floor, Room

    building_code = row.get('building', '').strip()
    floor_num = row.get('floor', '').strip()
    room_number = row.get('number', '').strip()
    capacity = int(row.get('capacity', '2').strip() or '2')
    room_type = row.get('room_type', 'standard').strip() or 'standard'

    building = Building.query.filter_by(code=building_code, tenant_id=tenant_id, is_deleted=False).first()
    if not building:
        raise ValueError(f'Building "{building_code}" not found')

    floor = None
    if floor_num:
        floor = Floor.query.filter_by(
            building_id=building.id, number=int(floor_num), tenant_id=tenant_id, is_deleted=False
        ).first()
        if not floor:
            raise ValueError(f'Floor {floor_num} not found in building {building_code}')

    existing = Room.query.filter_by(
        floor_id=floor.id if floor else None, number=room_number,
        tenant_id=tenant_id, is_deleted=False,
    ).first()
    if existing:
        raise ValueError(f'Room {room_number} already exists on that floor')

    db.session.add(Room(
        tenant_id=tenant_id, floor_id=floor.id if floor else None,
        number=room_number, capacity=capacity, room_type=room_type,
    ))
    db.session.flush()


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

def get_import_history(limit=50):
    return tenant_query(ImportJob).order_by(ImportJob.created_at.desc()).limit(limit).all()
