"""Finance blueprint: ledger entries, reversals, invoices."""
from datetime import date

from flask import (
    Blueprint, request, render_template, redirect, url_for, flash, g, make_response,
)

from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.services.finance_service import (
    list_ledger_entries, get_ledger_entry, post_ledger_entry,
    reverse_entry, validate_totals,
    list_invoices, get_invoice, get_invoice_by_number, create_invoice,
)
from backend.utils.htmx import (
    is_htmx_request, htmx_redirect, validation_error_response,
)
from backend.logging import get_logger

logger = get_logger('finance_bp')
finance_bp = Blueprint('finance', __name__, url_prefix='/finance')


def _load_ledger_entry(entry_id, **kwargs):
    """ABAC resource loader for ledger entries."""
    entry = get_ledger_entry(entry_id)
    return {'tenant_id': entry.tenant_id} if entry else None


def _load_invoice(invoice_id=None, **kwargs):
    """ABAC resource loader for invoices."""
    if invoice_id:
        inv = get_invoice(invoice_id)
        return {'tenant_id': inv.tenant_id} if inv else None
    return None


# ---------------------------------------------------------------------------
# Ledger
# ---------------------------------------------------------------------------

@finance_bp.route('/')
@login_required
@requires_permission('finance.ledger.view')
def ledger():
    page = request.args.get('page', 1, type=int)
    entry_type = request.args.get('type', None)
    invoice_id = request.args.get('invoice_id', None)
    search = request.args.get('search', None)
    logger.info(f'[finance][ledger] page={page} type={entry_type} invoice_id={invoice_id} search={search}')

    pagination = list_ledger_entries(
        page=page, entry_type=entry_type,
        invoice_id=invoice_id, search=search,
    )

    # Compute running totals for the current page
    totals = {'charges': 0, 'payments': 0, 'reversals': 0, 'net': 0}
    for entry in pagination.items:
        if entry.entry_type == 'charge':
            totals['charges'] += entry.amount
        elif entry.entry_type in ('payment', 'refund'):
            totals['payments'] += abs(entry.amount)
        elif entry.entry_type == 'reversal':
            totals['reversals'] += abs(entry.amount)
        totals['net'] += entry.amount

    logger.info(f'[finance][render] ledger.html — count={len(pagination.items)} total={pagination.total} net={totals["net"]}')
    return render_template(
        'finance/ledger.html',
        entries=pagination.items,
        pagination=pagination,
        totals=totals,
        entry_type=entry_type,
        search=search,
    )


