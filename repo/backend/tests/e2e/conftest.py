"""E2E test fixtures."""
import pytest
from backend.app import create_app
from backend.config.settings import TestConfig
from backend.extensions import db


@pytest.fixture(scope='module')
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        from backend.database.seed import _seed_permissions, _seed_organization, _seed_roles
        _seed_permissions()
        tenant_id = _seed_organization()
        _seed_roles(tenant_id)
        db.session.commit()
    yield app


@pytest.fixture
def client(app):
    return app.test_client()
