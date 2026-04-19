"""Club blueprint: list, create, detail, update, departments, blacklist."""
from datetime import datetime
from flask import Blueprint, request, render_template, redirect, url_for, flash, g

from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.middleware.tenant_middleware import tenant_query
from backend.models.club import Club, ClubDepartment, Member
from backend.services import club_service
from backend.utils.htmx import (
    is_htmx_request, htmx_redirect, validation_error_response,
)
from backend.utils.pagination import Pagination
from backend.logging import get_logger

logger = get_logger('club_bp')
club_bp = Blueprint('club', __name__)


# ---------------------------------------------------------------------------
# List clubs
# ---------------------------------------------------------------------------

@club_bp.route('/', strict_slashes=False)
@club_bp.route('', strict_slashes=False)
@login_required
@requires_permission('club.view')
def list():
    search = request.args.get('search', '').strip()
    status = request.args.get('status', '').strip() or None
    logger.info(f'[club][list] search={search} status={status}')
    query = club_service.list_clubs(status=status, search=search or None)
    pagination = Pagination(query)

    logger.info(f'[club][render] list.html — count={len(pagination.items)} total={pagination.total}')
    return render_template('club/list.html',
                           clubs=pagination.items,
                           pagination=pagination,
                           search=search,
                           status=status or '')


# ---------------------------------------------------------------------------
# Create club
# ---------------------------------------------------------------------------