@finance_bp.route('/entry', methods=['GET', 'POST'])
@login_required
@requires_permission('finance.ledger.post')
def entry_create():
    if request.method == 'GET':
        import uuid
        invoices = list_invoices(per_page=100).items
        logger.info(f'[finance][entry_create] mode=GET invoices_available={len(invoices)}')
        return render_template('finance/entry_form.html', invoices=invoices,
                               idempotency_key=str(uuid.uuid4()))

    entry_type = request.form.get('entry_type', '').strip()
    amount_str = request.form.get('amount', '').strip()
    invoice_number = request.form.get('invoice_number', '').strip() or None
    receipt_method = request.form.get('receipt_method', '').strip() or None
    effective_date_str = request.form.get('effective_date', '').strip() or None
    idempotency_key = request.form.get('idempotency_key', '').strip() or None
    description = request.form.get('description', '').strip()

    effective_date = None
    if effective_date_str:
        from datetime import datetime
        try:
            effective_date = datetime.strptime(effective_date_str, '%Y-%m-%d').date()
        except ValueError:
            pass  # Fall through — will default to today

    # Resolve invoice_number to invoice_id
    invoice_id = None
    if invoice_number:
        inv = get_invoice_by_number(invoice_number)
        if inv:
            invoice_id = inv.id
        else:
            logger.warning(f'[finance][entry_create] invoice_number={invoice_number} not found, proceeding without link')

    ALLOWED_RECEIPT_METHODS = [None, 'cash', 'check', 'internal_transfer']

    errors = []
    if entry_type not in ('charge', 'payment', 'refund'):
        errors.append('Entry type must be charge, payment, or refund.')
    if receipt_method and receipt_method not in ALLOWED_RECEIPT_METHODS:
        errors.append(f'Receipt method must be one of: cash, check, internal_transfer.')

    amount = None
    try:
        amount = float(amount_str)
        if amount <= 0:
            errors.append('Amount must be positive.')
    except (ValueError, TypeError):
        errors.append('Amount must be a valid number.')

    if errors:
        return validation_error_response(errors)

    # Payments and refunds are stored as negative values
    if entry_type in ('payment', 'refund'):
        amount = -abs(amount)

    logger.info(f'[finance][entry_create] mode=POST type={entry_type} amount={amount} invoice_id={invoice_id}')

    entry, error, duplicate = post_ledger_entry(
        entry_type=entry_type,
        amount=amount,
        posted_by=g.current_user.id,
        invoice_id=invoice_id,
        invoice_number=invoice_number,
        description=description or None,
        receipt_method=receipt_method,
        effective_date=effective_date,
        idempotency_key=idempotency_key,
    )

    if error and duplicate:
        logger.warning(f'[finance][entry_create] duplicate detected: {error}')
        # 409 Conflict with duplicate warning
        resp = make_response(
            render_template(
                'finance/_duplicate_warning.html',
                message=error,
                existing=duplicate,
            ),
            409,
        )
        if is_htmx_request():
            resp.headers['HX-Retarget'] = '#form-errors'
            resp.headers['HX-Reswap'] = 'innerHTML'
        return resp

    if error:
        logger.error(f'[finance][entry_create] error: {error}')
        return validation_error_response([error])

    logger.info(f'[finance][entry_create] posted entry_id={entry.id}')
    flash('Ledger entry posted.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('finance.ledger'))
    return redirect(url_for('finance.ledger'))


@finance_bp.route('/entry/<entry_id>/reverse', methods=['POST'])
@login_required
@requires_permission('finance.ledger.reverse', resource_loader=_load_ledger_entry)
def entry_reverse(entry_id):
    logger.info(f'[finance][entry_reverse] entry_id={entry_id}')
    reason = request.form.get('reason', '').strip()

    reversal, error = reverse_entry(
        original_entry_id=entry_id,
        reversed_by=g.current_user.id,
        reason=reason or None,
    )

    if error:
        logger.error(f'[finance][entry_reverse] error: {error}')
        return validation_error_response([error])

    logger.info(f'[finance][entry_reverse] reversed entry_id={entry_id} reversal_id={reversal.id}')

    if is_htmx_request():
        # Return new row for the reversal entry
        logger.info(f'[finance][render] _entry_row.html — reversal_id={reversal.id}')
        return render_template('finance/_entry_row.html', entry=reversal)

    flash('Entry reversed.', 'success')
    return redirect(url_for('finance.ledger'))


# ---------------------------------------------------------------------------
# Invoices
# ---------------------------------------------------------------------------

@finance_bp.route('/invoices')
@login_required
@requires_permission('finance.invoice.view')
def invoices_list():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', None)
    search = request.args.get('search', None)
    logger.info(f'[finance][invoices_list] page={page} status={status} search={search}')

    pagination = list_invoices(page=page, status=status, search=search)
    logger.info(f'[finance][render] invoices.html — count={len(pagination.items)} total={pagination.total}')
    return render_template(
        'finance/invoices.html',
        invoices=pagination.items,
        pagination=pagination,
        status=status,
        search=search,
    )


@finance_bp.route('/invoices/create', methods=['GET', 'POST'])
@login_required
@requires_permission('finance.invoice.create')
def invoice_create():
    if request.method == 'GET':
        logger.info('[finance][invoice_create] mode=GET rendering form')
        return render_template('finance/invoice_form.html')

    invoice_number = request.form.get('invoice_number', '').strip()
    amount_str = request.form.get('amount', '').strip()
    issued_date_str = request.form.get('issued_date', '').strip()
    due_date_str = request.form.get('due_date', '').strip()
    description = request.form.get('description', '').strip()

    errors = []
    if not invoice_number:
        errors.append('Invoice number is required.')

    amount = None
    try:
        amount = float(amount_str)
        if amount <= 0:
            errors.append('Amount must be positive.')
    except (ValueError, TypeError):
        errors.append('Amount must be a valid number.')

    issued_date = None
    try:
        issued_date = date.fromisoformat(issued_date_str)
    except (ValueError, TypeError):
        errors.append('Issued date is required (YYYY-MM-DD).')

    due_date = None
    if due_date_str:
        try:
            due_date = date.fromisoformat(due_date_str)
        except (ValueError, TypeError):
            errors.append('Due date format must be YYYY-MM-DD.')

    if errors:
        return validation_error_response(errors)

    logger.info(f'[finance][invoice_create] mode=POST number={invoice_number} amount={amount}')

    invoice, error = create_invoice(
        invoice_number=invoice_number,
        amount=amount,
        issued_date=issued_date,
        created_by=g.current_user.id,
        description=description or None,
        due_date=due_date,
    )

    if error:
        logger.error(f'[finance][invoice_create] error: {error}')
        return validation_error_response([error])

    logger.info(f'[finance][invoice_create] created invoice_id={invoice.id} number={invoice.invoice_number}')
    flash(f'Invoice {invoice.invoice_number} created.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('finance.invoices_list'))
    return redirect(url_for('finance.invoices_list'))
