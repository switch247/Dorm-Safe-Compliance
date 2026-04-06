"""Risk models: RiskEvent, Case, CaseHistory, EvidenceAttachment."""
from backend.extensions import db
from backend.models.base import TenantModel, generate_uuid, utcnow


CASE_STATUSES = ['new', 'under_review', 'action_required', 'closed']
VALID_TRANSITIONS = {
    'new': ['under_review'],
    'under_review': ['action_required', 'closed'],
    'action_required': ['closed'],
    'closed': [],
}


class RiskEvent(TenantModel):
    __tablename__ = 'risk_event'

    title = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text, nullable=True)
    severity = db.Column(db.String(20), nullable=False)  # low, medium, high, critical
    location = db.Column(db.String(200), nullable=True)
    reported_by = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)
    reported_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    # Entity linkage for traceability
    room_id = db.Column(db.String(36), db.ForeignKey('room.id'), nullable=True)
    member_id = db.Column(db.String(36), db.ForeignKey('member.id'), nullable=True)
    club_id = db.Column(db.String(36), db.ForeignKey('club.id'), nullable=True)

    reporter = db.relationship('User', backref='reported_events')
    linked_room = db.relationship('Room', backref='risk_events', foreign_keys=[room_id])
    linked_member = db.relationship('Member', backref='risk_events', foreign_keys=[member_id])
    linked_club = db.relationship('Club', backref='risk_events', foreign_keys=[club_id])
    cases = db.relationship('Case', backref='risk_event', lazy='dynamic')


class Case(TenantModel):
    __tablename__ = 'case'

    risk_event_id = db.Column(db.String(36), db.ForeignKey('risk_event.id'), nullable=False)
    case_number = db.Column(db.String(50), unique=True, nullable=False)
    status = db.Column(db.String(20), default='new', nullable=False)
    assigned_to = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=True)
    summary = db.Column(db.Text, nullable=True)
    resolution = db.Column(db.Text, nullable=True)
    closed_at = db.Column(db.DateTime, nullable=True)

    assignee = db.relationship('User', backref='assigned_cases', foreign_keys=[assigned_to])
    history = db.relationship('CaseHistory', backref='case', lazy='dynamic',
                              order_by='CaseHistory.created_at')
    evidence = db.relationship('EvidenceAttachment', backref='case', lazy='dynamic')

    def can_transition_to(self, new_status):
        return new_status in VALID_TRANSITIONS.get(self.status, [])


class CaseHistory(TenantModel):
    """IMMUTABLE audit trail — records are never updated or deleted."""
    __tablename__ = 'case_history'

    case_id = db.Column(db.String(36), db.ForeignKey('case.id'), nullable=False)
    action = db.Column(db.String(50), nullable=False)
    old_status = db.Column(db.String(20), nullable=True)
    new_status = db.Column(db.String(20), nullable=True)
    comment = db.Column(db.Text, nullable=True)
    performed_by = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)

    performer = db.relationship('User')


class EvidenceAttachment(TenantModel):
    """Metadata only — file stored on local filesystem. Never deleted, only soft-archived.
    All metadata fields (file_name, file_path, content_type, sha256_hash) are encrypted
    at rest. Use the decrypted_* properties to access plaintext values.
    """
    __tablename__ = 'evidence_attachment'

    case_id = db.Column(db.String(36), db.ForeignKey('case.id'), nullable=False)
    file_name = db.Column(db.Text, nullable=False)        # encrypted
    file_path = db.Column(db.Text, nullable=False)         # encrypted
    file_size = db.Column(db.Integer, nullable=True)       # not sensitive
    content_type = db.Column(db.Text, nullable=True)       # encrypted
    sha256_hash = db.Column(db.Text, nullable=True)        # encrypted
    uploaded_by = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)
    is_archived = db.Column(db.Boolean, default=False, nullable=False)

    uploader = db.relationship('User')

    @property
    def decrypted_file_name(self):
        from backend.services.encryption_service import decrypt
        return decrypt(self.file_name) or self.file_name

    @property
    def decrypted_file_path(self):
        from backend.services.encryption_service import decrypt
        return decrypt(self.file_path) or self.file_path

    @property
    def decrypted_content_type(self):
        from backend.services.encryption_service import decrypt
        return decrypt(self.content_type) or self.content_type

    @property
    def decrypted_sha256(self):
        from backend.services.encryption_service import decrypt
        return decrypt(self.sha256_hash) or self.sha256_hash
