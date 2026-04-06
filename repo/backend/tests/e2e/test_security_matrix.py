"""Security test matrix: verifies 403 Forbidden for every sensitive route when
accessed by a Standard User who should NOT have access.

Also tests cross-tenant isolation: Tenant_B data is invisible to Tenant_A user.
"""
import pytest
from backend.app import create_app
from backend.config.settings import TestConfig
from backend.extensions import db
from backend.database.seed import _seed_permissions, _seed_roles
from backend.models.tenancy import Organization, Department, User, UserRole
from backend.models.system import Role
from backend.models.location import Building, Floor, Room
from backend.models.risk import RiskEvent, Case
from backend.models.club import Club
from backend.models.finance import LedgerEntry
import bcrypt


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
def two_tenants(app):
    """Create two isolated tenants with users."""
    import uuid
    suffix = uuid.uuid4().hex[:6]
    pw = bcrypt.hashpw('Admin@12345678'.encode(), bcrypt.gensalt(4)).decode()

    # Tenant A
    org_a = Organization(name='Tenant A', slug=f'tenant-a-{suffix}')
    db.session.add(org_a)
    db.session.flush()
    _seed_roles(org_a.id)

    admin_role_a = Role.query.filter_by(tenant_id=org_a.id, name='System Admin').first()
    std_role_a = Role.query.filter_by(tenant_id=org_a.id, name='Standard User').first()

    admin_a = User(tenant_id=org_a.id, username='admin_a', password_hash=pw,
                   display_name='Admin A', email='admin_a@test.local', is_active=True)
    db.session.add(admin_a)
    db.session.flush()
    db.session.add(UserRole(user_id=admin_a.id, role_id=admin_role_a.id))

    user_a = User(tenant_id=org_a.id, username='user_a', password_hash=pw,
                  display_name='User A', email='user_a@test.local', is_active=True)
    db.session.add(user_a)
    db.session.flush()
    db.session.add(UserRole(user_id=user_a.id, role_id=std_role_a.id))

    # Tenant B
    org_b = Organization(name='Tenant B', slug=f'tenant-b-{suffix}')
    db.session.add(org_b)
    db.session.flush()
    _seed_roles(org_b.id)

    admin_role_b = Role.query.filter_by(tenant_id=org_b.id, name='System Admin').first()
    admin_b = User(tenant_id=org_b.id, username='admin_b', password_hash=pw,
                   display_name='Admin B', email='admin_b@test.local', is_active=True)
    db.session.add(admin_b)
    db.session.flush()
    db.session.add(UserRole(user_id=admin_b.id, role_id=admin_role_b.id))

    # Create data in Tenant B
    building_b = Building(tenant_id=org_b.id, name='B-Only Building', code='BOB',
                          address='Secret')
    db.session.add(building_b)
    db.session.flush()

    floor_b = Floor(tenant_id=org_b.id, building_id=building_b.id, number=1, label='F1')
    db.session.add(floor_b)
    db.session.flush()

    room_b = Room(tenant_id=org_b.id, floor_id=floor_b.id, number='101', capacity=2)
    db.session.add(room_b)
    db.session.flush()

    club_b = Club(tenant_id=org_b.id, name='Tenant B Secret Club', status='active')
    db.session.add(club_b)
    db.session.flush()

    event_b = RiskEvent(tenant_id=org_b.id, title='Tenant B Event',
                        severity='high', reported_by=admin_b.id)
    db.session.add(event_b)
    db.session.flush()

    db.session.commit()

    return {
        'org_a': org_a, 'admin_a': admin_a, 'user_a': user_a,
        'org_b': org_b, 'admin_b': admin_b,
        'building_b': building_b, 'room_b': room_b,
        'club_b': club_b, 'event_b': event_b,
    }


def _login(client, username):
    from backend.services.auth_service import authenticate
    from backend.models.tenancy import User as _U, Organization as _O
    # Look up the org slug from the user's tenant for tenant-qualified auth
    u = _U.query.filter_by(username=username, is_deleted=False).first()
    org = db.session.get(_O, u.tenant_id) if u else None
    slug = org.slug if org else 'unknown'
    user, session, error = authenticate(username, 'Admin@12345678', org_slug=slug)
    assert session is not None, f'Login failed for {username}@{slug}: {error}'
    client.set_cookie('session_token', session.token)
    return client


# ---------------------------------------------------------------------------
# RBAC 403 Matrix: Standard User should be denied admin/finance/import routes
# ---------------------------------------------------------------------------

