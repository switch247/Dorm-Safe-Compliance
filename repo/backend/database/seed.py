"""Seed data — creates a fully populated demo environment for DormSafe."""
import random
from datetime import date, datetime, timedelta

from backend.extensions import db
from backend.models.tenancy import Organization, Department, Position, User, UserRole
from backend.models.system import Permission, Role, RolePermission, AuditLog
from backend.models.location import Building, Floor, Room, Bed, Occupancy
from backend.models.inspection import (
    InspectionTemplate, TemplateVersion, TemplateItem,
    InspectionCycle, InspectionRecord, InspectionItemResult,
    RollCallReason, RollCallRecord,
)
from backend.models.remediation import RemediationTask, RemediationHistory
from backend.models.club import (
    Club, ClubDepartment, ClubPosition, Member, Membership,
    MemberTag, ClubTag, Blacklist,
)
from backend.models.risk import RiskEvent, Case, CaseHistory, EvidenceAttachment
from backend.models.finance import InvoiceReference, LedgerEntry, LedgerLink
from backend.models.base import generate_uuid, utcnow
from backend.logging import get_logger

logger = get_logger('seed')

# ---------------------------------------------------------------------------
# Permission & role definitions
# ---------------------------------------------------------------------------

PERMISSIONS = [
    ('inspection.template.view', 'View inspection templates', 'inspection'),
    ('inspection.template.create', 'Create inspection templates', 'inspection'),
    ('inspection.template.update', 'Update inspection templates', 'inspection'),
    ('inspection.template.publish', 'Publish inspection templates', 'inspection'),
    ('inspection.cycle.view', 'View inspection cycles', 'inspection'),
    ('inspection.cycle.create', 'Create inspection cycles', 'inspection'),
    ('inspection.record.view', 'View inspection records', 'inspection'),
    ('inspection.record.create', 'Create inspection records', 'inspection'),
    ('inspection.record.update_unfinalized', 'Update unfinalized records', 'inspection'),
    ('inspection.record.finalize', 'Finalize inspection records', 'inspection'),
    ('rollcall.conduct', 'Conduct roll call', 'rollcall'),
    ('rollcall.view', 'View roll call history', 'rollcall'),
    ('remediation.view', 'View remediation tasks', 'remediation'),
    ('remediation.update', 'Update remediation tasks', 'remediation'),
    ('club.view', 'View clubs', 'club'),
    ('club.create', 'Create clubs', 'club'),
    ('club.update', 'Update clubs', 'club'),
    ('club.delete', 'Delete clubs', 'club'),
    ('club.member.view', 'View club members', 'club'),
    ('club.member.manage', 'Manage club members', 'club'),
    ('club.blacklist.manage', 'Manage blacklist', 'club'),
    ('risk.event.view', 'View risk events', 'risk'),
    ('risk.event.create', 'Create risk events', 'risk'),
    ('risk.case.view', 'View cases', 'risk'),
    ('risk.case.create', 'Create cases', 'risk'),
    ('risk.case.transition', 'Transition case status', 'risk'),
    ('risk.evidence.upload', 'Upload evidence', 'risk'),
    ('finance.ledger.view', 'View finance ledger', 'finance'),
    ('finance.ledger.post', 'Post ledger entries', 'finance'),
    ('finance.ledger.reverse', 'Create reversal entries', 'finance'),
    ('finance.invoice.view', 'View invoices', 'finance'),
    ('finance.invoice.create', 'Create invoices', 'finance'),
    ('report.view', 'View reports', 'report'),
    ('report.export', 'Export reports', 'report'),
    ('admin.users.view', 'View users', 'admin'),
    ('admin.users.create', 'Create users', 'admin'),
    ('admin.users.update', 'Update users', 'admin'),
    ('admin.users.reset_password', 'Reset user passwords', 'admin'),
    ('admin.roles.view', 'View roles', 'admin'),
    ('admin.roles.manage', 'Manage roles', 'admin'),
    ('admin.permissions.simulate', 'Simulate permissions', 'admin'),
    ('admin.audit.view', 'View audit log', 'admin'),
    ('admin.import.manage', 'Manage CSV imports', 'admin'),
    ('admin.sessions.manage', 'Manage user sessions', 'admin'),
    ('platform.manage', 'Manage tenants and platform settings', 'platform'),
]

