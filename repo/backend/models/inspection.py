"""Inspection models: Templates, Versions, Cycles, Records, Results, RollCall."""
from backend.extensions import db
from backend.models.base import TenantModel


class InspectionTemplate(TenantModel):
    __tablename__ = 'inspection_template'

    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    category = db.Column(db.String(50), default='hygiene')
    pass_threshold = db.Column(db.Integer, default=85)
    remediation_window_hours = db.Column(db.Integer, default=72)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    versions = db.relationship('TemplateVersion', backref='template', lazy='dynamic',
                               order_by='TemplateVersion.version_number.desc()')


class TemplateVersion(TenantModel):
    __tablename__ = 'template_version'

    template_id = db.Column(db.String(36), db.ForeignKey('inspection_template.id'), nullable=False)
    version_number = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default='draft', nullable=False)  # draft, published
    published_at = db.Column(db.DateTime, nullable=True)
    published_by = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=True)

    items = db.relationship('TemplateItem', backref='version', lazy='dynamic',
                            order_by='TemplateItem.sort_order')

    __table_args__ = (
        db.UniqueConstraint('template_id', 'version_number', name='uq_template_version'),
    )


class TemplateItem(TenantModel):
    __tablename__ = 'template_item'

    version_id = db.Column(db.String(36), db.ForeignKey('template_version.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    weight = db.Column(db.Integer, nullable=False)  # Must sum to 100 across version
    sort_order = db.Column(db.Integer, default=0)
    scoring_criteria = db.Column(db.Text, nullable=True)


class InspectionCycle(TenantModel):
    __tablename__ = 'inspection_cycle'

    name = db.Column(db.String(200), nullable=False)
    template_version_id = db.Column(db.String(36), db.ForeignKey('template_version.id'), nullable=False)
    frequency = db.Column(db.String(20), nullable=False)  # weekly, monthly, custom
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    template_version = db.relationship('TemplateVersion', backref='cycles')
    records = db.relationship('InspectionRecord', backref='cycle', lazy='dynamic')


class InspectionRecord(TenantModel):
    __tablename__ = 'inspection_record'

    cycle_id = db.Column(db.String(36), db.ForeignKey('inspection_cycle.id'), nullable=True)
    template_version_id = db.Column(db.String(36), db.ForeignKey('template_version.id'), nullable=False)
    room_id = db.Column(db.String(36), db.ForeignKey('room.id'), nullable=False)
    inspector_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)

    status = db.Column(db.String(20), default='in_progress', nullable=False)  # in_progress, finalized
    total_score = db.Column(db.Float, nullable=True)
    passed = db.Column(db.Boolean, nullable=True)
    started_at = db.Column(db.DateTime, nullable=False)
    finalized_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)

    # For reinspection linking
    original_record_id = db.Column(db.String(36), db.ForeignKey('inspection_record.id'), nullable=True)
    is_reinspection = db.Column(db.Boolean, default=False, nullable=False)

    inspector = db.relationship('User', backref='inspections', foreign_keys=[inspector_id])
    room = db.relationship('Room', backref='inspections')
    template_version = db.relationship('TemplateVersion', backref='records')
    item_results = db.relationship('InspectionItemResult', backref='record', lazy='dynamic')
    original_record = db.relationship('InspectionRecord', remote_side='InspectionRecord.id',
                                       backref='reinspections')


class InspectionItemResult(TenantModel):
    __tablename__ = 'inspection_item_result'

    record_id = db.Column(db.String(36), db.ForeignKey('inspection_record.id'), nullable=False)
    template_item_id = db.Column(db.String(36), db.ForeignKey('template_item.id'), nullable=False)
    score = db.Column(db.Float, nullable=False)  # 0, 0.5, or 1.0
    notes = db.Column(db.Text, nullable=True)
    photo_path = db.Column(db.String(500), nullable=True)

    template_item = db.relationship('TemplateItem')

    __table_args__ = (
        db.UniqueConstraint('record_id', 'template_item_id', name='uq_item_result'),
    )


class RollCallReason(TenantModel):
    """Configurable absence reason codes per tenant."""
    __tablename__ = 'roll_call_reason'

    code = db.Column(db.String(50), nullable=False)
    label = db.Column(db.String(100), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    sort_order = db.Column(db.Integer, default=0)

    __table_args__ = (
        db.UniqueConstraint('tenant_id', 'code', name='uq_rollcall_reason_code'),
    )


class RollCallRecord(TenantModel):
    __tablename__ = 'roll_call_record'

    floor_id = db.Column(db.String(36), db.ForeignKey('floor.id'), nullable=False)
    user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)
    conductor_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)

    status = db.Column(db.String(20), nullable=False)  # present, absent
    reason_code = db.Column(db.String(50), nullable=True)  # configurable reason codes
    reason_note = db.Column(db.Text, nullable=True)
    recorded_at = db.Column(db.DateTime, nullable=False)

    floor = db.relationship('Floor', backref='roll_calls')
    user = db.relationship('User', foreign_keys=[user_id], backref='roll_call_records')
    conductor = db.relationship('User', foreign_keys=[conductor_id])
