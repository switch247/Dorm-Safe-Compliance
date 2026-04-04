"""Import all models so SQLAlchemy registers them."""
from backend.models.base import BaseModel, TenantModel
from backend.models.tenancy import Organization, Department, Position, User, UserSession, UserRole
from backend.models.system import (
    AuditLog, Permission, Role, RolePermission, AttributeRule,
    ImportJob, ImportRowError
)
from backend.models.location import Building, Floor, Room, Bed, Occupancy
from backend.models.inspection import (
    InspectionTemplate, TemplateItem, TemplateVersion,
    InspectionCycle, InspectionRecord, InspectionItemResult,
    RollCallReason, RollCallRecord
)
from backend.models.remediation import RemediationTask, RemediationHistory
from backend.models.club import (
    Club, ClubDepartment, ClubPosition, Member, Membership,
    MemberTag, ClubTag, Blacklist
)
from backend.models.risk import RiskEvent, Case, CaseHistory, EvidenceAttachment
from backend.models.finance import InvoiceReference, LedgerEntry, LedgerLink

__all__ = [
    'BaseModel', 'TenantModel',
    'Organization', 'Department', 'Position', 'User', 'UserSession', 'UserRole',
    'AuditLog', 'Permission', 'Role', 'RolePermission', 'AttributeRule',
    'ImportJob', 'ImportRowError',
    'Building', 'Floor', 'Room', 'Bed', 'Occupancy',
    'InspectionTemplate', 'TemplateItem', 'TemplateVersion',
    'InspectionCycle', 'InspectionRecord', 'InspectionItemResult', 'RollCallRecord',
    'RemediationTask', 'RemediationHistory',
    'Club', 'ClubDepartment', 'ClubPosition', 'Member', 'Membership',
    'MemberTag', 'ClubTag', 'Blacklist',
    'RiskEvent', 'Case', 'CaseHistory', 'EvidenceAttachment',
    'InvoiceReference', 'LedgerEntry', 'LedgerLink',
]