ROLES = {
    'System Admin': list(p[0] for p in PERMISSIONS),
    'Housing Admin': [p[0] for p in PERMISSIONS if p[2] in ('inspection', 'rollcall', 'remediation', 'report')],
    'Inspector': [
        'inspection.template.view', 'inspection.cycle.view',
        'inspection.record.view', 'inspection.record.create',
        'inspection.record.update_unfinalized', 'inspection.record.finalize',
        'rollcall.conduct', 'rollcall.view',
        'remediation.view', 'remediation.update',
    ],
    'Club Admin': [p[0] for p in PERMISSIONS if p[2] == 'club'] + ['report.view'],
    'Risk Analyst': [p[0] for p in PERMISSIONS if p[2] in ('risk', 'report')],
    'Finance Officer': [p[0] for p in PERMISSIONS if p[2] in ('finance', 'report')],
    'Standard User': [
        'inspection.record.view', 'rollcall.view', 'remediation.view',
        'club.view', 'club.member.view', 'risk.event.view',
    ],
}


def seed_if_empty():
    """Seed initial data if the database is empty."""
    if Organization.query.count() > 0:
        logger.info('[seed][skip] Database already has data, skipping seed')
        return

    logger.info('[seed][start] Seeding comprehensive demo data...')
    _seed_permissions()
    tenant_id = _seed_organization()
    _seed_roles(tenant_id)
    users = _seed_users(tenant_id)
    rooms = _seed_locations(tenant_id, users)
    templates = _seed_inspection_templates(tenant_id)
    _seed_inspections_and_remediation(tenant_id, users, rooms, templates)
    _seed_rollcall_reasons(tenant_id)
    _seed_roll_calls(tenant_id, users, rooms)
    clubs = _seed_clubs(tenant_id, users)
    _seed_risk_events_and_cases(tenant_id, users)
    _seed_finance(tenant_id, users)
    _seed_audit_log(tenant_id, users)
    db.session.commit()
    logger.info('[seed][done] Seed complete — demo environment ready')


# ---------------------------------------------------------------------------
# Core setup
# ---------------------------------------------------------------------------

def _seed_permissions():
    for codename, description, category in PERMISSIONS:
        db.session.add(Permission(codename=codename, description=description, category=category))
    db.session.flush()
    logger.info(f'[seed][permissions] Created {len(PERMISSIONS)} permissions')


def _seed_organization():
    org = Organization(name='Demo University', slug='demo-university')
    db.session.add(org)
    db.session.flush()

    depts = {}
    for name in ['Housing Services', 'Student Life', 'Risk Management', 'Finance', 'IT Services', 'Athletics']:
        d = Department(tenant_id=org.id, name=name)
        db.session.add(d)
        db.session.flush()
        depts[name] = d

    for name, level in [('Director', 10), ('Manager', 8), ('Coordinator', 6),
                         ('Senior Inspector', 5), ('Inspector', 4), ('Assistant', 2)]:
        db.session.add(Position(tenant_id=org.id, name=name, level=level))
    db.session.flush()
    logger.info(f'[seed][org] Created organization "{org.name}" with {len(depts)} departments')
    return org.id


def _seed_roles(tenant_id):
    perm_map = {p.codename: p.id for p in Permission.query.all()}
    for role_name, perm_codenames in ROLES.items():
        role = Role(tenant_id=tenant_id, name=role_name,
                    description=f'{role_name} role', is_system=True)
        db.session.add(role)
        db.session.flush()
        for codename in perm_codenames:
            if codename in perm_map:
                db.session.add(RolePermission(role_id=role.id, permission_id=perm_map[codename]))
    db.session.flush()
    logger.info(f'[seed][roles] Created {len(ROLES)} roles with permission mappings')


# ---------------------------------------------------------------------------
# Users — diverse set across departments
# ---------------------------------------------------------------------------

