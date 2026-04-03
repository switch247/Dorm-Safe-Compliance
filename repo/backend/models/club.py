"""Club models: Club, ClubDepartment, ClubPosition, Member, Membership, Tags, Blacklist."""
from backend.extensions import db
from backend.models.base import TenantModel, generate_uuid


class Club(TenantModel):
    __tablename__ = 'club'

    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    founded_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), default='active', nullable=False)  # active, suspended, dissolved
    advisor_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=True)

    advisor = db.relationship('User', backref='advised_clubs')
    departments = db.relationship('ClubDepartment', backref='club', lazy='dynamic')
    positions = db.relationship('ClubPosition', backref='club', lazy='dynamic')
    memberships = db.relationship('Membership', backref='club', lazy='dynamic')
    tags = db.relationship('ClubTag', backref='club', lazy='dynamic')


class ClubDepartment(TenantModel):
    __tablename__ = 'club_department'

    club_id = db.Column(db.String(36), db.ForeignKey('club.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    parent_id = db.Column(db.String(36), db.ForeignKey('club_department.id'), nullable=True)

    children = db.relationship('ClubDepartment',
                               backref=db.backref('parent', remote_side='ClubDepartment.id'),
                               lazy='dynamic')


class ClubPosition(TenantModel):
    __tablename__ = 'club_position'

    club_id = db.Column(db.String(36), db.ForeignKey('club.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    level = db.Column(db.Integer, default=0)


class Member(TenantModel):
    __tablename__ = 'member'

    user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)
    student_id = db.Column(db.String(50), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    emergency_contact = db.Column(db.String(200), nullable=True)

    user = db.relationship('User', backref='member_profile')
    tags = db.relationship('MemberTag', backref='member', lazy='dynamic')
    memberships = db.relationship('Membership', backref='member', lazy='dynamic')


class Membership(TenantModel):
    __tablename__ = 'membership'

    member_id = db.Column(db.String(36), db.ForeignKey('member.id'), nullable=False)
    club_id = db.Column(db.String(36), db.ForeignKey('club.id'), nullable=False)
    club_department_id = db.Column(db.String(36), db.ForeignKey('club_department.id'), nullable=True)
    club_position_id = db.Column(db.String(36), db.ForeignKey('club_position.id'), nullable=True)
    joined_date = db.Column(db.Date, nullable=False)
    left_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), default='active', nullable=False)  # active, inactive, expelled

    club_department = db.relationship('ClubDepartment')
    club_position = db.relationship('ClubPosition')


class MemberTag(TenantModel):
    __tablename__ = 'member_tag'

    member_id = db.Column(db.String(36), db.ForeignKey('member.id'), nullable=False)
    tag_name = db.Column(db.String(100), nullable=False)

    __table_args__ = (
        db.UniqueConstraint('member_id', 'tag_name', name='uq_member_tag'),
    )


class ClubTag(TenantModel):
    __tablename__ = 'club_tag'

    club_id = db.Column(db.String(36), db.ForeignKey('club.id'), nullable=False)
    tag_name = db.Column(db.String(100), nullable=False)

    __table_args__ = (
        db.UniqueConstraint('club_id', 'tag_name', name='uq_club_tag'),
    )


class Blacklist(TenantModel):
    __tablename__ = 'blacklist'

    member_id = db.Column(db.String(36), db.ForeignKey('member.id'), nullable=False)
    club_id = db.Column(db.String(36), db.ForeignKey('club.id'), nullable=True)
    reason = db.Column(db.Text, nullable=False)
    blacklisted_by = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    member = db.relationship('Member', backref='blacklist_entries')
    club = db.relationship('Club', backref='blacklist_entries')
    blacklister = db.relationship('User')
