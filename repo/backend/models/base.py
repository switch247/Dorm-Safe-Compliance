"""Base model classes with common fields and tenant isolation."""
from datetime import datetime, timezone
from uuid import uuid4

from backend.extensions import db


def generate_uuid():
    return str(uuid4())


def utcnow():
    return datetime.utcnow()


class BaseModel(db.Model):
    """Base for non-tenant-scoped models (e.g., Organization itself)."""
    __abstract__ = True

    id = db.Column(db.String(36), primary_key=True, default=generate_uuid)
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)
    is_deleted = db.Column(db.Boolean, default=False, nullable=False)

    def soft_delete(self):
        self.is_deleted = True
        self.updated_at = utcnow()

    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class TenantModel(BaseModel):
    """Base for all tenant-scoped models. Enforces tenant_id on every row."""
    __abstract__ = True

    tenant_id = db.Column(
        db.String(36),
        db.ForeignKey('organization.id'),
        nullable=False,
        index=True
    )