def _seed_users(tenant_id):
    import bcrypt
    pw = bcrypt.hashpw('Admin@12345678'.encode(), bcrypt.gensalt(4)).decode()

    depts = {d.name: d for d in Department.query.filter_by(tenant_id=tenant_id).all()}
    housing = depts.get('Housing Services')
    student_life = depts.get('Student Life')
    risk_mgmt = depts.get('Risk Management')
    finance_dept = depts.get('Finance')

    user_specs = [
        ('admin',      'Sarah Chen',        'System Admin',   housing),
        ('inspector1',  'Marcus Johnson',    'Inspector',      housing),
        ('inspector2',  'Priya Patel',       'Inspector',      housing),
        ('inspector3',  'James Rodriguez',   'Senior Inspector', housing),
        ('housingadm',  'Dr. Emily Watson',  'Housing Admin',  housing),
        ('clubadmin',   'David Kim',         'Club Admin',     student_life),
        ('analyst',     'Rebecca Torres',    'Risk Analyst',   risk_mgmt),
        ('finance',     'Michael Okonkwo',   'Finance Officer', finance_dept),
        ('user1',       'Alex Thompson',     'Standard User',  housing),
        ('user2',       'Fatima Al-Rashidi',  'Standard User',  student_life),
        ('user3',       'Chris Nguyen',      'Standard User',  housing),
        ('user4',       'Lisa Park',         'Standard User',  student_life),
    ]

    users = {}
    for username, display_name, role_name, dept in user_specs:
        user = User(
            tenant_id=tenant_id, username=username, password_hash=pw,
            display_name=display_name, email=f'{username}@dormsafe.local',
            department_id=dept.id if dept else None, is_active=True,
        )
        db.session.add(user)
        db.session.flush()
        role = Role.query.filter_by(tenant_id=tenant_id, name=role_name).first()
        if role:
            db.session.add(UserRole(user_id=user.id, role_id=role.id))
        users[username] = user

    db.session.flush()
    logger.info(f'[seed][users] Created {len(users)} users (password: Admin@12345678)')
    return users


# ---------------------------------------------------------------------------
# Locations — buildings, floors, rooms, occupancies
# ---------------------------------------------------------------------------

def _seed_locations(tenant_id, users):
    buildings_data = [
        ('North Hall', 'NH', '100 Campus Drive North', 4),
        ('South Hall', 'SH', '200 Campus Drive South', 3),
        ('East Wing',  'EW', '50 Eastside Lane', 2),
        ('West Tower', 'WT', '75 West Avenue', 5),
    ]

    all_rooms = []
    residents = [users.get(u) for u in ['user1', 'user2', 'user3', 'user4'] if u in users]
    resident_idx = 0

    for bname, bcode, addr, num_floors in buildings_data:
        building = Building(tenant_id=tenant_id, name=bname, code=bcode, address=addr)
        db.session.add(building)
        db.session.flush()

        for floor_num in range(1, num_floors + 1):
            floor = Floor(tenant_id=tenant_id, building_id=building.id,
                          number=floor_num, label=f'Floor {floor_num}')
            db.session.add(floor)
            db.session.flush()

            rooms_per_floor = random.randint(4, 8)
            for room_num in range(1, rooms_per_floor + 1):
                room_number = f'{floor_num}{room_num:02d}'
                capacity = random.choice([1, 2, 2, 2, 3])
                room = Room(tenant_id=tenant_id, floor_id=floor.id,
                            number=room_number, capacity=capacity,
                            room_type='single' if capacity == 1 else 'standard')
                db.session.add(room)
                db.session.flush()
                all_rooms.append(room)

                for bed_label in [chr(65 + i) for i in range(capacity)]:
                    db.session.add(Bed(tenant_id=tenant_id, room_id=room.id, label=bed_label))

                # Assign some residents to rooms
                if resident_idx < len(residents) and random.random() < 0.3:
                    db.session.add(Occupancy(
                        tenant_id=tenant_id, user_id=residents[resident_idx].id,
                        room_id=room.id, move_in_date=date(2025, 8, 20), is_current=True,
                    ))
                    resident_idx = (resident_idx + 1) % len(residents)

    db.session.flush()
    logger.info(f'[seed][locations] Created {len(buildings_data)} buildings, '
                f'{len(all_rooms)} rooms with occupancies')
    return all_rooms


# ---------------------------------------------------------------------------
# Inspection templates — published with items
# ---------------------------------------------------------------------------

