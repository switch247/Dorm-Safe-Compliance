"""Club service: CRUD for clubs, departments, positions, members, blacklist, tags."""
from datetime import date

from backend.extensions import db
from backend.models.club import (
    Club, ClubDepartment, ClubPosition, Member, Membership,
    MemberTag, ClubTag, Blacklist,
)
from backend.models.base import utcnow
from backend.middleware.tenant_middleware import tenant_query
from backend.services.audit_service import log_action
from backend.logging import get_logger

logger = get_logger('club_service')


# ---------------------------------------------------------------------------
# Club CRUD
# ---------------------------------------------------------------------------

def list_clubs(status=None, search=None):
    """Return a query of clubs for the current tenant."""
    q = tenant_query(Club)
    if status:
        q = q.filter(Club.status == status)
    if search:
        q = q.filter(Club.name.ilike(f'%{search}%'))
    return q.order_by(Club.name)


def get_club(club_id):
    """Fetch a single club by ID within the current tenant."""
    return tenant_query(Club).filter_by(id=club_id).first()


def create_club(tenant_id, user_id, *, name, description=None,
                founded_date=None, advisor_id=None):
    """Create a new club and return it."""
    club = Club(
        tenant_id=tenant_id,
        name=name,
        description=description,
        founded_date=founded_date,
        advisor_id=advisor_id,
        status='active',
    )
    db.session.add(club)
    db.session.flush()
    log_action(tenant_id, user_id, 'club.create',
               resource_type='Club', resource_id=club.id,
               details=f'Created club "{name}"')
    db.session.commit()
    logger.info(f'[club_service][create] club={club.id} name={name}')
    return club


def update_club(club, user_id, **fields):
    """Update club attributes. Only supplied fields are changed."""
    changed = []
    for key in ('name', 'description', 'founded_date', 'advisor_id', 'status'):
        if key in fields and fields[key] is not None:
            old = getattr(club, key)
            setattr(club, key, fields[key])
            if old != fields[key]:
                changed.append(key)
    club.updated_at = utcnow()
    db.session.flush()
    if changed:
        log_action(club.tenant_id, user_id, 'club.update',
                   resource_type='Club', resource_id=club.id,
                   details=f'Updated fields: {", ".join(changed)}')
    db.session.commit()
    return club


def delete_club(club, user_id):
    """Soft-delete a club."""
    club.soft_delete()
    db.session.flush()
    log_action(club.tenant_id, user_id, 'club.delete',
               resource_type='Club', resource_id=club.id)
    db.session.commit()


# ---------------------------------------------------------------------------
# ClubDepartment CRUD
# ---------------------------------------------------------------------------

def list_departments(club_id):
    """Return all departments for a club."""
    return tenant_query(ClubDepartment).filter_by(club_id=club_id).order_by(
        ClubDepartment.name).all()


def get_root_departments(club_id):
    """Return top-level (parentless) departments for a club."""
    return tenant_query(ClubDepartment).filter_by(
        club_id=club_id, parent_id=None
    ).order_by(ClubDepartment.name).all()


def create_department(tenant_id, user_id, club_id, name, parent_id=None):
    """Create a department under a club."""
    dept = ClubDepartment(
        tenant_id=tenant_id,
        club_id=club_id,
        name=name,
        parent_id=parent_id,
    )
    db.session.add(dept)
    db.session.flush()
    log_action(tenant_id, user_id, 'club.department.create',
               resource_type='ClubDepartment', resource_id=dept.id,
               details=f'Department "{name}" in club {club_id}')
    db.session.commit()
    return dept


def delete_department(dept, user_id):
    """Soft-delete a department."""
    dept.soft_delete()
    db.session.flush()
    log_action(dept.tenant_id, user_id, 'club.department.delete',
               resource_type='ClubDepartment', resource_id=dept.id)
    db.session.commit()


def get_department_tree(club_id):
    """Build a nested list representing the department hierarchy.

    Returns a list of dicts: {dept, children: [...]}
    """
    all_depts = list_departments(club_id)
    by_parent = {}
    for d in all_depts:
        by_parent.setdefault(d.parent_id, []).append(d)

    def _build(parent_id):
        nodes = []
        for d in by_parent.get(parent_id, []):
            nodes.append({'dept': d, 'children': _build(d.id)})
        return nodes

    return _build(None)


