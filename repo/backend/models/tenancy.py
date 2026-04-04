"""Tenancy models: Organization, Department, Position, User, UserSession."""
from backend.extensions import db
from backend.models.base import BaseModel, TenantModel, generate_uuid, utcnow


class Organization(BaseModel):
    __tablename__ = 'organization'

    name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    departments = db.relationship('Department', backref='organization', lazy='dynamic')
    positions = db.relationship('Position', backref='organization', lazy='dynamic')
    users = db.relationship('User', backref='organization', lazy='dynamic')


class Department(TenantModel):
    __tablename__ = 'department'

    name = db.Column(db.String(200), nullable=False)
    parent_id = db.Column(db.String(36), db.ForeignKey('department.id'), nullable=True)

    children = db.relationship('Department', backref=db.backref('parent', remote_side='Department.id'), lazy='dynamic')


class Position(TenantModel):
    __tablename__ = 'position'

    name = db.Column(db.String(200), nullable=False)
    level = db.Column(db.Integer, default=0)


class User(TenantModel):
    __tablename__ = 'user'

    username = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(255), nullable=True)

    department_id = db.Column(db.String(36), db.ForeignKey('department.id'), nullable=True)
    position_id = db.Column(db.String(36), db.ForeignKey('position.id'), nullable=True)

    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_locked = db.Column(db.Boolean, default=False, nullable=False)
    locked_until = db.Column(db.DateTime, nullable=True)
    failed_attempts = db.Column(db.Integer, default=0, nullable=False)
    last_failed_at = db.Column(db.DateTime, nullable=True)

    totp_secret_encrypted = db.Column(db.Text, nullable=True)
    totp_enabled = db.Column(db.Boolean, default=False, nullable=False)
    force_password_change = db.Column(db.Boolean, default=False, nullable=False)

    department = db.relationship('Department', backref='users', foreign_keys=[department_id])
    position = db.relationship('Position', backref='users', foreign_keys=[position_id])
    sessions = db.relationship('UserSession', backref='user', lazy='dynamic')
    roles = db.relationship('Role', secondary='user_role', backref='users')

    __table_args__ = (
        db.UniqueConstraint('tenant_id', 'username', name='uq_tenant_username'),
    )


class UserRole(db.Model):
    __tablename__ = 'user_role'

    id = db.Column(db.String(36), primary_key=True, default=generate_uuid)
    user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)
    role_id = db.Column(db.String(36), db.ForeignKey('role.id'), nullable=False)
    assigned_at = db.Column(db.DateTime, default=utcnow)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'role_id', name='uq_user_role'),
    )


class UserSession(db.Model):
    __tablename__ = 'user_session'

    id = db.Column(db.String(36), primary_key=True, default=generate_uuid)
    user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)
    token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    device_info = db.Column(db.String(500), nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)

    created_at = db.Column(db.DateTime, default=utcnow)
    last_activity = db.Column(db.DateTime, default=utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    pending_2fa = db.Column(db.Boolean, default=False, nullable=False)