def _seed_inspection_templates(tenant_id):
    templates_data = [
        ('Room Hygiene Inspection', 'hygiene', 85, 72, [
            ('Floor Cleanliness', 20, 'Check for dirt, debris, and stains on floors'),
            ('Bathroom Sanitation', 25, 'Inspect toilet, sink, shower for cleanliness'),
            ('Waste Disposal', 15, 'Check trash cans, recycling bins, proper disposal'),
            ('Surface Dusting', 10, 'Desks, shelves, windowsills free of dust'),
            ('Bed Making & Linens', 15, 'Beds made, linens clean and fresh'),
            ('Kitchen/Sink Area', 15, 'No food residue, dishes washed, appliances clean'),
        ]),
        ('Fire Safety Compliance', 'safety', 90, 48, [
            ('Smoke Detector Function', 30, 'Test alarm, check battery, verify placement'),
            ('Exit Path Clear', 25, 'No obstructions in hallways or near doors'),
            ('Electrical Safety', 20, 'No overloaded outlets, frayed cords, or daisy chains'),
            ('Fire Extinguisher', 15, 'Present, accessible, charge indicator green'),
            ('Emergency Info Posted', 10, 'Evacuation plan visible, emergency numbers listed'),
        ]),
        ('General Maintenance', 'maintenance', 80, 96, [
            ('Wall Condition', 20, 'No holes, cracks, or unauthorized modifications'),
            ('Window Function', 15, 'Opens/closes properly, locks secure, screen intact'),
            ('Plumbing Check', 25, 'No leaks, drains clear, water pressure adequate'),
            ('HVAC Operation', 20, 'Heating/cooling functional, filters clean'),
            ('Furniture Condition', 10, 'No broken items, all pieces present'),
            ('Lighting', 10, 'All fixtures working, adequate brightness'),
        ]),
    ]

    created_templates = []
    for name, category, threshold, window, items_data in templates_data:
        template = InspectionTemplate(
            tenant_id=tenant_id, name=name, category=category,
            pass_threshold=threshold, remediation_window_hours=window,
        )
        db.session.add(template)
        db.session.flush()

        version = TemplateVersion(
            tenant_id=tenant_id, template_id=template.id,
            version_number=1, status='published',
            published_at=datetime(2025, 9, 1, 10, 0, 0),
        )
        db.session.add(version)
        db.session.flush()

        for sort_order, (item_name, weight, criteria) in enumerate(items_data):
            db.session.add(TemplateItem(
                tenant_id=tenant_id, version_id=version.id,
                name=item_name, weight=weight, sort_order=sort_order,
                scoring_criteria=criteria,
            ))

        created_templates.append((template, version))

    db.session.flush()
    logger.info(f'[seed][templates] Created {len(templates_data)} inspection templates with published versions')
    return created_templates


# ---------------------------------------------------------------------------
# Inspections (finalized, in-progress) + auto remediation
# ---------------------------------------------------------------------------