# ---------------------------------------------------------------------------
# ClubPosition CRUD
# ---------------------------------------------------------------------------

def list_positions(club_id):
    """Return all positions for a club."""
    return tenant_query(ClubPosition).filter_by(club_id=club_id).order_by(
        ClubPosition.level, ClubPosition.name).all()


def create_position(tenant_id, user_id, club_id, name, level=0):
    """Create a position in a club."""
    pos = ClubPosition(
        tenant_id=tenant_id,
        club_id=club_id,
        name=name,
        level=level,
    )
    db.session.add(pos)
    db.session.flush()
    log_action(tenant_id, user_id, 'club.position.create',
               resource_type='ClubPosition', resource_id=pos.id,
               details=f'Position "{name}" in club {club_id}')
    db.session.commit()
    return pos


# ---------------------------------------------------------------------------
# Member management
# ---------------------------------------------------------------------------

def list_members(search=None):
    """Return a query of members for the current tenant."""
    q = tenant_query(Member)
    if search:
        q = q.filter(
            db.or_(
                Member.student_id.ilike(f'%{search}%'),
                Member.phone.ilike(f'%{search}%'),
            )
        )
    return q.order_by(Member.created_at.desc())


def get_member(member_id):
    """Fetch a single member by ID within the current tenant."""
    return tenant_query(Member).filter_by(id=member_id).first()


def create_member(tenant_id, user_id, *, target_user_id, student_id=None,
                  phone=None, emergency_contact=None):
    """Create a member profile for an existing user."""
    member = Member(
        tenant_id=tenant_id,
        user_id=target_user_id,
        student_id=student_id,
        phone=phone,
        emergency_contact=emergency_contact,
    )
    db.session.add(member)
    db.session.flush()
    log_action(tenant_id, user_id, 'member.create',
               resource_type='Member', resource_id=member.id)
    db.session.commit()
    return member


def update_member(member, user_id, **fields):
    """Update member attributes."""
    changed = []
    for key in ('student_id', 'phone', 'emergency_contact'):
        if key in fields:
            old = getattr(member, key)
            setattr(member, key, fields[key])
            if old != fields[key]:
                changed.append(key)
    member.updated_at = utcnow()
    db.session.flush()
    if changed:
        log_action(member.tenant_id, user_id, 'member.update',
                   resource_type='Member', resource_id=member.id,
                   details=f'Updated fields: {", ".join(changed)}')
    db.session.commit()
    return member


# ---------------------------------------------------------------------------
# Membership (add / remove / update)
# ---------------------------------------------------------------------------

def add_membership(tenant_id, user_id, member_id, club_id, *,
                   department_id=None, position_id=None, joined_date=None,
                   status='pending'):
    """Add a member to a club with pending status (requires confirmation)."""
    ms = Membership(
        tenant_id=tenant_id,
        member_id=member_id,
        club_id=club_id,
        club_department_id=department_id,
        club_position_id=position_id,
        joined_date=joined_date or date.today(),
        status=status,
    )
    db.session.add(ms)
    db.session.flush()
    log_action(tenant_id, user_id, 'membership.add',
               resource_type='Membership', resource_id=ms.id,
               details=f'Member {member_id} joined club {club_id}')
    db.session.commit()
    return ms


def remove_membership(membership, user_id):
    """End a membership (set inactive + left_date)."""
    membership.status = 'inactive'
    membership.left_date = date.today()
    membership.updated_at = utcnow()
    db.session.flush()
    log_action(membership.tenant_id, user_id, 'membership.remove',
               resource_type='Membership', resource_id=membership.id)
    db.session.commit()
    return membership


def update_membership(membership, user_id, **fields):
    """Update a membership's position or department."""
    for key in ('club_department_id', 'club_position_id', 'status'):
        if key in fields:
            setattr(membership, key, fields[key])
    membership.updated_at = utcnow()
    db.session.flush()
    log_action(membership.tenant_id, user_id, 'membership.update',
               resource_type='Membership', resource_id=membership.id)
    db.session.commit()
    return membership


def get_club_members(club_id, status=None):
    """Return memberships for a given club."""
    q = tenant_query(Membership).filter_by(club_id=club_id)
    if status:
        q = q.filter(Membership.status == status)
    return q.order_by(Membership.joined_date.desc())


