"""Negative security tests: cross-tenant FK injection and ABAC boundary checks."""
import pytest
import bcrypt

from backend.app import create_app
from backend.config.settings import TestConfig
from backend.extensions import db
from backend.database.seed import _seed_permissions, _seed_roles
from backend.models.tenancy import Organization, User, UserRole
from backend.models.system import Role
from backend.models.location import Building, Floor, Room
from backend.models.club import Member, Club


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
def tenants(app):
    """Two isolated tenants with admin users and sample data."""
    import uuid
    s = uuid.uuid4().hex[:6]
    pw = bcrypt.hashpw('Admin@12345678'.encode(), bcrypt.gensalt(4)).decode()

    # Tenant A
    org_a = Organization(name='Tenant A', slug=f'ta-{s}')
    db.session.add(org_a)
    db.session.flush()
    _seed_roles(org_a.id)

    admin_a = User(tenant_id=org_a.id, username='admin_a', password_hash=pw,
                   display_name='Admin A', email='a@a.local', is_active=True)
    db.session.add(admin_a)
    db.session.flush()
    role_a = Role.query.filter_by(tenant_id=org_a.id, name='System Admin').first()
    db.session.add(UserRole(user_id=admin_a.id, role_id=role_a.id))

    # Tenant B with data
    org_b = Organization(name='Tenant B', slug=f'tb-{s}')
    db.session.add(org_b)
    db.session.flush()
    _seed_roles(org_b.id)

    admin_b = User(tenant_id=org_b.id, username='admin_b', password_hash=pw,
                   display_name='Admin B', email='b@b.local', is_active=True)
    db.session.add(admin_b)
    db.session.flush()
    role_b = Role.query.filter_by(tenant_id=org_b.id, name='System Admin').first()
    db.session.add(UserRole(user_id=admin_b.id, role_id=role_b.id))

    # Room in Tenant B
    bldg = Building(tenant_id=org_b.id, name='B-Bldg', code=f'BB{s}')
    db.session.add(bldg)
    db.session.flush()
    floor = Floor(tenant_id=org_b.id, building_id=bldg.id, number=1)
    db.session.add(floor)
    db.session.flush()
    room_b = Room(tenant_id=org_b.id, floor_id=floor.id, number='101', capacity=2)
    db.session.add(room_b)
    db.session.flush()

    # Member in Tenant B
    member_b = Member(tenant_id=org_b.id, user_id=admin_b.id, student_id='BSTU')
    db.session.add(member_b)
    db.session.flush()

    # Club in Tenant B
    club_b = Club(tenant_id=org_b.id, name=f'B-Club-{s}', status='active')
    db.session.add(club_b)
    db.session.flush()

    db.session.commit()
    return {
        'org_a': org_a, 'admin_a': admin_a,
        'org_b': org_b, 'admin_b': admin_b,
        'room_b': room_b, 'member_b': member_b, 'club_b': club_b,
    }


def _login(client, username):
    from backend.services.auth_service import authenticate
    from backend.models.tenancy import User as _U, Organization as _O
    u = _U.query.filter_by(username=username, is_deleted=False).first()
    org = db.session.get(_O, u.tenant_id) if u else None
    slug = org.slug if org else 'unknown'
    user, session, error = authenticate(username, 'Admin@12345678', org_slug=slug)
    assert session is not None, f'Login failed for {username}@{slug}: {error}'
    client.set_cookie('session_token', session.token)
    return client


# ---------------------------------------------------------------------------
# Test 1: Cross-tenant FK injection on Risk Event creation
# ---------------------------------------------------------------------------

class TestCrossTenantFKInjection:
    """Tenant A must not link risk events to Tenant B's entities."""

    def test_inject_tenant_b_room_id(self, app, tenants):
        client = app.test_client()
        _login(client, 'admin_a')

        resp = client.post('/risk/events/create', data={
            'title': 'Injected event',
            'severity': 'high',
            'description': 'Trying to link to other tenant room',
            'room_id': tenants['room_b'].id,
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422, (
            f'Expected 422 for cross-tenant room_id injection, got {resp.status_code}'
        )

    def test_inject_tenant_b_member_id(self, app, tenants):
        client = app.test_client()
        _login(client, 'admin_a')

        resp = client.post('/risk/events/create', data={
            'title': 'Injected event',
            'severity': 'high',
            'member_id': tenants['member_b'].id,
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422

    def test_inject_tenant_b_club_id(self, app, tenants):
        client = app.test_client()
        _login(client, 'admin_a')

        resp = client.post('/risk/events/create', data={
            'title': 'Injected event',
            'severity': 'high',
            'club_id': tenants['club_b'].id,
        }, headers={'HX-Request': 'true'})
        assert resp.status_code == 422

    def test_valid_event_without_linkage(self, app, tenants):
        """Confirm a normal event still works."""
        client = app.test_client()
        _login(client, 'admin_a')

        resp = client.post('/risk/events/create', data={
            'title': 'Normal event',
            'severity': 'low',
            'description': 'No entity linkage',
        }, headers={'HX-Request': 'true'})
        # Should succeed — either 200 or redirect
        assert resp.status_code in (200, 302)


# ---------------------------------------------------------------------------
# Test 2: ABAC resource_loader boundary — verify loaders are wired
# ---------------------------------------------------------------------------

class TestABACResourceLoaderWiring:
    """Verify that resource_loaders are evaluated on sensitive routes."""

    def test_remediation_status_update_uses_loader(self, app, tenants):
        """Updating a remediation task triggers resource_loader."""
        from backend.models.remediation import RemediationTask
        from backend.models.inspection import InspectionTemplate, TemplateVersion, InspectionRecord
        from backend.models.base import utcnow
        from datetime import timedelta

        tid_b = tenants['org_b'].id
        admin_b = tenants['admin_b']

        tpl = InspectionTemplate(tenant_id=tid_b, name='Tpl', pass_threshold=85)
        db.session.add(tpl)
        db.session.flush()
        ver = TemplateVersion(tenant_id=tid_b, template_id=tpl.id, version_number=1, status='published')
        db.session.add(ver)
        db.session.flush()
        rec = InspectionRecord(tenant_id=tid_b, template_version_id=ver.id,
                               room_id=tenants['room_b'].id, inspector_id=admin_b.id,
                               status='finalized', started_at=utcnow(), total_score=50, passed=False)
        db.session.add(rec)
        db.session.flush()
        task = RemediationTask(tenant_id=tid_b, inspection_record_id=rec.id,
                               room_id=tenants['room_b'].id, status='open',
                               due_at=utcnow() + timedelta(hours=72))
        db.session.add(task)
        db.session.commit()

        # Tenant A tries to update Tenant B's task
        client = app.test_client()
        _login(client, 'admin_a')
        resp = client.post(f'/remediation/{task.id}/status',
                           data={'status': 'completed'},
                           headers={'HX-Request': 'true'})
        assert resp.status_code in (403, 404), (
            f'Expected 403/404 for cross-tenant task mutation, got {resp.status_code}'
        )