def _seed_inspections_and_remediation(tenant_id, users, rooms, templates):
    inspector1 = users.get('inspector1')
    inspector2 = users.get('inspector2')
    inspector3 = users.get('inspector3')
    inspectors = [i for i in [inspector1, inspector2, inspector3] if i]

    if not inspectors or not templates or len(rooms) < 5:
        logger.warning('[seed][inspections] Skipping — insufficient prerequisite data')
        return

    hygiene_tpl, hygiene_ver = templates[0]
    safety_tpl, safety_ver = templates[1]
    now = utcnow()

    record_count = 0
    remediation_count = 0

    # Create a cycle
    cycle = InspectionCycle(
        tenant_id=tenant_id, name='Weekly Hygiene — Fall 2025',
        template_version_id=hygiene_ver.id, frequency='weekly',
        start_date=date(2025, 9, 1),
    )
    db.session.add(cycle)
    db.session.flush()

    # Generate finalized inspections with varied scores
    score_scenarios = [
        # (room_index, inspector_index, scores per item, days_ago)
        (0, 0, [1.0, 0.5, 1.0, 1.0, 0.5, 1.0], 14),   # 82.5 — fail
        (1, 1, [1.0, 1.0, 1.0, 1.0, 1.0, 0.5], 14),    # 92.5 — pass
        (2, 0, [0.5, 0.0, 1.0, 1.0, 0.5, 1.0], 14),    # 65.0 — fail
        (3, 2, [1.0, 1.0, 1.0, 1.0, 1.0, 1.0], 13),    # 100 — pass
        (4, 1, [1.0, 1.0, 0.5, 1.0, 1.0, 1.0], 12),    # 92.5 — pass
        (0, 0, [1.0, 1.0, 1.0, 0.5, 1.0, 1.0], 7),     # 95 — pass (re-inspect)
        (5, 2, [0.5, 1.0, 0.0, 0.5, 0.5, 1.0], 10),    # 60 — fail
        (6, 0, [1.0, 1.0, 1.0, 1.0, 0.5, 0.5], 8),     # 85 — pass (borderline)
        (7, 1, [1.0, 0.5, 1.0, 0.5, 1.0, 0.5], 6),     # 75 — fail
        (8, 2, [1.0, 1.0, 1.0, 1.0, 1.0, 1.0], 5),     # 100 — pass
    ]

    items = TemplateItem.query.filter_by(version_id=hygiene_ver.id).order_by(TemplateItem.sort_order).all()

    for room_idx, insp_idx, scores, days_ago in score_scenarios:
        if room_idx >= len(rooms):
            continue
        room = rooms[room_idx]
        inspector = inspectors[insp_idx % len(inspectors)]
        started = now - timedelta(days=days_ago, hours=2)
        finalized = started + timedelta(hours=1)

        total_score = sum(items[i].weight * scores[i] for i in range(len(scores)))
        passed = total_score >= hygiene_tpl.pass_threshold

        record = InspectionRecord(
            tenant_id=tenant_id, cycle_id=cycle.id,
            template_version_id=hygiene_ver.id, room_id=room.id,
            inspector_id=inspector.id, status='finalized',
            total_score=total_score, passed=passed,
            started_at=started, finalized_at=finalized,
        )
        db.session.add(record)
        db.session.flush()
        record_count += 1

        for i, score_val in enumerate(scores):
            if i < len(items):
                db.session.add(InspectionItemResult(
                    tenant_id=tenant_id, record_id=record.id,
                    template_item_id=items[i].id, score=score_val,
                    notes='Auto-scored during seed' if score_val < 1.0 else None,
                ))

        # Auto-create remediation for failed inspections
        if not passed:
            due = finalized + timedelta(hours=hygiene_tpl.remediation_window_hours)
            status = 'overdue' if due < now else 'open'
            task = RemediationTask(
                tenant_id=tenant_id, inspection_record_id=record.id,
                room_id=room.id, assigned_to=inspector.id,
                status=status, due_at=due,
                description=f'Room {room.number} scored {total_score:.1f} — below threshold of {hygiene_tpl.pass_threshold}',
            )
            db.session.add(task)
            db.session.flush()
            remediation_count += 1

            db.session.add(RemediationHistory(
                tenant_id=tenant_id, task_id=task.id, action='created',
                new_value=status, performed_by=inspector.id,
                note=f'Auto-created from inspection. Score: {total_score:.1f}',
            ))

    # One in-progress inspection
    if len(rooms) > 10:
        in_progress = InspectionRecord(
            tenant_id=tenant_id, cycle_id=cycle.id,
            template_version_id=hygiene_ver.id, room_id=rooms[10].id,
            inspector_id=inspectors[0].id, status='in_progress',
            started_at=now - timedelta(hours=1),
        )
        db.session.add(in_progress)
        db.session.flush()
        # Score first 3 items only
        for i in range(min(3, len(items))):
            db.session.add(InspectionItemResult(
                tenant_id=tenant_id, record_id=in_progress.id,
                template_item_id=items[i].id, score=1.0,
            ))
        record_count += 1

    db.session.flush()
    logger.info(f'[seed][inspections] Created {record_count} inspection records, '
                f'{remediation_count} remediation tasks')


# ---------------------------------------------------------------------------
# Roll-call reasons (configurable)
# ---------------------------------------------------------------------------

def _seed_rollcall_reasons(tenant_id):
    defaults = [
        ('class', 'In Class', 1),
        ('medical', 'Medical', 2),
        ('leave', 'On Leave', 3),
        ('sports', 'Sports / Activity', 4),
        ('family_emergency', 'Family Emergency', 5),
        ('academic', 'Academic Commitment', 6),
        ('unexcused', 'Unexcused', 7),
        ('other', 'Other', 8),
    ]
    for code, label, order in defaults:
        db.session.add(RollCallReason(
            tenant_id=tenant_id, code=code, label=label,
            sort_order=order, is_active=True,
        ))
    db.session.flush()
    logger.info(f'[seed][rollcall_reasons] Created {len(defaults)} default absence reasons')


# ---------------------------------------------------------------------------
# Roll calls
# ---------------------------------------------------------------------------

def _seed_roll_calls(tenant_id, users, rooms):
    floors = Floor.query.filter_by(tenant_id=tenant_id).limit(3).all()
    conductor = users.get('inspector1')
    residents = [users.get(u) for u in ['user1', 'user2', 'user3', 'user4'] if u in users]
    if not floors or not conductor or not residents:
        return

    now = utcnow()
    count = 0
    for floor in floors:
        for resident in residents:
            status = random.choice(['present', 'present', 'present', 'absent'])
            reason = random.choice(['medical', 'family_emergency', 'academic']) if status == 'absent' else None
            db.session.add(RollCallRecord(
                tenant_id=tenant_id, floor_id=floor.id,
                user_id=resident.id, conductor_id=conductor.id,
                status=status, reason_code=reason,
                reason_note='Seeded demo data' if reason else None,
                recorded_at=now - timedelta(days=random.randint(0, 7)),
            ))
            count += 1

    db.session.flush()
    logger.info(f'[seed][rollcall] Created {count} roll call records')


