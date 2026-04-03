"""API tests for tenant isolation."""
import pytest
from backend.extensions import db
from backend.models.tenancy import Organization, User, UserRole
from backend.models.system import Role
from backend.models.location import Building
import bcrypt


class TestTenantIsolation:
    def test_cannot_see_other_tenant_data(self, app, auth_client, admin_user):
        """Create data in another tenant and verify it's invisible."""
        with app.app_context():
            # Create second tenant
            org2 = Organization(name='Other Org', slug='other-org')
            db.session.add(org2)
            db.session.flush()

            # Create building in other tenant
            other_building = Building(
                tenant_id=org2.id, name='Other Building',
                code='OB', address='Other Address'
            )
            db.session.add(other_building)
            db.session.flush()

            # Request buildings list — should not include other tenant's building
            resp = auth_client.get('/inspections/records')
            assert resp.status_code == 200
            assert b'Other Building' not in resp.data
