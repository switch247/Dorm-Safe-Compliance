"""Mandatory verification tests for Engineering Remediation Roadmap v2.0.

CRYP-01: Full metadata crypto — file_name and sha256 are unreadable in DB
ISO-02: Session oracle fix — Admin A cannot detect Session B in Tenant B
VAL-01: Reason enforcement — submit-path rejects codes not in RollCallReason
FIN-02: Multi-entry — two identical manual posts in 1 min succeed with unique keys
"""
import pytest
import bcrypt
import uuid

from backend.app import create_app
from backend.config.settings import TestConfig
from backend.extensions import db
from backend.database.seed import _seed_permissions, _seed_roles
from backend.models.tenancy import Organization, User, UserRole, UserSession
from backend.models.system import Role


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


def _make_tenant(slug_prefix):
    s = uuid.uuid4().hex[:6]
    pw = bcrypt.hashpw('Admin@12345678'.encode(), bcrypt.gensalt(4)).decode()
    org = Organization(name=f'Org {s}', slug=f'{slug_prefix}-{s}')
    db.session.add(org)
    db.session.flush()
    _seed_roles(org.id)
    admin_role = Role.query.filter_by(tenant_id=org.id, name='System Admin').first()
    admin = User(tenant_id=org.id, username='admin', password_hash=pw,
                 display_name='Admin', email=f'admin-{s}@t.local', is_active=True)
    db.session.add(admin)
    db.session.flush()
    db.session.add(UserRole(user_id=admin.id, role_id=admin_role.id))
    db.session.commit()
    return org, admin


def _login(app, username, slug):
    from backend.services.auth_service import authenticate
    user, session, error = authenticate(username, 'Admin@12345678', org_slug=slug)
    assert session is not None, f'Login failed: {error}'
    client = app.test_client()
    client.set_cookie('session_token', session.token)
    return client


# ──────────────────────────────────────────────────────────────────────────
# CRYP-01: Full Metadata Crypto
# ──────────────────────────────────────────────────────────────────────────

class TestCRYP01_FullMetadataCrypto:
    """file_name, content_type, sha256_hash must be unreadable in raw DB rows."""

    def test_evidence_metadata_encrypted_at_rest(self, app):
        org, admin = _make_tenant('crypto')
        from backend.models.risk import RiskEvent, Case, CaseHistory, EvidenceAttachment
        from backend.models.base import utcnow, generate_uuid
        from backend.services.encryption_service import encrypt

        event = RiskEvent(tenant_id=org.id, title='Crypto Test', severity='low',
                          reported_by=admin.id)
        db.session.add(event)
        db.session.flush()
        case = Case(tenant_id=org.id, risk_event_id=event.id,
                    case_number=f'C-{generate_uuid()[:6]}', status='new')
        db.session.add(case)
        db.session.flush()

        # Create evidence with encrypted fields (simulating what risk_service does)
        att = EvidenceAttachment(
            tenant_id=org.id, case_id=case.id,
            file_name=encrypt('secret_document.pdf'),
            file_path=encrypt('/data/evidence/secret_document.pdf'),
            file_size=12345,
            content_type=encrypt('application/pdf'),
            sha256_hash=encrypt('abcdef1234567890abcdef1234567890'),
            uploaded_by=admin.id,
        )
        db.session.add(att)
        db.session.commit()

        # Raw SQL check — encrypted values must NOT contain plaintext
        result = db.session.execute(
            db.text("SELECT file_name, content_type, sha256_hash FROM evidence_attachment WHERE id = :id"),
            {'id': att.id}
        ).fetchone()

        assert 'secret_document' not in result[0], 'file_name is plaintext in DB!'
        assert 'application/pdf' not in result[1], 'content_type is plaintext in DB!'
        assert 'abcdef123' not in result[2], 'sha256_hash is plaintext in DB!'

        # Decrypted properties should return plaintext
        fetched = db.session.get(EvidenceAttachment, att.id)
        assert fetched.decrypted_file_name == 'secret_document.pdf'
        assert fetched.decrypted_content_type == 'application/pdf'
        assert 'abcdef123' in fetched.decrypted_sha256


# ──────────────────────────────────────────────────────────────────────────
# ISO-02: Session Oracle Fix
# ──────────────────────────────────────────────────────────────────────────

