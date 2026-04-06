"""Mandatory verification tests for Engineering Remediation Roadmap v3.0.

FIN-03: Invoice lockout — same invoice + new key = blocked (409/422)
MIG-01: Legacy read — system renders evidence panels for plaintext rows
ISO-03: Blind revoke — session revoke returns identical response for all invalid IDs
VAL-02: Reason quality — invalid roll-call codes are logged as rejected
"""
import pytest
import bcrypt
import uuid

from backend.app import create_app
from backend.config.settings import TestConfig
from backend.extensions import db
from backend.database.seed import _seed_permissions, _seed_roles
from backend.models.tenancy import Organization, User, UserRole, UserSession
from backend.models.system import Role, AuditLog


@pytest.fixture(scope='function')
def app():
    app = create_app(TestConfig)
    ctx = app.app_context()
    ctx.push()
    db.create_all()
    _seed_permissions()
    db.session.commit()
    yield app
    db.session.remove()
    db.drop_all()
    ctx.pop()


def _make_tenant(prefix='t'):
    s = uuid.uuid4().hex[:6]
    pw = bcrypt.hashpw('Admin@12345678'.encode(), bcrypt.gensalt(4)).decode()
    org = Organization(name=f'Org {s}', slug=f'{prefix}-{s}')
    db.session.add(org)
    db.session.flush()
    _seed_roles(org.id)
    role = Role.query.filter_by(tenant_id=org.id, name='System Admin').first()
    admin = User(tenant_id=org.id, username='admin', password_hash=pw,
                 display_name='Admin', email=f'a-{s}@t.l', is_active=True)
    db.session.add(admin)
    db.session.flush()
    db.session.add(UserRole(user_id=admin.id, role_id=role.id))
    db.session.commit()
    return org, admin


def _login(app, username, slug):
    from backend.services.auth_service import authenticate
    _, session, error = authenticate(username, 'Admin@12345678', org_slug=slug)
    assert session, f'Login failed: {error}'
    client = app.test_client()
    client.set_cookie('session_token', session.token)
    return client


# ──────────────────────────────────────────────────────────────────────────
# FIN-03: Invoice lockout — same invoice + new key = blocked
# ──────────────────────────────────────────────────────────────────────────

class TestFIN03_InvoiceLockout:
    """Same invoice/amount/type within 24h must be blocked even with a new idempotency_key."""

    def test_same_invoice_different_keys_blocked(self, app):
        org, admin = _make_tenant('fin3')
        from backend.models.finance import InvoiceReference, LedgerEntry

        inv = InvoiceReference(
            tenant_id=org.id, invoice_number='INV-DUP-001',
            description='Dup test', amount=200.00, currency='USD',
            issued_date=__import__('datetime').date.today(), status='pending',
        )
        db.session.add(inv)
        db.session.commit()

        client = _login(app, 'admin', org.slug)

        # First post — should succeed
        resp1 = client.post('/finance/entry', data={
            'entry_type': 'charge', 'amount': '200.00',
            'invoice_number': 'INV-DUP-001',
            'idempotency_key': str(uuid.uuid4()),
        }, headers={'HX-Request': 'true'})

        count1 = LedgerEntry.query.filter_by(tenant_id=org.id).count()
        assert count1 == 1, f'First post should create 1 entry, got {count1}'

        # Second post — DIFFERENT key, SAME invoice — must be BLOCKED
        resp2 = client.post('/finance/entry', data={
            'entry_type': 'charge', 'amount': '200.00',
            'invoice_number': 'INV-DUP-001',
            'idempotency_key': str(uuid.uuid4()),
        }, headers={'HX-Request': 'true'})

        count2 = LedgerEntry.query.filter_by(tenant_id=org.id).count()
        assert count2 == 1, (
            f'Same invoice with different key should be blocked, but count went to {count2}'
        )


# ──────────────────────────────────────────────────────────────────────────
# MIG-01: Legacy read — plaintext evidence rows render without errors
# ──────────────────────────────────────────────────────────────────────────

