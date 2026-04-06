"""Mandatory verification tests from the Engineering Remediation Roadmap v1.0.

SEC-01: RBAC Unification — non-platform users get 403 on /platform routes
FIN-01: Race Condition — concurrent duplicate finance posts blocked by DB constraint
ISO-01: Tenant Boundary — cross-tenant FK injection in risk events blocked
FLOW-01: Auto-Remediation — inspection failure triggers remediation task
ADM-01: Reason CRUD — admin can create custom roll-call reason codes
"""
import pytest
import bcrypt
import uuid

from backend.app import create_app
from backend.config.settings import TestConfig
from backend.extensions import db
from backend.database.seed import _seed_permissions, _seed_roles
from backend.models.tenancy import Organization, User, UserRole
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


@pytest.fixture
def tenant_with_users(app):
    s = uuid.uuid4().hex[:6]
    pw = bcrypt.hashpw('Admin@12345678'.encode(), bcrypt.gensalt(4)).decode()

    org = Organization(name='Test Org', slug=f'test-{s}')
    db.session.add(org)
    db.session.flush()
    _seed_roles(org.id)

    # System Admin — has platform.manage
    admin_role = Role.query.filter_by(tenant_id=org.id, name='System Admin').first()
    admin = User(tenant_id=org.id, username='admin', password_hash=pw,
                 display_name='Admin', email='admin@t.local', is_active=True)
    db.session.add(admin)
    db.session.flush()
    db.session.add(UserRole(user_id=admin.id, role_id=admin_role.id))

    # Standard User — does NOT have platform.manage
    std_role = Role.query.filter_by(tenant_id=org.id, name='Standard User').first()
    user = User(tenant_id=org.id, username='stduser', password_hash=pw,
                display_name='Std User', email='std@t.local', is_active=True)
    db.session.add(user)
    db.session.flush()
    db.session.add(UserRole(user_id=user.id, role_id=std_role.id))

    # Inspector — has inspection perms but NOT platform.manage
    insp_role = Role.query.filter_by(tenant_id=org.id, name='Inspector').first()
    inspector = User(tenant_id=org.id, username='inspector', password_hash=pw,
                     display_name='Inspector', email='insp@t.local', is_active=True)
    db.session.add(inspector)
    db.session.flush()
    db.session.add(UserRole(user_id=inspector.id, role_id=insp_role.id))

    db.session.commit()
    return {'org': org, 'admin': admin, 'user': user, 'inspector': inspector,
            'slug': org.slug}


def _login(app, username, slug):
    from backend.services.auth_service import authenticate
    user, session, error = authenticate(username, 'Admin@12345678', org_slug=slug)
    assert session is not None, f'Login failed for {username}@{slug}: {error}'
    client = app.test_client()
    client.set_cookie('session_token', session.token)
    return client


# ──────────────────────────────────────────────────────────────────────────
# SEC-01: RBAC Unification — non-platform users get 403 on /platform routes
# ──────────────────────────────────────────────────────────────────────────

class TestSEC01_RBACUnification:
    """Non-platform users must receive 403 on /platform/* routes."""

    def test_standard_user_blocked_from_platform(self, app, tenant_with_users):
        t = tenant_with_users
        client = _login(app, 'stduser', t['slug'])
        resp = client.get('/platform/tenants')
        assert resp.status_code == 403

    def test_inspector_blocked_from_platform(self, app, tenant_with_users):
        t = tenant_with_users
        client = _login(app, 'inspector', t['slug'])
        resp = client.get('/platform/tenants')
        assert resp.status_code == 403

    def test_admin_can_access_platform(self, app, tenant_with_users):
        t = tenant_with_users
        client = _login(app, 'admin', t['slug'])
        resp = client.get('/platform/tenants')
        assert resp.status_code == 200


# ──────────────────────────────────────────────────────────────────────────
# FIN-01: Race Condition — DB constraint blocks duplicate finance posts
# ──────────────────────────────────────────────────────────────────────────

class TestFIN01_AtomicIdempotency:
    """Identical finance entries within the same day are blocked atomically."""

    def test_db_constraint_blocks_duplicate(self, app, tenant_with_users):
        t = tenant_with_users
        from backend.models.finance import LedgerEntry
        from backend.models.base import utcnow

        # Insert first entry directly at the DB level to simulate a race
        ref_key = 'test|100.00|charge'
        import hashlib
        day = utcnow().strftime('%Y-%m-%d')
        raw = f'{t["org"].id}|{ref_key}|100.00|{day}'
        dedup = hashlib.sha256(raw.encode()).hexdigest()

        e1 = LedgerEntry(
            tenant_id=t['org'].id, entry_type='charge', amount=100.00,
            reference_key=ref_key, dedup_hash=dedup,
            posted_by=t['admin'].id, posted_at=utcnow(),
        )
        db.session.add(e1)
        db.session.commit()

        # Second entry with identical dedup_hash should fail at DB level
        e2 = LedgerEntry(
            tenant_id=t['org'].id, entry_type='charge', amount=100.00,
            reference_key=ref_key, dedup_hash=dedup,
            posted_by=t['admin'].id, posted_at=utcnow(),
        )
        db.session.add(e2)
        from sqlalchemy.exc import IntegrityError
        with pytest.raises(IntegrityError):
            db.session.flush()
        db.session.rollback()


