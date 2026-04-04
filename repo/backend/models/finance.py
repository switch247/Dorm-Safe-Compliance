"""Finance models: InvoiceReference, LedgerEntry, LedgerLink (offline ledger only)."""
from backend.extensions import db
from backend.models.base import TenantModel, generate_uuid


class InvoiceReference(TenantModel):
    __tablename__ = 'invoice_reference'

    invoice_number = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    amount = db.Column(db.Numeric(precision=10, scale=2), nullable=False)
    currency = db.Column(db.String(3), default='USD')
    issued_date = db.Column(db.Date, nullable=False)
    due_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), default='pending')  # pending, paid, overdue, cancelled

    entries = db.relationship('LedgerEntry', backref='invoice', lazy='dynamic')

    __table_args__ = (
        db.UniqueConstraint('tenant_id', 'invoice_number', name='uq_invoice_number'),
    )


class LedgerEntry(TenantModel):
    __tablename__ = 'ledger_entry'

    invoice_id = db.Column(db.String(36), db.ForeignKey('invoice_reference.id'), nullable=True)
    entry_type = db.Column(db.String(20), nullable=False)  # charge, payment, refund, reversal
    amount = db.Column(db.Numeric(precision=10, scale=2), nullable=False)
    receipt_method = db.Column(db.String(30), nullable=True)  # cash, check, internal_transfer
    description = db.Column(db.String(500), nullable=True)
    reference_key = db.Column(db.String(200), nullable=False, index=True)
    dedup_hash = db.Column(db.String(64), nullable=True)  # Atomic 24h idempotency
    is_abnormal = db.Column(db.Boolean, default=False, nullable=False)
    abnormal_reason = db.Column(db.String(200), nullable=True)
    effective_date = db.Column(db.Date, nullable=True)  # When the transaction actually occurred
    posted_by = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)
    posted_at = db.Column(db.DateTime, nullable=False)

    poster = db.relationship('User')
    links = db.relationship('LedgerLink', backref='entry',
                            foreign_keys='LedgerLink.entry_id', lazy='dynamic')

    __table_args__ = (
        db.UniqueConstraint('tenant_id', 'dedup_hash', name='uq_ledger_dedup'),
    )


class LedgerLink(TenantModel):
    __tablename__ = 'ledger_link'

    entry_id = db.Column(db.String(36), db.ForeignKey('ledger_entry.id'), nullable=False)
    linked_entry_id = db.Column(db.String(36), db.ForeignKey('ledger_entry.id'), nullable=False)
    link_type = db.Column(db.String(20), nullable=False)  # reversal, refund, correction

    linked_entry = db.relationship('LedgerEntry', foreign_keys=[linked_entry_id])
