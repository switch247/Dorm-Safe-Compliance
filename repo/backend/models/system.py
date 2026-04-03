"""System models: AuditLog, Permission, Role, RolePermission, AttributeRule, ImportJob."""
from backend.extensions import db
from backend.models.base import BaseModel, TenantModel, generate_uuid, utcnow


class Permission(BaseModel):
    __tablename__ = 'permission'

    codename = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(500), nullable=True)
    category = db.Column(db.String(50), nullable=True)


class Role(TenantModel):
    __tablename__ = 'role'

    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    is_system = db.Column(db.Boolean, default=False, nullable=False)

    permissions = db.relationship('Permission', secondary='role_permission', backref='roles')

    __table_args__ = (
        db.UniqueConstraint('tenant_id', 'name', name='uq_role_tenant_name'),
    )


class RolePermission(db.Model):
    __tablename__ = 'role_permission'

    id = db.Column(db.String(36), primary_key=True, default=generate_uuid)
    role_id = db.Column(db.String(36), db.ForeignKey('role.id'), nullable=False)
    permission_id = db.Column(db.String(36), db.ForeignKey('permission.id'), nullable=False)

    __table_args__ = (
        db.UniqueConstraint('role_id', 'permission_id', name='uq_role_permission'),
    )


class AttributeRule(TenantModel):
    __tablename__ = 'attribute_rule'

    permission_id = db.Column(db.String(36), db.ForeignKey('permission.id'), nullable=False)
    role_id = db.Column(db.String(36), db.ForeignKey('role.id'), nullable=False)
    attribute_key = db.Column(db.String(100), nullable=False)
    operator = db.Column(db.String(20), nullable=False)  # eq, neq, in, contains
    attribute_value = db.Column(db.String(500), nullable=False)  # supports $user.* variables

    permission = db.relationship('Permission')
    role = db.relationship('Role')


class AuditLog(TenantModel):
    __tablename__ = 'audit_log'

    user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=True)
    action = db.Column(db.String(100), nullable=False)
    resource_type = db.Column(db.String(100), nullable=True)
    resource_id = db.Column(db.String(36), nullable=True)
    details = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)

    user = db.relationship('User', backref='audit_logs')


class ImportJob(TenantModel):
    __tablename__ = 'import_job'

    file_name = db.Column(db.String(500), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)
    total_rows = db.Column(db.Integer, default=0)
    success_rows = db.Column(db.Integer, default=0)
    error_rows = db.Column(db.Integer, default=0)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    imported_by = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)


class ImportRowError(db.Model):
    __tablename__ = 'import_row_error'

    id = db.Column(db.String(36), primary_key=True, default=generate_uuid)
    import_job_id = db.Column(db.String(36), db.ForeignKey('import_job.id'), nullable=False)
    row_number = db.Column(db.Integer, nullable=False)
    field_name = db.Column(db.String(100), nullable=True)
    error_message = db.Column(db.String(500), nullable=False)
    row_data = db.Column(db.Text, nullable=True)

    import_job = db.relationship('ImportJob', backref='errors')
