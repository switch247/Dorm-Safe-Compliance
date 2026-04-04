"""Test fixtures for DormSafe backend tests."""
import pytest
import bcrypt

from backend.app import create_app
from backend.config.settings import TestConfig
from backend.extensions import db as _db
from backend.database.seed import _seed_permissions, _seed_organization, _seed_roles
from backend.models.tenancy import User, UserRole, Organization
from backend.models.system import Role
from backend.services.encryption_service import reset_fernet


@pytest.fixture(scope='function')
def app():
    """Create application for testing — fresh DB per test."""
    test_app = create_app(TestConfig)
    ctx = test_app.app_context()
    ctx.push()
    _db.create_all()
    _seed_permissions()
    _db.session.commit()
    yield test_app
    _db.session.remove()
    _db.drop_all()
    ctx.pop()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def tenant(app):
    org = Organization(name='Test Org', slug='test-org')
    _db.session.add(org)
    _db.session.commit()
    return org


@pytest.fixture
def roles(tenant):
    _seed_roles(tenant.id)
    _db.session.commit()
    return {r.name: r for r in Role.query.filter_by(tenant_id=tenant.id).all()}


@pytest.fixture
def admin_user(tenant, roles):
    password_hash = bcrypt.hashpw(
        'Admin@12345678'.encode('utf-8'), bcrypt.gensalt(4)
    ).decode('utf-8')

    user = User(
        tenant_id=tenant.id, username='testadmin',
        password_hash=password_hash, display_name='Test Admin',
        email='admin@test.local', is_active=True,
    )
    _db.session.add(user)
    _db.session.flush()

    admin_role = roles.get('System Admin')
    if admin_role:
        _db.session.add(UserRole(user_id=user.id, role_id=admin_role.id))
    _db.session.commit()
    return user


@pytest.fixture
def standard_user(tenant, roles):
    password_hash = bcrypt.hashpw(
        'User@123456789'.encode('utf-8'), bcrypt.gensalt(4)
    ).decode('utf-8')

    user = User(
        tenant_id=tenant.id, username='testuser',
        password_hash=password_hash, display_name='Test User',
        email='user@test.local', is_active=True,
    )
    _db.session.add(user)
    _db.session.flush()

    std_role = roles.get('Standard User')
    if std_role:
        _db.session.add(UserRole(user_id=user.id, role_id=std_role.id))
    _db.session.commit()
    return user


@pytest.fixture
def auth_client(client, admin_user):
    from backend.services.auth_service import authenticate
    user, session_obj, error = authenticate('testadmin', 'Admin@12345678', org_slug='test-org')
    assert session_obj is not None, f'Auth failed: {error}'
    client.set_cookie('session_token', session_obj.token)
    return client


@pytest.fixture
def user_auth_client(client, standard_user):
    from backend.services.auth_service import authenticate
    user, session_obj, error = authenticate('testuser', 'User@123456789', org_slug='test-org')
    assert session_obj is not None, f'Auth failed: {error}'
    client.set_cookie('session_token', session_obj.token)
    return client
