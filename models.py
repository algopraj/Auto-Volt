"""
Auto-Volt Database Models
SQLAlchemy models for the automobile factory energy monitoring system.
"""
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()


class Employee(db.Model):
    """Factory employees who can access the system."""
    __tablename__ = 'employees'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    employee_id = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    department = db.Column(db.String(50), default='Operations')
    role = db.Column(db.String(50), default='Operator')
    is_active = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'id': self.id,
            'employee_id': self.employee_id,
            'name': self.name,
            'department': self.department,
            'role': self.role,
            'is_active': self.is_active
        }


class Machine(db.Model):
    """Represents a factory machine being monitored."""
    __tablename__ = 'machines'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    machine_type = db.Column(db.String(50), nullable=False)
    rated_power_kw = db.Column(db.Float, nullable=False)
    max_power_kw = db.Column(db.Float, nullable=False)
    idle_power_kw = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='active')
    location = db.Column(db.String(100), default='Factory Floor')
    description = db.Column(db.Text, default='')
    icon = db.Column(db.String(50), default='cog')

    readings = db.relationship('EnergyReading', backref='machine', lazy='dynamic')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'machine_type': self.machine_type,
            'rated_power_kw': self.rated_power_kw,
            'max_power_kw': self.max_power_kw,
            'idle_power_kw': self.idle_power_kw,
            'status': self.status,
            'location': self.location,
            'description': self.description,
            'icon': self.icon
        }


class EnergyReading(db.Model):
    """Time-series energy readings from machine sensors."""
    __tablename__ = 'energy_readings'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    machine_id = db.Column(db.Integer, db.ForeignKey('machines.id'), nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    power_kw = db.Column(db.Float, nullable=False)
    voltage = db.Column(db.Float, default=0.0)
    current_amps = db.Column(db.Float, default=0.0)
    power_factor = db.Column(db.Float, default=0.95)
    temperature_c = db.Column(db.Float, default=25.0)
    vibration_mm_s = db.Column(db.Float, default=0.0)
    is_operating = db.Column(db.Boolean, default=True)
    is_idle = db.Column(db.Boolean, default=False)
    is_overloaded = db.Column(db.Boolean, default=False)
    production_units = db.Column(db.Integer, default=0)
    energy_kwh = db.Column(db.Float, default=0.0)
    waste_kwh = db.Column(db.Float, default=0.0)

    def to_dict(self):
        return {
            'id': self.id,
            'machine_id': self.machine_id,
            'timestamp': self.timestamp.isoformat(),
            'power_kw': round(self.power_kw, 2),
            'voltage': round(self.voltage, 1),
            'current_amps': round(self.current_amps, 1),
            'power_factor': round(self.power_factor, 3),
            'temperature_c': round(self.temperature_c, 1),
            'vibration_mm_s': round(self.vibration_mm_s, 2),
            'is_operating': self.is_operating,
            'is_idle': self.is_idle,
            'is_overloaded': self.is_overloaded,
            'production_units': self.production_units,
            'energy_kwh': round(self.energy_kwh, 3),
            'waste_kwh': round(self.waste_kwh, 3)
        }


class Prediction(db.Model):
    """AI-generated predictions for energy events."""
    __tablename__ = 'predictions'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    machine_id = db.Column(db.Integer, db.ForeignKey('machines.id'), nullable=False)
    prediction_type = db.Column(db.String(50), nullable=False)
    predicted_value = db.Column(db.Float, nullable=False)
    confidence = db.Column(db.Float, default=0.0)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    target_time = db.Column(db.DateTime, nullable=False)
    severity = db.Column(db.String(20), default='normal')
    description = db.Column(db.Text, default='')

    machine_ref = db.relationship('Machine', backref='predictions')

    def to_dict(self):
        return {
            'id': self.id,
            'machine_id': self.machine_id,
            'prediction_type': self.prediction_type,
            'predicted_value': round(self.predicted_value, 2),
            'confidence': round(self.confidence, 2),
            'timestamp': self.timestamp.isoformat(),
            'target_time': self.target_time.isoformat(),
            'severity': self.severity,
            'description': self.description
        }
