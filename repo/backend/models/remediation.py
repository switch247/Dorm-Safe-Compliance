"""Remediation models: RemediationTask, RemediationHistory."""
from backend.extensions import db
from backend.models.base import TenantModel, utcnow


class RemediationTask(TenantModel):
    __tablename__ = 'remediation_task'

    inspection_record_id = db.Column(db.String(36), db.ForeignKey('inspection_record.id'), nullable=False)
    assigned_to = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=True)
    room_id = db.Column(db.String(36), db.ForeignKey('room.id'), nullable=False)

    status = db.Column(db.String(20), default='open', nullable=False)  # open, in_progress, completed, overdue
    description = db.Column(db.Text, nullable=True)
    due_at = db.Column(db.DateTime, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)

    inspection_record = db.relationship('InspectionRecord', backref='remediation_tasks')
    assignee = db.relationship('User', backref='remediation_tasks', foreign_keys=[assigned_to])
    room = db.relationship('Room', backref='remediation_tasks')
    history = db.relationship('RemediationHistory', backref='task', lazy='dynamic',
                              order_by='RemediationHistory.created_at.desc()')

    @property
    def is_overdue(self):
        if self.status in ('completed',):
            return False
        return utcnow() > self.due_at


class RemediationHistory(TenantModel):
    __tablename__ = 'remediation_history'

    task_id = db.Column(db.String(36), db.ForeignKey('remediation_task.id'), nullable=False)
    action = db.Column(db.String(50), nullable=False)  # created, status_changed, note_added, reassigned
    old_value = db.Column(db.String(200), nullable=True)
    new_value = db.Column(db.String(200), nullable=True)
    note = db.Column(db.Text, nullable=True)
    performed_by = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)

    performer = db.relationship('User')