# ---------------------------------------------------------------------------
# Clubs, members, memberships, tags, blacklist
# ---------------------------------------------------------------------------

def _seed_clubs(tenant_id, users):
    club_admin = users.get('clubadmin')
    if not club_admin:
        return []

    clubs_data = [
        ('Chess Club',       'Strategic board game club for all skill levels',       'active', date(2020, 9, 1)),
        ('Drama Society',    'Theater, improv, and performing arts',                 'active', date(2019, 1, 15)),
        ('Science & Tech',   'STEM exploration, hackathons, and lab projects',       'active', date(2021, 3, 10)),
        ('Music Ensemble',   'Instrumental and vocal performance groups',            'active', date(2018, 6, 1)),
        ('Debate Team',      'Competitive debate and public speaking',               'active', date(2020, 11, 20)),
        ('Photography Club', 'Digital and film photography workshops',               'active', date(2022, 2, 14)),
        ('Volunteer Corps',  'Community service and outreach programs',              'active', date(2019, 8, 25)),
        ('Sports Committee', 'Intramural sports coordination and events',            'suspended', date(2017, 9, 1)),
    ]

    created_clubs = []
    for name, desc, status, founded in clubs_data:
        club = Club(
            tenant_id=tenant_id, name=name, description=desc,
            status=status, founded_date=founded, advisor_id=club_admin.id,
        )
        db.session.add(club)
        db.session.flush()
        created_clubs.append(club)

        # Add departments to larger clubs
        if name in ('Science & Tech', 'Drama Society', 'Sports Committee'):
            for dept_name in ['Executive Board', 'Events', 'Outreach']:
                db.session.add(ClubDepartment(tenant_id=tenant_id, club_id=club.id, name=dept_name))

        # Add positions
        for pos_name, level in [('President', 10), ('Vice President', 8), ('Secretary', 6), ('Member', 1)]:
            db.session.add(ClubPosition(tenant_id=tenant_id, club_id=club.id, name=pos_name, level=level))

        # Tags
        tags = random.sample(['competitive', 'social', 'academic', 'creative', 'outdoors', 'leadership'], k=random.randint(1, 3))
        for tag in tags:
            db.session.add(ClubTag(tenant_id=tenant_id, club_id=club.id, tag_name=tag))

    db.session.flush()

    # Create members from standard users and link memberships
    member_users = [users.get(u) for u in ['user1', 'user2', 'user3', 'user4'] if u in users]
    for mu in member_users:
        member = Member(
            tenant_id=tenant_id, user_id=mu.id,
            student_id=f'STU{random.randint(1000, 9999)}',
            phone=f'555-{random.randint(1000, 9999)}',
            emergency_contact=f'Parent ({random.randint(555, 999)}-{random.randint(1000, 9999)})',
        )
        db.session.add(member)
        db.session.flush()

        # Each member joins 2-3 random clubs
        for club in random.sample(created_clubs[:6], k=min(random.randint(2, 3), len(created_clubs[:6]))):
            if club.status == 'active':
                db.session.add(Membership(
                    tenant_id=tenant_id, member_id=member.id, club_id=club.id,
                    joined_date=date(2025, 9, random.randint(1, 15)), status='active',
                ))

        # Tags on members
        for tag in random.sample(['freshman', 'sophomore', 'honors', 'athlete', 'RA', 'international'], k=random.randint(1, 2)):
            db.session.add(MemberTag(tenant_id=tenant_id, member_id=member.id, tag_name=tag))

    # One blacklist entry
    if member_users:
        first_member = Member.query.filter_by(tenant_id=tenant_id).first()
        if first_member and created_clubs:
            db.session.add(Blacklist(
                tenant_id=tenant_id, member_id=first_member.id,
                club_id=created_clubs[-1].id,
                reason='Repeated code of conduct violations during events',
                blacklisted_by=club_admin.id,
                expires_at=utcnow() + timedelta(days=90), is_active=True,
            ))

    db.session.flush()
    logger.info(f'[seed][clubs] Created {len(clubs_data)} clubs, '
                f'{len(member_users)} members with memberships and tags')
    return created_clubs


