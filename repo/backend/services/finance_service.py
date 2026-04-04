"""Finance service: Ledger posting, duplicate detection, reversals, invoice management."""
from datetime import timedelta

from flask import g

from backend.extensions import db
from backend.models.finance import InvoiceReference, LedgerEntry, LedgerLink
from backend.models.base import utcnow
from backend.middleware.tenant_middleware import tenant_query
from backend.services.audit_service import log_action
from backend.logging import get_logger

logger = get_logger('finance')


# ---------------------------------------------------------------------------
# Duplicate detection
# ---------------------------------------------------------------------------

def _build_reference_key(invoice_number, amount, entry_type):
    """Build a canonical reference key for duplicate detection.

    Unique key = tenant_id + invoice_number + amount + type  (within 24 h).
    The tenant_id scope is enforced by the DB unique constraint on
    (tenant_id, reference_key).
    """
    return f'{invoice_number}|{amount:.2f}|{entry_type}'


def _check_duplicate(reference_key, window_hours=24):
    """Return an existing entry if a duplicate reference_key exists within the window."""
    cutoff = utcnow() - timedelta(hours=window_hours)
    return (
        tenant_query(LedgerEntry)
        .filter(
            LedgerEntry.reference_key == reference_key,
            LedgerEntry.posted_at >= cutoff,
        )
        .first()
    )


# ---------------------------------------------------------------------------
# Ledger entry posting (idempotent)
# ---------------------------------------------------------------------------

def post_ledger_entry(
    entry_type, amount, posted_by,
    invoice_id=None, invoice_number=None,
    description=None, reference_key=None,
    receipt_method=None,
):
    """Post a new ledger entry with duplicate detection.

    If a `reference_key` is supplied it is used directly (callers are responsible
    for uniqueness).  Otherwise one is derived from (invoice_number, amount, type).

    Returns (entry, error, duplicate).  If a duplicate is found the third value
    is the existing entry.
    """
    if not reference_key:
        if not invoice_number:
            # Attempt to derive from invoice
            if invoice_id:
                inv = tenant_query(InvoiceReference).filter_by(id=invoice_id).first()
                if inv:
                    invoice_number = inv.invoice_number
            if not invoice_number:
                reference_key = f'manual|{amount:.2f}|{entry_type}|{utcnow().isoformat()}'
            else:
                reference_key = _build_reference_key(invoice_number, amount, entry_type)
        else:
            reference_key = _build_reference_key(invoice_number, amount, entry_type)

    # Idempotency: check if this exact reference_key already exists for tenant
    existing = tenant_query(LedgerEntry).filter_by(reference_key=reference_key).first()
    if existing:
        logger.warning(
            f'[finance][duplicate] reference_key={reference_key} already exists '
            f'(entry {existing.id})'
        )
        return None, 'Duplicate entry detected.', existing

    # Additional 24-hour window check for derived keys
    if invoice_number and not reference_key.startswith('manual|'):
        dup = _check_duplicate(reference_key)
        if dup:
            return None, 'Duplicate entry within 24-hour window.', dup

    # Flag abnormal transactions
    is_abnormal = False
    abnormal_reason = None
    if amount < 0 and entry_type not in ('reversal', 'refund'):
        is_abnormal = True
        abnormal_reason = 'Negative amount on non-reversal entry'
    if entry_type == 'charge' and invoice_id:
        inv = tenant_query(InvoiceReference).filter_by(id=invoice_id).first()
        if inv and abs(float(amount) - float(inv.amount)) > 0.01:
            is_abnormal = True
            abnormal_reason = f'Amount mismatch: entry={amount} invoice={inv.amount}'

    entry = LedgerEntry(
        tenant_id=g.tenant_id,
        invoice_id=invoice_id,
        entry_type=entry_type,
        amount=amount,
        receipt_method=receipt_method,
        description=description,
        reference_key=reference_key,
        is_abnormal=is_abnormal,
        abnormal_reason=abnormal_reason,
        posted_by=posted_by,
        posted_at=utcnow(),
    )
    db.session.add(entry)
    db.session.flush()

    log_action(
        g.tenant_id, posted_by, 'ledger.posted',
        'ledger_entry', entry.id,
        f'{entry_type} ${amount:.2f} ref={reference_key}',
    )
    logger.info(f'[finance][ledger] Posted {entry_type} ${amount:.2f} entry {entry.id}')
    db.session.commit()
    return entry, None, None


# ---------------------------------------------------------------------------
# Reversals (never overwrite originals)
# ---------------------------------------------------------------------------