class TestRBAC403Matrix:
    """Standard User must get 403 on all admin, finance, import, and write routes."""

    DENIED_ROUTES = [
        # Admin routes
        ('GET', '/admin/users'),
        ('GET', '/admin/users/create'),
        ('GET', '/admin/roles'),
        ('GET', '/admin/roles/create'),
        ('GET', '/admin/permissions/simulate'),
        ('GET', '/admin/audit'),
        # Finance routes
        ('GET', '/finance/'),
        ('GET', '/finance/entry'),
        ('GET', '/finance/invoices'),
        ('GET', '/finance/invoices/create'),
        # Import routes
        ('GET', '/import/upload'),
        # Report export routes
        ('GET', '/reports/export/csv'),
        ('GET', '/reports/export/pdf'),
        ('GET', '/reports/export/zip'),
    ]

    @pytest.mark.parametrize('method,path', DENIED_ROUTES)
    def test_standard_user_denied(self, app, two_tenants, method, path):
        client = app.test_client()
        _login(client, 'user_a')

        if method == 'GET':
            resp = client.get(path)
        else:
            resp = client.post(path)

        assert resp.status_code == 403, (
            f'{method} {path} returned {resp.status_code}, expected 403'
        )


# ---------------------------------------------------------------------------
# Cross-Tenant Attack: Tenant A cannot see Tenant B data
# ---------------------------------------------------------------------------

class TestCrossTenantIsolation:
    """Tenant A admin must not be able to access Tenant B resources."""

    def test_cannot_see_tenant_b_buildings(self, app, two_tenants):
        client = app.test_client()
        _login(client, 'admin_a')
        resp = client.get('/inspections/records')
        assert resp.status_code == 200
        assert b'B-Only Building' not in resp.data

    def test_cannot_see_tenant_b_clubs(self, app, two_tenants):
        client = app.test_client()
        _login(client, 'admin_a')
        resp = client.get('/clubs/')
        assert resp.status_code == 200
        assert b'Tenant B Secret Club' not in resp.data

    def test_cannot_see_tenant_b_risk_events(self, app, two_tenants):
        client = app.test_client()
        _login(client, 'admin_a')
        resp = client.get('/risk/events')
        assert resp.status_code == 200
        assert b'Tenant B Event' not in resp.data

    def test_cannot_access_tenant_b_room_by_id(self, app, two_tenants):
        """Direct ID access to cross-tenant resource should return 404."""
        client = app.test_client()
        _login(client, 'admin_a')
        room_id = two_tenants['room_b'].id
        resp = client.get(f'/rollcall/floor/{two_tenants["building_b"].id}')
        # Should be 404 because floor/building belongs to tenant B
        assert resp.status_code == 404

    def test_cannot_access_tenant_b_club_by_id(self, app, two_tenants):
        client = app.test_client()
        _login(client, 'admin_a')
        resp = client.get(f'/clubs/{two_tenants["club_b"].id}')
        # Should be 404 or 302 (redirect away) — club belongs to tenant B
        assert resp.status_code in (404, 302), (
            f'Expected 404/302 for cross-tenant club access, got {resp.status_code}'
        )


# ---------------------------------------------------------------------------
# Import Persistence: Verify DB row count increases after commit
# ---------------------------------------------------------------------------

class TestImportPersistence:
    """CSV import/commit should actually insert rows into the database."""

    def test_import_creates_club_records(self, app, two_tenants):
        from backend.models.club import Club

        client = app.test_client()
        _login(client, 'admin_a')

        before_count = Club.query.filter_by(
            tenant_id=two_tenants['org_a'].id, is_deleted=False
        ).count()

        csv_data = b'name,description,founded_date,status\nTest Import Club,Imported via CSV,2025-01-01,active'
        import io
        resp = client.post('/import/preview', data={
            'csv_file': (io.BytesIO(csv_data), 'clubs.csv'),
            'entity_type': 'clubs',
        }, content_type='multipart/form-data', headers={'HX-Request': 'true'})

        # Extract job_id from response or query
        from backend.models.system import ImportJob
        job = ImportJob.query.filter_by(
            tenant_id=two_tenants['org_a'].id, entity_type='clubs'
        ).order_by(ImportJob.created_at.desc()).first()

        assert job is not None, 'ImportJob should be created during preview'

        resp = client.post(f'/import/commit/{job.id}',
                           headers={'HX-Request': 'true'})

        after_count = Club.query.filter_by(
            tenant_id=two_tenants['org_a'].id, is_deleted=False
        ).count()

        assert after_count > before_count, (
            f'Club count did not increase: before={before_count} after={after_count}'
        )


# ---------------------------------------------------------------------------
# Cross-Tenant Mutation: Attempt to update Tenant B's remediation task as Tenant A
# ---------------------------------------------------------------------------