# ---------------------------------------------------------------------------
# Risk events, cases, case history, evidence
# ---------------------------------------------------------------------------

def _seed_risk_events_and_cases(tenant_id, users):
    analyst = users.get('analyst')
    admin = users.get('admin')
    if not analyst:
        return

    events_data = [
        ('Water leak in North Hall 3rd floor',   'Pipe burst in room 302 bathroom',           'high',    'North Hall, Floor 3'),
        ('Broken window in South Hall',          'Window cracked during storm, glass exposed', 'medium',  'South Hall, Room 201'),
        ('Mold found in East Wing laundry',      'Black mold behind washing machines',          'critical', 'East Wing, Basement'),
        ('Elevator malfunction in West Tower',   'Elevator stopped between floors, students trapped briefly', 'high', 'West Tower'),
        ('Noise complaint — repeated violations','Multiple noise complaints from Room 105 after hours',      'low',  'North Hall, Floor 1'),
        ('Missing fire extinguisher',            'Fire extinguisher removed from hallway bracket',            'medium', 'South Hall, Floor 2'),
    ]

    now = utcnow()
    case_num = 1000

    for title, desc, severity, location in events_data:
        event = RiskEvent(
            tenant_id=tenant_id, title=title, description=desc,
            severity=severity, location=location,
            reported_by=analyst.id,
            reported_at=now - timedelta(days=random.randint(1, 30)),
        )
        db.session.add(event)
        db.session.flush()

        # Create case for each event
        case_num += 1
        status_chain = {
            'critical': ['new', 'under_review', 'action_required'],
            'high':     ['new', 'under_review'],
            'medium':   ['new', 'under_review', 'action_required', 'closed'],
            'low':      ['new'],
        }
        statuses = status_chain.get(severity, ['new'])
        final_status = statuses[-1]

        case = Case(
            tenant_id=tenant_id, risk_event_id=event.id,
            case_number=f'CASE-{case_num}',
            status=final_status,
            assigned_to=analyst.id if final_status != 'new' else None,
            summary=f'Investigation of: {title}',
            resolution='Issue resolved and area cleared.' if final_status == 'closed' else None,
            closed_at=now - timedelta(days=2) if final_status == 'closed' else None,
        )
        db.session.add(case)
        db.session.flush()

        # Build immutable history chain
        performer = admin if admin else analyst
        for i, s in enumerate(statuses):
            prev = statuses[i - 1] if i > 0 else None
            db.session.add(CaseHistory(
                tenant_id=tenant_id, case_id=case.id,
                action='created' if i == 0 else 'status_changed',
                old_status=prev, new_status=s,
                comment=f'Case {"created" if i == 0 else "transitioned to " + s}',
                performed_by=performer.id,
            ))

        # Add evidence metadata for high/critical cases (encrypted at rest)
        if severity in ('high', 'critical'):
            from backend.services.encryption_service import encrypt
            raw_name = f'photo_{case.case_number.lower()}.jpg'
            raw_path = f'/data/attachments/{case.case_number.lower()}_photo.jpg'
            raw_hash = generate_uuid().replace('-', '') + generate_uuid().replace('-', '')
            db.session.add(EvidenceAttachment(
                tenant_id=tenant_id, case_id=case.id,
                file_name=encrypt(raw_name),
                file_path=encrypt(raw_path),
                file_size=random.randint(50000, 2000000),
                content_type=encrypt('image/jpeg'),
                sha256_hash=encrypt(raw_hash),
                uploaded_by=analyst.id,
            ))

    db.session.flush()
    logger.info(f'[seed][risk] Created {len(events_data)} risk events with cases, '
                'history chains, and evidence')


# ---------------------------------------------------------------------------
# Finance — invoices, ledger entries, reversals
# ---------------------------------------------------------------------------

