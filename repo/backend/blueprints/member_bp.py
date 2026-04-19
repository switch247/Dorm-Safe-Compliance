"""Member blueprint: list, create, detail, update, memberships, tags."""
from datetime import datetime
from flask import Blueprint, request, render_template, redirect, url_for, flash, g

from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.middleware.tenant_middleware import tenant_query
from backend.models.club import Club, ClubDepartment, ClubPosition, Member
from backend.models.tenancy import User
from backend.services import club_service
from backend.utils.htmx import (
    is_htmx_request, htmx_redirect, validation_error_response,
)
from backend.utils.pagination import Pagination
from backend.logging import get_logger

logger = get_logger('member_bp')
member_bp = Blueprint('member', __name__)


# ---------------------------------------------------------------------------
# List members
# ---------------------------------------------------------------------------

@member_bp.route('/', strict_slashes=False)
@member_bp.route('', strict_slashes=False)
@login_required
@requires_permission('club.member.view')
def list():
    search = request.args.get('search', '').strip()
    logger.info(f'[member][list] search={search}')
    query = club_service.list_members(search=search or None)
    pagination = Pagination(query)

    logger.info(f'[member][render] list.html — count={len(pagination.items)} total={pagination.total}')
    return render_template('member/list.html',
                           members=pagination.items,
                           pagination=pagination,
                           search=search)


# ---------------------------------------------------------------------------
# Create member
# ---------------------------------------------------------------------------