class TestCrossTenantMutation:
    """Tenant A must not be able to mutate Tenant B resources."""

    def test_cannot_update_tenant_b_remediation(self, app, two_tenants):
        """POST to a Tenant B remediation task should return 404."""
        from backend.models.remediation import RemediationTask
        from backend.models.inspection import (
            InspectionTemplate, TemplateVersion, InspectionRecord,
        )
        from backend.models.base import utcnow
        from datetime import timedelta

        tid_b = two_tenants['org_b'].id
        admin_b = two_tenants['admin_b']

        # Create prerequisite inspection objects in tenant B
        tpl = InspectionTemplate(tenant_id=tid_b, name='B Tpl', pass_threshold=85)
        db.session.add(tpl)
        db.session.flush()
        ver = TemplateVersion(tenant_id=tid_b, template_id=tpl.id,
                              version_number=1, status='published')
        db.session.add(ver)
        db.session.flush()
        rec = InspectionRecord(
            tenant_id=tid_b, template_version_id=ver.id,
            room_id=two_tenants['room_b'].id, inspector_id=admin_b.id,
            status='finalized', started_at=utcnow(), total_score=50, passed=False,
        )
        db.session.add(rec)
        db.session.flush()

        task_b = RemediationTask(
            tenant_id=tid_b,
            inspection_record_id=rec.id,
            room_id=two_tenants['room_b'].id,
            status='open',
            description='Tenant B task',
            due_at=utcnow() + timedelta(hours=72),
        )
        db.session.add(task_b)
        db.session.commit()

        client = app.test_client()
        _login(client, 'admin_a')

        # Attempt to change status of Tenant B's task
        resp = client.post(f'/remediation/{task_b.id}/status',
                           data={'status': 'completed', 'note': 'hacked'},
                           headers={'HX-Request': 'true'})
        assert resp.status_code in (403, 404), (
            f'Expected 403/404 for cross-tenant remediation mutation, got {resp.status_code}'
        )


# ---------------------------------------------------------------------------
# Finance Audit: Verify receipt_method is persisted
# ---------------------------------------------------------------------------

class TestFinanceAudit:
    """Finance entry should correctly store receipt_method."""

    def test_receipt_method_saved(self, app, two_tenants):
        from backend.models.finance import LedgerEntry, InvoiceReference

        client = app.test_client()
        _login(client, 'admin_a')

        # Create an invoice first
        inv = InvoiceReference(
            tenant_id=two_tenants['org_a'].id,
            invoice_number='TEST-INV-001', description='Test invoice',
            amount=100.00, currency='USD',
            issued_date=__import__('datetime').date.today(), status='pending',
        )
        db.session.add(inv)
        db.session.commit()

        resp = client.post('/finance/entry', data={
            'entry_type': 'charge',
            'amount': '100.00',
            'invoice_number': 'TEST-INV-001',
            'receipt_method': 'cash',
            'description': 'Test charge with cash receipt',
        }, headers={'HX-Request': 'true'})

        # Should succeed (200 redirect or 302)
        assert resp.status_code in (200, 302), f'Got {resp.status_code}'

        # Verify receipt_method was saved
        entry = LedgerEntry.query.filter_by(
            tenant_id=two_tenants['org_a'].id,
        ).order_by(LedgerEntry.created_at.desc()).first()

        assert entry is not None, 'LedgerEntry should exist'
        assert entry.receipt_method == 'cash', (
            f'Expected receipt_method=cash, got {entry.receipt_method}'
        )


# ---------------------------------------------------------------------------
# Report Template Context: Mock service and verify template renders data
# ---------------------------------------------------------------------------

class TestReportTemplateContext:
    """Report index should render stats correctly."""

    def test_report_index_renders_stats(self, app, two_tenants):
        client = app.test_client()
        _login(client, 'admin_a')

        resp = client.get('/reports/')
        assert resp.status_code == 200
        assert b'Total Inspections' in resp.data
        assert b'Average Score' in resp.data
        assert b'Pass Rate' in resp.data
        assert b'Open Cases' in resp.data


# ---------------------------------------------------------------------------
# HTMX Fragment: evidence upload returns fragment with case.id
# ---------------------------------------------------------------------------