def reverse_entry(original_entry_id, reversed_by, reason=None):
    """Create a reversal entry linked to the original. Originals are never modified."""
    original = tenant_query(LedgerEntry).filter_by(id=original_entry_id).first()
    if not original:
        return None, 'Original entry not found.'

    # Prevent double-reversal
    existing_reversal = (
        tenant_query(LedgerLink)
        .filter_by(entry_id=original.id, link_type='reversal')
        .first()
    )
    if existing_reversal:
        return None, 'This entry has already been reversed.'

    reversal_ref = f'reversal|{original.reference_key}|{utcnow().isoformat()}'
    reversal = LedgerEntry(
        tenant_id=g.tenant_id,
        invoice_id=original.invoice_id,
        entry_type='reversal',
        amount=-original.amount,
        description=reason or f'Reversal of entry {original.id}',
        reference_key=reversal_ref,
        posted_by=reversed_by,
        posted_at=utcnow(),
    )
    db.session.add(reversal)
    db.session.flush()

    link = LedgerLink(
        tenant_id=g.tenant_id,
        entry_id=original.id,
        linked_entry_id=reversal.id,
        link_type='reversal',
    )
    db.session.add(link)

    log_action(
        g.tenant_id, reversed_by, 'ledger.reversed',
        'ledger_entry', reversal.id,
        f'Reversed entry {original.id} (${original.amount:.2f})',
    )
    logger.info(
        f'[finance][reversal] Entry {original.id} reversed -> {reversal.id}'
    )
    db.session.commit()
    return reversal, None


# ---------------------------------------------------------------------------
# Ledger queries
# ---------------------------------------------------------------------------

def list_ledger_entries(page=1, per_page=25, entry_type=None, invoice_id=None,
                        search=None):
    """List ledger entries with filters."""
    query = tenant_query(LedgerEntry).order_by(LedgerEntry.posted_at.desc())

    if entry_type:
        query = query.filter(LedgerEntry.entry_type == entry_type)
    if invoice_id:
        query = query.filter(LedgerEntry.invoice_id == invoice_id)
    if search:
        query = query.filter(
            db.or_(
                LedgerEntry.description.ilike(f'%{search}%'),
                LedgerEntry.reference_key.ilike(f'%{search}%'),
            )
        )

    return query.paginate(page=page, per_page=per_page, error_out=False)


def get_ledger_entry(entry_id):
    """Get a single ledger entry."""
    return tenant_query(LedgerEntry).filter_by(id=entry_id).first()


def validate_totals(invoice_id):
    """Validate that ledger entries for an invoice balance correctly.

    Returns (charges_total, payments_total, balance, is_balanced).
    """
    entries = (
        tenant_query(LedgerEntry)
        .filter_by(invoice_id=invoice_id)
        .all()
    )

    charges = sum(e.amount for e in entries if e.entry_type in ('charge',))
    payments = sum(e.amount for e in entries if e.entry_type in ('payment', 'refund'))
    reversals = sum(e.amount for e in entries if e.entry_type == 'reversal')

    net = charges + payments + reversals  # payments/reversals are negative
    return {
        'charges': charges,
        'payments': abs(payments),
        'reversals': abs(reversals),
        'net_balance': net,
        'is_balanced': abs(net) < 0.01,
        'entry_count': len(entries),
    }


# ---------------------------------------------------------------------------
# Invoice management
# ---------------------------------------------------------------------------

def list_invoices(page=1, per_page=25, status=None, search=None):
    """List invoices with filters."""
    query = tenant_query(InvoiceReference).order_by(
        InvoiceReference.issued_date.desc()
    )

    if status:
        query = query.filter(InvoiceReference.status == status)
    if search:
        query = query.filter(
            db.or_(
                InvoiceReference.invoice_number.ilike(f'%{search}%'),
                InvoiceReference.description.ilike(f'%{search}%'),
            )
        )

    return query.paginate(page=page, per_page=per_page, error_out=False)


def get_invoice(invoice_id):
    """Get a single invoice."""
    return tenant_query(InvoiceReference).filter_by(id=invoice_id).first()


def get_invoice_by_number(invoice_number):
    """Get an invoice by its number within the current tenant."""
    return tenant_query(InvoiceReference).filter_by(invoice_number=invoice_number).first()


def create_invoice(invoice_number, amount, issued_date, created_by,
                   description=None, due_date=None, currency='USD'):
    """Create a new invoice reference."""
    # Check uniqueness within tenant
    existing = (
        tenant_query(InvoiceReference)
        .filter_by(invoice_number=invoice_number)
        .first()
    )
    if existing:
        return None, f'Invoice number "{invoice_number}" already exists.'

    invoice = InvoiceReference(
        tenant_id=g.tenant_id,
        invoice_number=invoice_number,
        description=description,
        amount=amount,
        currency=currency,
        issued_date=issued_date,
        due_date=due_date,
        status='pending',
    )
    db.session.add(invoice)
    db.session.flush()

    log_action(
        g.tenant_id, created_by, 'invoice.created',
        'invoice_reference', invoice.id,
        f'Invoice #{invoice_number} ${amount:.2f}',
    )
    logger.info(f'[finance][invoice] Created invoice {invoice_number}')
    db.session.commit()
    return invoice, None