@member_bp.route('/create', methods=['GET', 'POST'])
@login_required
@requires_permission('club.member.manage')
def create():
    if request.method == 'GET':
        users = tenant_query(User).filter_by(is_active=True).all()
        logger.info(f'[member][create] mode=GET users_available={len(users)}')
        return render_template('member/form.html', member=None, users=users)

    target_user_id = request.form.get('user_id', '').strip()
    student_id = request.form.get('student_id', '').strip()
    phone = request.form.get('phone', '').strip()
    emergency_contact = request.form.get('emergency_contact', '').strip()

    errors = []
    if not target_user_id:
        errors.append('User is required.')
    if errors:
        return validation_error_response(errors)

    logger.info(f'[member][create] mode=POST user_id={target_user_id}')

    member = club_service.create_member(
        g.tenant_id, g.current_user.id,
        target_user_id=target_user_id,
        student_id=student_id or None,
        phone=phone or None,
        emergency_contact=emergency_contact or None,
    )

    logger.info(f'[member][create] created member_id={member.id}')
    flash('Member created successfully.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('member.detail', id=member.id))
    return redirect(url_for('member.detail', id=member.id))


# ---------------------------------------------------------------------------
# Member detail
# ---------------------------------------------------------------------------

@member_bp.route('/<id>')
@login_required
@requires_permission('club.member.view')
def detail(id):
    logger.info(f'[member][detail] member_id={id}')
    member = club_service.get_member(id)
    if not member:
        logger.warning(f'[member][detail] member not found: {id}')
        flash('Member not found.', 'error')
        return redirect(url_for('member.list'))

    memberships_query = club_service.get_member_memberships(id)
    memberships_pagination = Pagination(memberships_query, per_page=10)
    tags = club_service.get_member_tags(id)
    clubs = tenant_query(Club).filter_by(status='active').all()
    all_departments = tenant_query(ClubDepartment).all()
    all_positions = tenant_query(ClubPosition).all()

    logger.info(f'[member][render] detail.html — member_id={id} memberships={len(memberships_pagination.items)} tags={len(tags)}')
    return render_template('member/detail.html',
                           member=member,
                           memberships=memberships_pagination.items,
                           memberships_pagination=memberships_pagination,
                           tags=tags,
                           clubs=clubs,
                           all_departments=all_departments,
                           all_positions=all_positions)


# ---------------------------------------------------------------------------
# Update member
# ---------------------------------------------------------------------------

@member_bp.route('/<id>/update', methods=['POST'])
@login_required
@requires_permission('club.member.manage')
def update(id):
    logger.info(f'[member][update] member_id={id}')
    member = club_service.get_member(id)
    if not member:
        logger.warning(f'[member][update] member not found: {id}')
        flash('Member not found.', 'error')
        return redirect(url_for('member.list'))

    club_service.update_member(
        member, g.current_user.id,
        student_id=request.form.get('student_id', '').strip() or None,
        phone=request.form.get('phone', '').strip() or None,
        emergency_contact=request.form.get('emergency_contact', '').strip() or None,
    )

    logger.info(f'[member][update] member_id={id} updated successfully')
    flash('Member updated successfully.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('member.detail', id=id))
    return redirect(url_for('member.detail', id=id))


# ---------------------------------------------------------------------------
# Add membership
# ---------------------------------------------------------------------------

@member_bp.route('/<id>/memberships', methods=['POST'])
@login_required
@requires_permission('club.member.manage')
def add_membership(id):
    logger.info(f'[member][add_membership] member_id={id}')
    member = club_service.get_member(id)
    if not member:
        logger.warning(f'[member][add_membership] member not found: {id}')
        flash('Member not found.', 'error')
        return redirect(url_for('member.list'))

    club_id = request.form.get('club_id', '').strip()
    department_id = request.form.get('department_id', '').strip() or None
    position_id = request.form.get('position_id', '').strip() or None
    joined_str = request.form.get('joined_date', '').strip()

    errors = []
    if not club_id:
        errors.append('Club is required.')
    if errors:
        return validation_error_response(errors)

    # Check blacklist
    if club_service.check_blacklist(id, club_id):
        return validation_error_response(
            ['This member is blacklisted from the selected club.'])

    joined_date = None
    if joined_str:
        try:
            joined_date = datetime.strptime(joined_str, '%Y-%m-%d').date()
        except ValueError:
            return validation_error_response(['Invalid date format.'])

    club_service.add_membership(
        g.tenant_id, g.current_user.id,
        member_id=id, club_id=club_id,
        department_id=department_id, position_id=position_id,
        joined_date=joined_date,
    )

    logger.info(f'[member][add_membership] member_id={id} club_id={club_id} added')
    flash('Membership added (pending confirmation).', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('member.detail', id=id))
    return redirect(url_for('member.detail', id=id))


@member_bp.route('/<id>/memberships/<membership_id>/confirm', methods=['POST'])
@login_required
@requires_permission('club.member.manage')
def confirm_membership(id, membership_id):
    """Confirm a pending membership — transitions status to active."""
    logger.info(f'[member][confirm_membership] member={id} membership={membership_id}')
    from backend.models.club import Membership
    ms = tenant_query(Membership).filter_by(id=membership_id, member_id=id).first()
    if not ms:
        flash('Membership not found.', 'error')
        return redirect(url_for('member.detail', id=id))

    if ms.status == 'active':
        flash('Membership is already confirmed.', 'info')
    else:
        ms.status = 'active'
        from backend.extensions import db
        from backend.services.audit_service import log_action
        log_action(g.tenant_id, g.current_user.id, 'membership.confirmed',
                   'membership', ms.id, f'Membership confirmed for club {ms.club_id}')
        db.session.commit()
        logger.info(f'[member][confirm_membership] membership={membership_id} confirmed')
        flash('Membership confirmed.', 'success')

    if is_htmx_request():
        return htmx_redirect(url_for('member.detail', id=id))
    return redirect(url_for('member.detail', id=id))


@member_bp.route('/<id>/memberships/<membership_id>/leave', methods=['POST'])
@login_required
@requires_permission('club.member.manage')
def leave_membership(id, membership_id):
    """Leave a club — sets membership inactive with left_date."""
    logger.info(f'[member][leave_membership] member={id} membership={membership_id}')
    from backend.models.club import Membership
    ms = tenant_query(Membership).filter_by(id=membership_id, member_id=id).first()
    if not ms:
        flash('Membership not found.', 'error')
        return redirect(url_for('member.detail', id=id))

    club_service.remove_membership(ms, g.current_user.id)
    logger.info(f'[member][leave_membership] membership={membership_id} ended')
    flash('Member has left the club.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('member.detail', id=id))
    return redirect(url_for('member.detail', id=id))


# ---------------------------------------------------------------------------
# Manage tags
# ---------------------------------------------------------------------------

@member_bp.route('/<id>/tags', methods=['POST'])
@login_required
@requires_permission('club.member.manage')
def manage_tags(id):
    logger.info(f'[member][manage_tags] member_id={id}')
    member = club_service.get_member(id)
    if not member:
        logger.warning(f'[member][manage_tags] member not found: {id}')
        flash('Member not found.', 'error')
        return redirect(url_for('member.list'))

    action = request.form.get('action', 'add')
    tag_name = request.form.get('tag_name', '').strip()

    if not tag_name:
        return validation_error_response(['Tag name is required.'])

    logger.info(f'[member][manage_tags] member_id={id} action={action} tag={tag_name}')
    if action == 'add':
        club_service.add_member_tag(g.tenant_id, g.current_user.id, id, tag_name)
        flash(f'Tag "{tag_name}" added.', 'success')
    elif action == 'remove':
        from backend.models.club import MemberTag
        tag = tenant_query(MemberTag).filter_by(
            member_id=id, tag_name=tag_name).first()
        if tag:
            club_service.remove_member_tag(tag, g.current_user.id)
            flash(f'Tag "{tag_name}" removed.', 'success')

    if is_htmx_request():
        return htmx_redirect(url_for('member.detail', id=id))
    return redirect(url_for('member.detail', id=id))