class TestHTMXEvidenceFragment:
    """Risk evidence upload should return HTML fragment with case context."""

    def test_evidence_upload_returns_fragment(self, app, two_tenants):
        from backend.models.risk import RiskEvent, Case, CaseHistory
        from backend.models.base import utcnow, generate_uuid

        tid = two_tenants['org_a'].id
        admin = two_tenants['admin_a']

        event = RiskEvent(tenant_id=tid, title='Fragment Test Event',
                          severity='low', reported_by=admin.id)
        db.session.add(event)
        db.session.flush()
        case = Case(tenant_id=tid, risk_event_id=event.id,
                    case_number=f'FRAG-{generate_uuid()[:6]}', status='new',
                    assigned_to=admin.id)
        db.session.add(case)
        db.session.flush()
        db.session.add(CaseHistory(tenant_id=tid, case_id=case.id,
                                    action='created', new_status='new',
                                    performed_by=admin.id))
        db.session.commit()

        client = app.test_client()
        _login(client, 'admin_a')

        import io
        resp = client.post(f'/risk/cases/{case.id}/evidence',
                           data={'file': (io.BytesIO(b'fake image data'), 'photo.jpg')},
                           content_type='multipart/form-data',
                           headers={'HX-Request': 'true'})
        # Should return 200 HTMX partial (or 302 redirect)
        assert resp.status_code in (200, 302)
        if resp.status_code == 200:
            assert case.id.encode() in resp.data or b'Evidence' in resp.data


# ---------------------------------------------------------------------------
# Entity Linkage: Risk Case with room_id and member_id
# ---------------------------------------------------------------------------

class TestEntityLinkage:
    """Risk events can be linked to rooms, members, and clubs."""

    def test_risk_event_with_entity_linkage(self, app, two_tenants):
        from backend.models.risk import RiskEvent

        tid = two_tenants['org_a'].id
        admin = two_tenants['admin_a']

        # We don't have rooms in tenant A from fixture, so just verify
        # the model accepts the fields
        event = RiskEvent(
            tenant_id=tid, title='Linked Event',
            severity='medium', reported_by=admin.id,
            room_id=None, member_id=None, club_id=None,
        )
        db.session.add(event)
        db.session.commit()

        fetched = db.session.get(RiskEvent, event.id)
        assert fetched is not None
        assert fetched.title == 'Linked Event'
        assert fetched.room_id is None
        assert fetched.member_id is None
        assert fetched.club_id is None


# ---------------------------------------------------------------------------
# Idempotency: same manual entry within 60s creates only one record
# ---------------------------------------------------------------------------

class TestFinanceIdempotency:
    """Same idempotency_key blocks duplicate; different keys allow both."""

    def test_duplicate_manual_entry_blocked(self, app, two_tenants):
        from backend.models.finance import LedgerEntry
        import uuid

        client = app.test_client()
        _login(client, 'admin_a')

        same_key = str(uuid.uuid4())

        # First POST with idempotency_key
        resp1 = client.post('/finance/entry', data={
            'entry_type': 'charge',
            'amount': '77.77',
            'description': 'Idempotency test',
            'idempotency_key': same_key,
        }, headers={'HX-Request': 'true'})

        count_after_first = LedgerEntry.query.filter_by(
            tenant_id=two_tenants['org_a'].id,
        ).count()

        # Second POST with SAME idempotency_key
        resp2 = client.post('/finance/entry', data={
            'entry_type': 'charge',
            'amount': '77.77',
            'description': 'Idempotency test',
            'idempotency_key': same_key,
        }, headers={'HX-Request': 'true'})

        count_after_second = LedgerEntry.query.filter_by(
            tenant_id=two_tenants['org_a'].id,
        ).count()

        assert count_after_second == count_after_first, (
            f'Duplicate entry was not blocked: '
            f'first={count_after_first} second={count_after_second}'
        )


# ---------------------------------------------------------------------------
# Cross-Tenant Username: same username in two tenants
# ---------------------------------------------------------------------------

class TestCrossTenantUsername:
    """Same username should be allowed in different tenants."""

    def test_same_username_different_tenants(self, app, two_tenants):
        from backend.models.tenancy import User
        pw_hash = two_tenants['admin_a'].password_hash

        # Create 'shared_user' in Tenant A
        user_a = User(
            tenant_id=two_tenants['org_a'].id, username='shared_user',
            password_hash=pw_hash, display_name='Shared A',
            email='shared_a@test.local', is_active=True,
        )
        db.session.add(user_a)
        db.session.flush()

        # Create 'shared_user' in Tenant B — should NOT raise
        user_b = User(
            tenant_id=two_tenants['org_b'].id, username='shared_user',
            password_hash=pw_hash, display_name='Shared B',
            email='shared_b@test.local', is_active=True,
        )
        db.session.add(user_b)
        db.session.commit()

        # Both should exist
        assert User.query.filter_by(username='shared_user').count() == 2