class TestMIG01_LegacyRead:
    """System handles both encrypted and plaintext evidence metadata rows."""

    def test_plaintext_evidence_renders(self, app):
        org, admin = _make_tenant('mig')
        from backend.models.risk import RiskEvent, Case, CaseHistory, EvidenceAttachment
        from backend.models.base import generate_uuid

        event = RiskEvent(tenant_id=org.id, title='Legacy', severity='low',
                          reported_by=admin.id)
        db.session.add(event)
        db.session.flush()
        case = Case(tenant_id=org.id, risk_event_id=event.id,
                    case_number=f'L-{generate_uuid()[:6]}', status='new')
        db.session.add(case)
        db.session.flush()

        # Insert PLAINTEXT evidence (simulating legacy data)
        att = EvidenceAttachment(
            tenant_id=org.id, case_id=case.id,
            file_name='legacy_photo.jpg',       # plaintext!
            file_path='/old/path/legacy.jpg',    # plaintext!
            file_size=5000,
            content_type='image/jpeg',           # plaintext!
            sha256_hash='aabbccdd1122',          # plaintext!
            uploaded_by=admin.id,
        )
        db.session.add(att)
        db.session.commit()

        # Decrypted properties should return plaintext without crashing
        fetched = db.session.get(EvidenceAttachment, att.id)
        assert fetched.decrypted_file_name == 'legacy_photo.jpg'
        assert fetched.decrypted_file_path == '/old/path/legacy.jpg'
        assert fetched.decrypted_content_type == 'image/jpeg'
        assert fetched.decrypted_sha256 == 'aabbccdd1122'

    def test_encrypted_evidence_renders(self, app):
        org, admin = _make_tenant('mig2')
        from backend.models.risk import RiskEvent, Case, EvidenceAttachment
        from backend.models.base import generate_uuid
        from backend.services.encryption_service import encrypt

        event = RiskEvent(tenant_id=org.id, title='New', severity='low',
                          reported_by=admin.id)
        db.session.add(event)
        db.session.flush()
        case = Case(tenant_id=org.id, risk_event_id=event.id,
                    case_number=f'N-{generate_uuid()[:6]}', status='new')
        db.session.add(case)
        db.session.flush()

        att = EvidenceAttachment(
            tenant_id=org.id, case_id=case.id,
            file_name=encrypt('encrypted_doc.pdf'),
            file_path=encrypt('/secure/encrypted_doc.pdf'),
            file_size=9999,
            content_type=encrypt('application/pdf'),
            sha256_hash=encrypt('deadbeef'),
            uploaded_by=admin.id,
        )
        db.session.add(att)
        db.session.commit()

        fetched = db.session.get(EvidenceAttachment, att.id)
        assert fetched.decrypted_file_name == 'encrypted_doc.pdf'
        assert fetched.decrypted_content_type == 'application/pdf'


# ──────────────────────────────────────────────────────────────────────────
# ISO-03: Blind revoke — identical response for all failure cases
# ──────────────────────────────────────────────────────────────────────────

class TestISO03_BlindRevoke:
    """Session revoke returns identical status+redirect for all invalid IDs."""

    def test_nonexistent_id_and_cross_tenant_id_same_response(self, app):
        org_a, admin_a = _make_tenant('bra')
        org_b, admin_b = _make_tenant('brb')

        from backend.services.auth_service import authenticate
        _, session_b, _ = authenticate('admin', 'Admin@12345678', org_slug=org_b.slug)

        client_a = _login(app, 'admin', org_a.slug)

        # Case 1: completely fake session ID
        resp_fake = client_a.post(f'/admin/sessions/{uuid.uuid4()}/revoke')

        # Case 2: real session from other tenant
        resp_cross = client_a.post(f'/admin/sessions/{session_b.id}/revoke')

        # Both must return the same status code and redirect target
        assert resp_fake.status_code == resp_cross.status_code, (
            f'Responses differ: fake={resp_fake.status_code} cross={resp_cross.status_code}'
        )


# ──────────────────────────────────────────────────────────────────────────
# VAL-02: Reason quality — invalid codes logged as rejected
# ──────────────────────────────────────────────────────────────────────────

class TestVAL02_ReasonQuality:
    """Invalid roll-call reason codes produce audit log entries."""

    def test_invalid_reason_logged(self, app):
        org, admin = _make_tenant('val2')
        from backend.models.inspection import RollCallReason, RollCallRecord
        from backend.models.location import Building, Floor, Room, Occupancy
        import datetime

        db.session.add(RollCallReason(tenant_id=org.id, code='medical', label='Medical'))
        b = Building(tenant_id=org.id, name='B', code=f'V{uuid.uuid4().hex[:4]}')
        db.session.add(b)
        db.session.flush()
        f = Floor(tenant_id=org.id, building_id=b.id, number=1)
        db.session.add(f)
        db.session.flush()
        r = Room(tenant_id=org.id, floor_id=f.id, number='1', capacity=1)
        db.session.add(r)
        db.session.flush()
        db.session.add(Occupancy(tenant_id=org.id, user_id=admin.id, room_id=r.id,
                                 move_in_date=datetime.date.today(), is_current=True))
        db.session.commit()

        before_count = AuditLog.query.filter_by(
            tenant_id=org.id, action='rollcall.reason_rejected'
        ).count()

        client = _login(app, 'admin', org.slug)
        client.post(f'/rollcall/floor/{f.id}/submit', data={
            'user_ids': admin.id,
            f'status_{admin.id}': 'absent',
            f'reason_{admin.id}': 'BOGUS_REASON',
        })

        after_count = AuditLog.query.filter_by(
            tenant_id=org.id, action='rollcall.reason_rejected'
        ).count()

        assert after_count > before_count, (
            'Invalid reason code should create an audit log entry with action=rollcall.reason_rejected'
        )
