## Finance service: Ledger posting, duplicate detection, reversals, invoice management.
import hashlib
from datetime import timedelta

from flask import g
from sqlalchemy.exc import IntegrityError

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
    # Build a canonical reference key for duplicate detection.
    # Unique key = tenant_id + invoice_number + amount + type  (within 24 h).
    # The tenant_id scope is enforced by the DB unique constraint on (tenant_id, reference_key).
    return f'{invoice_number}|{amount:.2f}|{entry_type}'


def _compute_dedup_hash(tenant_id, reference_key, amount):
    # Build a deterministic dedup hash from tenant + reference_key + amount.
    # Uses a calendar-day bucket for DB-level atomic uniqueness. Cross-day
    # boundary duplicates (e.g. 23:59 → 00:01) are caught by the additional
    # _check_duplicate() time-window query that runs before insertion.
    day_bucket = utcnow().strftime('%Y-%m-%d')
    raw = f'{tenant_id}|{reference_key}|{float(amount):.2f}|{day_bucket}'
    return hashlib.sha256(raw.encode()).hexdigest()


def _check_duplicate(reference_key, window_hours=24):
    # Return an existing entry if a duplicate reference_key exists within the window.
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
    receipt_method=None, effective_date=None,
    idempotency_key=None,
):
    # Post a new ledger entry with duplicate detection.
    # Idempotency strategy (priority order):
    # 1. Client-supplied `idempotency_key` — unique per form submission (preferred)
    # 2. Explicit `reference_key` — caller-managed
    # 3. Invoice-derived key — (invoice_number + amount + type)
    # 4. Fallback — auto-generated UUID (no dedup for manual entries without key)
    # Returns (entry, error, duplicate).

    # Ensure both invoice_number and invoice_id are resolved for policy checks and entry creation
    if not invoice_number and invoice_id:
        inv = tenant_query(InvoiceReference).filter_by(id=invoice_id).first()
        if inv:
            invoice_number = inv.invoice_number
    elif not invoice_id and invoice_number:
        inv = tenant_query(InvoiceReference).filter_by(invoice_number=invoice_number).first()
        if inv:
            invoice_id = inv.id

    # ── TIER 1: Business policy — same invoice/amount/type within 24h is ALWAYS blocked ──
    # This checks the actual invoice linkage, NOT the reference_key, so it catches
    # duplicates even when different idempotency keys are used.
    if invoice_number:
        cutoff = utcnow() - timedelta(hours=24)
        inv_for_check = tenant_query(InvoiceReference).filter_by(
            invoice_number=invoice_number
        ).first()
        if inv_for_check:
            biz_dup = (
                tenant_query(LedgerEntry)
                .filter(
                    LedgerEntry.invoice_id == inv_for_check.id,
                    LedgerEntry.entry_type == entry_type,
                    LedgerEntry.amount == amount,
                    LedgerEntry.posted_at >= cutoff,
                )
                .first()
            )
            if biz_dup:
                log_action(g.tenant_id, posted_by, 'ledger.invoice_duplicate_blocked',
                           'ledger_entry', biz_dup.id,
                           f'Invoice policy block: {invoice_number} ${amount} {entry_type}')
                logger.warning(f'[finance][invoice_dup] {invoice_number}/{amount}/{entry_type} exists within 24h')
                return None, 'Duplicate: same invoice/amount/type already posted within 24 hours.', biz_dup

    # ── TIER 2: Request idempotency — same key = retry (return existing) ──
    if idempotency_key:
        reference_key = f'client|{idempotency_key}'
    elif not reference_key:
        if invoice_number:
            reference_key = _build_reference_key(invoice_number, amount, entry_type)
        else:
            from backend.models.base import generate_uuid
            reference_key = f'manual|{generate_uuid()}'

    dup = _check_duplicate(reference_key, window_hours=24)
    if dup:
        log_action(g.tenant_id, posted_by, 'ledger.duplicate_blocked',
                   'ledger_entry', dup.id,
                   f'Blocked duplicate: ref={reference_key} amount={amount}')
        logger.warning(f'[finance][duplicate] reference_key={reference_key} '
                       f'exists within 24h (entry {dup.id})')
        return None, 'Duplicate entry within 24-hour window.', dup

    # Flag abnormal transactions
    is_abnormal = False
    abnormal_reasons = []
    if amount < 0 and entry_type not in ('reversal', 'refund'):
        is_abnormal = True
        abnormal_reasons.append('Negative amount on non-reversal entry')
    if entry_type == 'charge' and invoice_id:
        inv = tenant_query(InvoiceReference).filter_by(id=invoice_id).first()
        if inv and abs(float(amount) - float(inv.amount)) > 0.01:
            is_abnormal = True
            abnormal_reasons.append(f'Amount mismatch: entry={amount} invoice={inv.amount}')
    # Explicit backdated-entry detection: compare effective_date to system time
    now = utcnow()
    if effective_date:
        from datetime import datetime as dt_cls
        eff_dt = dt_cls.combine(effective_date, dt_cls.min.time())
        hours_diff = (now - eff_dt).total_seconds() / 3600
        if hours_diff > 24:
            is_abnormal = True
            abnormal_reasons.append(f'Backdated entry: effective_date={effective_date} '
                                    f'is {hours_diff:.0f}h before current time')

    abnormal_reason = '; '.join(abnormal_reasons) if abnormal_reasons else None

    dedup = _compute_dedup_hash(g.tenant_id, reference_key, amount)

    entry = LedgerEntry(
        tenant_id=g.tenant_id,
        invoice_id=invoice_id,
        entry_type=entry_type,
        amount=amount,
        receipt_method=receipt_method,
        effective_date=effective_date,
        description=description,
        reference_key=reference_key,
        dedup_hash=dedup,
        is_abnormal=is_abnormal,
        abnormal_reason=abnormal_reason,
        posted_by=posted_by,
        posted_at=now,
    )
    db.session.add(entry)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        # Atomic dedup: return the existing entry on constraint violation
        existing = tenant_query(LedgerEntry).filter_by(dedup_hash=dedup).first()
        log_action(g.tenant_id, posted_by, 'ledger.duplicate_blocked',
                   'ledger_entry', existing.id if existing else None,
                   f'Atomic dedup collision: ref={reference_key}')
        logger.warning(f'[finance][atomic_dedup] dedup_hash collision for ref={reference_key}')
        return None, 'Duplicate entry within idempotency window.', existing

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
    # Create a reversal entry linked to the original. Originals are never modified.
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
    # List ledger entries with filters.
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
    # Get a single ledger entry.
    return tenant_query(LedgerEntry).filter_by(id=entry_id).first()


def validate_totals(invoice_id):
    # Validate that ledger entries for an invoice balance correctly.
    # Returns (charges_total, payments_total, balance, is_balanced).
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
    # List invoices with filters.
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
    # Get a single invoice.
    return tenant_query(InvoiceReference).filter_by(id=invoice_id).first()


def get_invoice_by_number(invoice_number):
    # Get an invoice by its number within the current tenant.
    return tenant_query(InvoiceReference).filter_by(invoice_number=invoice_number).first()


def create_invoice(invoice_number, amount, issued_date, created_by,
                   description=None, due_date=None, currency='USD'):
    # Create a new invoice reference.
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
        g.tenant_id,
        created_by,
        'invoice.created',
        'invoice_reference',
        invoice.id,
        f'Invoice #{invoice_number} ${amount:.2f}'
    )
    logger.info(f'[finance][invoice] Created invoice {invoice_number}')
    db.session.commit()
    return invoice, None