def _seed_finance(tenant_id, users):
    finance_user = users.get('finance')
    if not finance_user:
        return

    now = utcnow()

    invoices_data = [
        ('INV-2025-001', 'Room deposit — Fall 2025',          500.00,  date(2025, 8, 1),  date(2025, 8, 15), 'paid'),
        ('INV-2025-002', 'Meal plan — Fall semester',          2400.00, date(2025, 8, 1),  date(2025, 8, 15), 'paid'),
        ('INV-2025-003', 'Housing fee — October',              800.00,  date(2025, 10, 1), date(2025, 10, 15), 'pending'),
        ('INV-2025-004', 'Club activity fee',                  75.00,   date(2025, 9, 15), date(2025, 10, 1),  'paid'),
        ('INV-2025-005', 'Damage repair — Room 302',           250.00,  date(2025, 10, 10), date(2025, 11, 1), 'pending'),
        ('INV-2025-006', 'Late fee — overdue housing payment', 50.00,   date(2025, 10, 20), date(2025, 11, 1), 'overdue'),
    ]

    entry_count = 0
    for inv_num, desc, amount, issued, due, status in invoices_data:
        invoice = InvoiceReference(
            tenant_id=tenant_id, invoice_number=inv_num,
            description=desc, amount=amount, currency='USD',
            issued_date=issued, due_date=due, status=status,
        )
        db.session.add(invoice)
        db.session.flush()

        # Post a charge entry
        ref_key = f'{tenant_id}_{inv_num}_charge_{amount}'
        charge = LedgerEntry(
            tenant_id=tenant_id, invoice_id=invoice.id,
            entry_type='charge', amount=amount, description=f'Charge: {desc}',
            reference_key=ref_key, posted_by=finance_user.id,
            posted_at=datetime.combine(issued, datetime.min.time()),
        )
        db.session.add(charge)
        db.session.flush()
        entry_count += 1

        # Post payment for paid invoices
        if status == 'paid':
            pay_ref = f'{tenant_id}_{inv_num}_payment_{amount}'
            payment = LedgerEntry(
                tenant_id=tenant_id, invoice_id=invoice.id,
                entry_type='payment', amount=amount, description=f'Payment received: {desc}',
                reference_key=pay_ref, posted_by=finance_user.id,
                posted_at=datetime.combine(due, datetime.min.time()),
            )
            db.session.add(payment)
            db.session.flush()
            entry_count += 1

    # Create one reversal example
    first_charge = LedgerEntry.query.filter_by(tenant_id=tenant_id, entry_type='charge').first()
    if first_charge:
        reversal_ref = f'{tenant_id}_reversal_{first_charge.id}'
        reversal = LedgerEntry(
            tenant_id=tenant_id, invoice_id=first_charge.invoice_id,
            entry_type='reversal', amount=first_charge.amount,
            description=f'Reversal of charge: {first_charge.description}',
            reference_key=reversal_ref, posted_by=finance_user.id,
            posted_at=now,
        )
        db.session.add(reversal)
        db.session.flush()
        db.session.add(LedgerLink(
            tenant_id=tenant_id, entry_id=first_charge.id,
            linked_entry_id=reversal.id, link_type='reversal',
        ))
        entry_count += 1

    db.session.flush()
    logger.info(f'[seed][finance] Created {len(invoices_data)} invoices, '
                f'{entry_count} ledger entries including reversals')


# ---------------------------------------------------------------------------
# Audit log entries
# ---------------------------------------------------------------------------

def _seed_audit_log(tenant_id, users):
    admin = users.get('admin')
    if not admin:
        return

    now = utcnow()
    actions = [
        ('auth.login',           'user',       admin.id,  'Admin login'),
        ('auth.login',           'user',       admin.id,  'Admin login from new device'),
        ('admin.user_created',   'user',       None,      'Created user inspector2'),
        ('admin.role_updated',   'role',       None,      'Updated Inspector role permissions'),
        ('inspection.finalized', 'inspection', None,      'Inspection finalized — Room 101 scored 82.5'),
        ('inspection.finalized', 'inspection', None,      'Inspection finalized — Room 102 scored 100'),
        ('risk.case_created',    'case',       None,      'Created CASE-1001 for water leak'),
        ('risk.case_transition', 'case',       None,      'CASE-1001 transitioned to under_review'),
        ('finance.entry_posted', 'ledger',     None,      'Posted charge $500.00 for INV-2025-001'),
        ('club.member_added',    'member',     None,      'Alex Thompson joined Chess Club'),
    ]

    for action, res_type, res_id, details in actions:
        db.session.add(AuditLog(
            tenant_id=tenant_id, user_id=admin.id,
            action=action, resource_type=res_type, resource_id=res_id,
            details=details, ip_address='127.0.0.1',
            created_at=now - timedelta(hours=random.randint(1, 168)),
        ))

    db.session.flush()
    logger.info(f'[seed][audit] Created {len(actions)} audit log entries')