# ──────────────────────────────────────────────────────────────────────────
# ISO-01: Tenant Boundary — cross-tenant FK injection blocked
# ──────────────────────────────────────────────────────────────────────────

class TestISO01_TenantBoundary:
    """Cross-tenant FK injection in risk events is rejected with 422."""

    def test_cross_tenant_room_injection(self, app, tenant_with_users):
        t = tenant_with_users

        # Create a room in a DIFFERENT tenant
        other_org = Organization(name='Other', slug=f'other-{uuid.uuid4().hex[:6]}')
        db.session.add(other_org)
        db.session.flush()
        from backend.models.location import Building, Floor, Room
        b = Building(tenant_id=other_org.id, name='X', code=f'X{uuid.uuid4().hex[:4]}')
        db.session.add(b)
        db.session.flush()
        f = Floor(tenant_id=other_org.id, building_id=b.id, number=1)
        db.session.add(f)
        db.session.flush()
        r = Room(tenant_id=other_org.id, floor_id=f.id, number='999', capacity=1)
        db.session.add(r)
        db.session.commit()

        client = _login(app, 'admin', t['slug'])
        resp = client.post('/risk/events/create', data={
            'title': 'Injected', 'severity': 'high',
            'room_id': r.id,
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422, f'Expected 422, got {resp.status_code}'


# ──────────────────────────────────────────────────────────────────────────
# FLOW-01: Auto-Remediation — failed inspection triggers remediation
# ──────────────────────────────────────────────────────────────────────────

class TestFLOW01_AutoRemediation:
    """Finalizing a failed inspection auto-creates a remediation task."""

    def test_failed_inspection_creates_remediation(self, app, tenant_with_users):
        t = tenant_with_users
        from backend.models.inspection import (
            InspectionTemplate, TemplateVersion, TemplateItem,
            InspectionRecord, InspectionItemResult,
        )
        from backend.models.remediation import RemediationTask
        from backend.models.location import Building, Floor, Room
        from backend.models.base import utcnow

        # Setup: building/floor/room
        b = Building(tenant_id=t['org'].id, name='B', code=f'B{uuid.uuid4().hex[:4]}')
        db.session.add(b)
        db.session.flush()
        fl = Floor(tenant_id=t['org'].id, building_id=b.id, number=1)
        db.session.add(fl)
        db.session.flush()
        rm = Room(tenant_id=t['org'].id, floor_id=fl.id, number='101', capacity=2)
        db.session.add(rm)
        db.session.flush()

        # Setup: template with one item
        tpl = InspectionTemplate(tenant_id=t['org'].id, name='Test',
                                 pass_threshold=85, remediation_window_hours=72)
        db.session.add(tpl)
        db.session.flush()
        ver = TemplateVersion(tenant_id=t['org'].id, template_id=tpl.id,
                              version_number=1, status='published')
        db.session.add(ver)
        db.session.flush()
        item = TemplateItem(tenant_id=t['org'].id, version_id=ver.id,
                            name='Cleanliness', weight=100, sort_order=0)
        db.session.add(item)
        db.session.flush()

        # Create in-progress inspection and score it as FAIL (0)
        rec = InspectionRecord(
            tenant_id=t['org'].id, template_version_id=ver.id,
            room_id=rm.id, inspector_id=t['inspector'].id,
            status='in_progress', started_at=utcnow(),
        )
        db.session.add(rec)
        db.session.flush()
        db.session.add(InspectionItemResult(
            tenant_id=t['org'].id, record_id=rec.id,
            template_item_id=item.id, score=0.0,
        ))
        db.session.commit()

        # Finalize — set g.tenant_id so tenant_query works
        from flask import g as flask_g
        flask_g.tenant_id = t['org'].id
        flask_g.current_user = t['inspector']

        from backend.services.inspection_service import finalize_inspection
        record, error = finalize_inspection(rec.id, t['inspector'].id)
        assert error is None, f'Finalize failed: {error}'
        assert record.passed is False
        assert record.total_score == 0.0

        # Verify remediation task was auto-created
        tasks = RemediationTask.query.filter_by(
            inspection_record_id=rec.id, tenant_id=t['org'].id
        ).all()
        assert len(tasks) >= 1, 'Remediation task was not auto-created for failed inspection'
        assert tasks[0].status in ('open', 'overdue')


# ──────────────────────────────────────────────────────────────────────────
# ADM-01: Reason CRUD — admin can create custom roll-call reasons
# ──────────────────────────────────────────────────────────────────────────

class TestADM01_ReasonCRUD:
    """Admin can create custom roll-call absence reason codes."""

    def test_create_rollcall_reason(self, app, tenant_with_users):
        t = tenant_with_users
        from backend.models.inspection import RollCallReason

        client = _login(app, 'admin', t['slug'])

        before = RollCallReason.query.filter_by(tenant_id=t['org'].id).count()

        resp = client.post('/admin/rollcall-reasons', data={
            'code': 'jury_duty',
            'label': 'Jury Duty',
            'sort_order': '99',
        })
        assert resp.status_code in (200, 302)

        after = RollCallReason.query.filter_by(tenant_id=t['org'].id).count()
        assert after == before + 1

        reason = RollCallReason.query.filter_by(
            tenant_id=t['org'].id, code='jury_duty'
        ).first()
        assert reason is not None
        assert reason.label == 'Jury Duty'