@club_bp.route('/create', methods=['GET', 'POST'])
@login_required
@requires_permission('club.create')
def create():
    if request.method == 'GET':
        logger.info('[club][create] mode=GET rendering form')
        return render_template('club/form.html', club=None)

    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    founded_date_str = request.form.get('founded_date', '').strip()
    advisor_id = request.form.get('advisor_id', '').strip() or None

    errors = []
    if not name:
        errors.append('Club name is required.')
    if errors:
        return validation_error_response(errors)

    founded_date = None
    if founded_date_str:
        try:
            founded_date = datetime.strptime(founded_date_str, '%Y-%m-%d').date()
        except ValueError:
            return validation_error_response(['Invalid date format. Use YYYY-MM-DD.'])

    logger.info(f'[club][create] mode=POST name={name} advisor_id={advisor_id}')

    club = club_service.create_club(
        g.tenant_id, g.current_user.id,
        name=name,
        description=description or None,
        founded_date=founded_date,
        advisor_id=advisor_id,
    )

    logger.info(f'[club][create] created club_id={club.id}')
    flash('Club created successfully.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('club.detail', id=club.id))
    return redirect(url_for('club.detail', id=club.id))


# ---------------------------------------------------------------------------
# Club detail
# ---------------------------------------------------------------------------

@club_bp.route('/<id>')
@login_required
@requires_permission('club.view')
def detail(id):
    logger.info(f'[club][detail] club_id={id}')
    club = club_service.get_club(id)
    if not club:
        logger.warning(f'[club][detail] club not found: {id}')
        flash('Club not found.', 'error')
        return redirect(url_for('club.list'))

    members_query = club_service.get_club_members(id)
    members_pagination = Pagination(members_query, per_page=10)

    departments = club_service.get_department_tree(id)
    blacklist = club_service.get_club_blacklist(id).all()
    tags = club_service.get_club_tags(id)
    positions = club_service.list_positions(id)

    all_members = tenant_query(Member).all()

    logger.info(f'[club][render] detail.html — club_id={id} members={len(members_pagination.items)} departments={len(departments)} blacklist={len(blacklist)}')
    return render_template('club/detail.html',
                           club=club,
                           memberships=members_pagination.items,
                           members_pagination=members_pagination,
                           departments=departments,
                           blacklist=blacklist,
                           tags=tags,
                           positions=positions,
                           all_members=all_members)


# ---------------------------------------------------------------------------
# Update club
# ---------------------------------------------------------------------------

@club_bp.route('/<id>/update', methods=['POST'])
@login_required
@requires_permission('club.update')
def update(id):
    logger.info(f'[club][update] club_id={id}')
    club = club_service.get_club(id)
    if not club:
        logger.warning(f'[club][update] club not found: {id}')
        flash('Club not found.', 'error')
        return redirect(url_for('club.list'))

    name = request.form.get('name', '').strip()
    if not name:
        return validation_error_response(['Club name is required.'])

    founded_date = None
    fd_str = request.form.get('founded_date', '').strip()
    if fd_str:
        try:
            founded_date = datetime.strptime(fd_str, '%Y-%m-%d').date()
        except ValueError:
            return validation_error_response(['Invalid date format.'])

    club_service.update_club(
        club, g.current_user.id,
        name=name,
        description=request.form.get('description', '').strip() or None,
        founded_date=founded_date,
        status=request.form.get('status', 'active'),
        advisor_id=request.form.get('advisor_id', '').strip() or None,
    )

    logger.info(f'[club][update] club_id={id} updated successfully')
    flash('Club updated successfully.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('club.detail', id=id))
    return redirect(url_for('club.detail', id=id))


# ---------------------------------------------------------------------------
# Departments (HTMX partials)
# ---------------------------------------------------------------------------

@club_bp.route('/<id>/departments')
@login_required
@requires_permission('club.view')
def departments(id):
    logger.info(f'[club][departments] club_id={id}')
    club = club_service.get_club(id)
    if not club:
        logger.warning(f'[club][departments] club not found: {id}')
        return 'Club not found', 404

    tree = club_service.get_department_tree(id)
    logger.info(f'[club][render] _department_tree.html — club_id={id} departments={len(tree)}')
    return render_template('club/_department_tree.html',
                           club=club, departments=tree)


@club_bp.route('/<id>/departments', methods=['POST'])
@login_required
@requires_permission('club.update')
def add_department(id):
    logger.info(f'[club][add_department] club_id={id}')
    club = club_service.get_club(id)
    if not club:
        logger.warning(f'[club][add_department] club not found: {id}')
        return 'Club not found', 404

    name = request.form.get('name', '').strip()
    parent_id = request.form.get('parent_id', '').strip() or None

    if not name:
        return validation_error_response(['Department name is required.'])

    club_service.create_department(
        g.tenant_id, g.current_user.id,
        club_id=id, name=name, parent_id=parent_id,
    )

    tree = club_service.get_department_tree(id)
    logger.info(f'[club][render] _department_tree.html — club_id={id} departments={len(tree)}')
    return render_template('club/_department_tree.html',
                           club=club, departments=tree)


# ---------------------------------------------------------------------------
# Blacklist (HTMX partials)
# ---------------------------------------------------------------------------

@club_bp.route('/<id>/blacklist')
@login_required
@requires_permission('club.view')
def blacklist(id):
    logger.info(f'[club][blacklist] club_id={id}')
    club = club_service.get_club(id)
    if not club:
        logger.warning(f'[club][blacklist] club not found: {id}')
        return 'Club not found', 404

    entries = club_service.get_club_blacklist(id).all()
    all_members = tenant_query(Member).all()
    logger.info(f'[club][render] _blacklist_panel.html — club_id={id} entries={len(entries)}')
    return render_template('club/_blacklist_panel.html',
                           club=club, blacklist=entries,
                           all_members=all_members)


@club_bp.route('/<id>/blacklist', methods=['POST'])
@login_required
@requires_permission('club.blacklist.manage')
def add_blacklist(id):
    logger.info(f'[club][add_blacklist] club_id={id}')
    club = club_service.get_club(id)
    if not club:
        logger.warning(f'[club][add_blacklist] club not found: {id}')
        return 'Club not found', 404

    member_id = request.form.get('member_id', '').strip()
    reason = request.form.get('reason', '').strip()
    expires_str = request.form.get('expires_at', '').strip()

    errors = []
    if not member_id:
        errors.append('Member is required.')
    if not reason:
        errors.append('Reason is required.')
    if errors:
        return validation_error_response(errors)

    expires_at = None
    if expires_str:
        try:
            expires_at = datetime.strptime(expires_str, '%Y-%m-%dT%H:%M')
        except ValueError:
            return validation_error_response(['Invalid expiry date format.'])

    club_service.add_to_blacklist(
        g.tenant_id, g.current_user.id,
        member_id=member_id, club_id=id,
        reason=reason, expires_at=expires_at,
    )

    entries = club_service.get_club_blacklist(id).all()
    all_members = tenant_query(Member).all()
    logger.info(f'[club][render] _blacklist_panel.html — club_id={id} entries={len(entries)}')
    return render_template('club/_blacklist_panel.html',
                           club=club, blacklist=entries,
                           all_members=all_members)


# ---------------------------------------------------------------------------
# Members table (HTMX partial)
# ---------------------------------------------------------------------------

@club_bp.route('/<id>/members')
@login_required
@requires_permission('club.view')
def members_table(id):
    logger.info(f'[club][members_table] club_id={id}')
    club = club_service.get_club(id)
    if not club:
        logger.warning(f'[club][members_table] club not found: {id}')
        return 'Club not found', 404

    members_query = club_service.get_club_members(id)
    members_pagination = Pagination(members_query, per_page=10)

    logger.info(f'[club][render] _member_table.html — club_id={id} members={len(members_pagination.items)}')
    return render_template('club/_member_table.html',
                           club=club,
                           memberships=members_pagination.items,
                           members_pagination=members_pagination)
