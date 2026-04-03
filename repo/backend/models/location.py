"""Location models: Building, Floor, Room, Bed, Occupancy."""
from backend.extensions import db
from backend.models.base import TenantModel


class Building(TenantModel):
    __tablename__ = 'building'

    name = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(20), nullable=False)
    address = db.Column(db.String(500), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    floors = db.relationship('Floor', backref='building', lazy='dynamic')

    __table_args__ = (
        db.UniqueConstraint('tenant_id', 'code', name='uq_building_code'),
    )


class Floor(TenantModel):
    __tablename__ = 'floor'

    building_id = db.Column(db.String(36), db.ForeignKey('building.id'), nullable=False)
    number = db.Column(db.Integer, nullable=False)
    label = db.Column(db.String(50), nullable=True)

    rooms = db.relationship('Room', backref='floor', lazy='dynamic')

    __table_args__ = (
        db.UniqueConstraint('building_id', 'number', name='uq_floor_number'),
    )


class Room(TenantModel):
    __tablename__ = 'room'

    floor_id = db.Column(db.String(36), db.ForeignKey('floor.id'), nullable=False)
    number = db.Column(db.String(20), nullable=False)
    capacity = db.Column(db.Integer, default=1, nullable=False)
    room_type = db.Column(db.String(50), default='standard')
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    beds = db.relationship('Bed', backref='room', lazy='dynamic')
    occupancies = db.relationship('Occupancy', backref='room', lazy='dynamic')

    __table_args__ = (
        db.UniqueConstraint('floor_id', 'number', name='uq_room_number'),
    )


class Bed(TenantModel):
    __tablename__ = 'bed'

    room_id = db.Column(db.String(36), db.ForeignKey('room.id'), nullable=False)
    label = db.Column(db.String(20), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('room_id', 'label', name='uq_bed_label'),
    )


class Occupancy(TenantModel):
    __tablename__ = 'occupancy'

    user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)
    room_id = db.Column(db.String(36), db.ForeignKey('room.id'), nullable=False)
    bed_id = db.Column(db.String(36), db.ForeignKey('bed.id'), nullable=True)
    move_in_date = db.Column(db.Date, nullable=False)
    move_out_date = db.Column(db.Date, nullable=True)
    is_current = db.Column(db.Boolean, default=True, nullable=False)

    user = db.relationship('User', backref='occupancies')