def get_member_memberships(member_id):
    """Return all memberships for a given member."""
    return tenant_query(Membership).filter_by(member_id=member_id).order_by(
        Membership.joined_date.desc())


# ---------------------------------------------------------------------------
# Blacklist management
# ---------------------------------------------------------------------------

def get_club_blacklist(club_id, active_only=True):
    """Return blacklist entries for a club."""
    q = tenant_query(Blacklist).filter_by(club_id=club_id)
    if active_only:
        q = q.filter(Blacklist.is_active == True)
    return q.order_by(Blacklist.created_at.desc())


def add_to_blacklist(tenant_id, user_id, member_id, club_id, reason,
                     expires_at=None):
    """Add a member to a club's blacklist."""
    entry = Blacklist(
        tenant_id=tenant_id,
        member_id=member_id,
        club_id=club_id,
        reason=reason,
        blacklisted_by=user_id,
        expires_at=expires_at,
        is_active=True,
    )
    db.session.add(entry)
    db.session.flush()
    log_action(tenant_id, user_id, 'blacklist.add',
               resource_type='Blacklist', resource_id=entry.id,
               details=f'Member {member_id} blacklisted from club {club_id}')
    db.session.commit()
    return entry


def expire_blacklist(entry, user_id):
    """Deactivate a blacklist entry."""
    entry.is_active = False
    entry.updated_at = utcnow()
    db.session.flush()
    log_action(entry.tenant_id, user_id, 'blacklist.expire',
               resource_type='Blacklist', resource_id=entry.id)
    db.session.commit()
    return entry


def check_blacklist(member_id, club_id):
    """Check whether a member has an active blacklist entry for a club."""
    now = utcnow()
    entry = tenant_query(Blacklist).filter_by(
        member_id=member_id, club_id=club_id, is_active=True
    ).filter(
        db.or_(Blacklist.expires_at.is_(None), Blacklist.expires_at > now)
    ).first()
    return entry is not None


# ---------------------------------------------------------------------------
# Tag management
# ---------------------------------------------------------------------------

def get_club_tags(club_id):
    """Return all tags for a club."""
    return tenant_query(ClubTag).filter_by(club_id=club_id).order_by(
        ClubTag.tag_name).all()


def add_club_tag(tenant_id, user_id, club_id, tag_name):
    """Add a tag to a club (idempotent)."""
    existing = tenant_query(ClubTag).filter_by(
        club_id=club_id, tag_name=tag_name).first()
    if existing:
        return existing
    tag = ClubTag(tenant_id=tenant_id, club_id=club_id, tag_name=tag_name)
    db.session.add(tag)
    db.session.flush()
    log_action(tenant_id, user_id, 'club.tag.add',
               resource_type='ClubTag', resource_id=tag.id,
               details=f'Tag "{tag_name}" on club {club_id}')
    db.session.commit()
    return tag


def remove_club_tag(tag, user_id):
    """Remove a club tag."""
    tag.soft_delete()
    db.session.flush()
    log_action(tag.tenant_id, user_id, 'club.tag.remove',
               resource_type='ClubTag', resource_id=tag.id)
    db.session.commit()


def get_member_tags(member_id):
    """Return all tags for a member."""
    return tenant_query(MemberTag).filter_by(member_id=member_id).order_by(
        MemberTag.tag_name).all()


def add_member_tag(tenant_id, user_id, member_id, tag_name):
    """Add a tag to a member (idempotent)."""
    existing = tenant_query(MemberTag).filter_by(
        member_id=member_id, tag_name=tag_name).first()
    if existing:
        return existing
    tag = MemberTag(tenant_id=tenant_id, member_id=member_id, tag_name=tag_name)
    db.session.add(tag)
    db.session.flush()
    log_action(tenant_id, user_id, 'member.tag.add',
               resource_type='MemberTag', resource_id=tag.id,
               details=f'Tag "{tag_name}" on member {member_id}')
    db.session.commit()
    return tag


def remove_member_tag(tag, user_id):
    """Remove a member tag."""
    tag.soft_delete()
    db.session.flush()
    log_action(tag.tenant_id, user_id, 'member.tag.remove',
               resource_type='MemberTag', resource_id=tag.id)
    db.session.commit()