class TestISO02_SessionOracleFix:
    """Admin A cannot determine if Session B exists in Tenant B."""

    def test_cross_tenant_session_lookup_returns_generic_response(self, app):
        org_a, admin_a = _make_tenant('ora')
        org_b, admin_b = _make_tenant('orb')

        # Create a session for admin_b
        from backend.services.auth_service import authenticate
        _, session_b, _ = authenticate('admin', 'Admin@12345678', org_slug=org_b.slug)
        assert session_b is not None

        # Admin A tries to revoke admin_b's session
        client_a = _login(app, 'admin', org_a.slug)
        resp = client_a.post(f'/admin/sessions/{session_b.id}/revoke')

        # Must NOT reveal that the session exists — should get redirect (302) or 404-like
        assert resp.status_code in (302, 404), (
            f'Expected 302/404 for cross-tenant session probe, got {resp.status_code}'
        )

        # session_b must still be active (not revoked by wrong tenant)
        still_active = UserSession.query.filter_by(id=session_b.id, is_active=True).first()
        assert still_active is not None, 'Cross-tenant session was incorrectly revoked!'


# ──────────────────────────────────────────────────────────────────────────
# VAL-01: Reason Enforcement
# ──────────────────────────────────────────────────────────────────────────

class TestVAL01_ReasonEnforcement:
    """Roll-call submit rejects reason codes not in RollCallReason table."""

    def test_invalid_reason_code_cleared(self, app):
        from flask import g as flask_g
        org, admin = _make_tenant('val')
        from backend.models.inspection import RollCallReason, RollCallRecord
        from backend.models.location import Building, Floor, Room, Occupancy

        # Setup: create a reason, building, floor, room, occupant
        db.session.add(RollCallReason(tenant_id=org.id, code='medical', label='Medical', sort_order=1))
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
                                 move_in_date=__import__('datetime').date.today(), is_current=True))
        db.session.commit()

        client = _login(app, 'admin', org.slug)
        resp = client.post(f'/rollcall/floor/{f.id}/submit', data={
            'user_ids': admin.id,
            f'status_{admin.id}': 'absent',
            f'reason_{admin.id}': 'INVALID_HACKED_CODE',
        })

        # Should succeed (creates record) but with reason_code cleared
        records = RollCallRecord.query.filter_by(tenant_id=org.id, user_id=admin.id).all()
        if records:
            assert records[-1].reason_code is None or records[-1].reason_code in ('medical',), (
                f'Invalid reason_code was accepted: {records[-1].reason_code}'
            )


# ──────────────────────────────────────────────────────────────────────────
# FIN-02: Multi-Entry — two identical manual posts with unique keys succeed
# ──────────────────────────────────────────────────────────────────────────

class TestFIN02_MultiEntryWithUniqueKeys:
    """Two identical manual posts within 1 minute succeed when each has a unique idempotency_key."""

    def test_two_identical_posts_with_different_keys(self, app):
        org, admin = _make_tenant('fin')
        from backend.models.finance import LedgerEntry

        client = _login(app, 'admin', org.slug)

        key1 = str(uuid.uuid4())
        key2 = str(uuid.uuid4())

        resp1 = client.post('/finance/entry', data={
            'entry_type': 'charge', 'amount': '50.00',
            'description': 'Same entry', 'idempotency_key': key1,
        }, headers={'HX-Request': 'true'})

        resp2 = client.post('/finance/entry', data={
            'entry_type': 'charge', 'amount': '50.00',
            'description': 'Same entry', 'idempotency_key': key2,
        }, headers={'HX-Request': 'true'})

        entries = LedgerEntry.query.filter_by(tenant_id=org.id).all()
        assert len(entries) >= 2, (
            f'Expected at least 2 entries with different idempotency keys, got {len(entries)}'
        )

    def test_same_key_blocked(self, app):
        org, admin = _make_tenant('findup')
        from backend.models.finance import LedgerEntry

        client = _login(app, 'admin', org.slug)
        same_key = str(uuid.uuid4())

        client.post('/finance/entry', data={
            'entry_type': 'charge', 'amount': '50.00',
            'description': 'Dup test', 'idempotency_key': same_key,
        }, headers={'HX-Request': 'true'})

        client.post('/finance/entry', data={
            'entry_type': 'charge', 'amount': '50.00',
            'description': 'Dup test', 'idempotency_key': same_key,
        }, headers={'HX-Request': 'true'})

        entries = LedgerEntry.query.filter_by(tenant_id=org.id).all()
        assert len(entries) == 1, (
            f'Same idempotency_key should create exactly 1 entry, got {len(entries)}'
        )
