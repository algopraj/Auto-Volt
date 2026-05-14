"""
Auto-Volt Seed Data Generator
Generates realistic simulated energy data for 4 automobile factory machines
over 14 days with distinct per-machine consumption profiles.
"""
import sys
import os
import numpy as np
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import Config
from models import db, Machine, EnergyReading, Employee


# Employee definitions
EMPLOYEES = [
    {'employee_id': 'EMP001', 'name': 'Rajesh Kumar', 'department': 'Operations', 'role': 'Plant Manager'},
    {'employee_id': 'EMP002', 'name': 'Priya Sharma', 'department': 'Engineering', 'role': 'Energy Engineer'},
    {'employee_id': 'EMP003', 'name': 'Amit Patel', 'department': 'Maintenance', 'role': 'Maintenance Lead'},
    {'employee_id': 'EMP004', 'name': 'Sneha Reddy', 'department': 'Production', 'role': 'Shift Supervisor'},
    {'employee_id': 'EMP005', 'name': 'Vikram Singh', 'department': 'Quality', 'role': 'QA Inspector'},
]


# Machine definitions
MACHINES = [
    {
        'name': 'CNC Milling Machine',
        'machine_type': 'cnc',
        'rated_power_kw': 45.0,
        'max_power_kw': 85.0,
        'idle_power_kw': 8.0,
        'location': 'Bay A - Machining Cell',
        'description': 'Haas VF-4SS 5-axis CNC mill for precision engine block machining',
        'icon': 'precision'
    },
    {
        'name': 'Robotic Welding Arm',
        'machine_type': 'welding',
        'rated_power_kw': 55.0,
        'max_power_kw': 120.0,
        'idle_power_kw': 5.0,
        'location': 'Bay B - Body Assembly',
        'description': 'FANUC ArcMate 120iD robotic MIG/TIG welding system for chassis assembly',
        'icon': 'robot'
    },
    {
        'name': 'Hydraulic Press',
        'machine_type': 'press',
        'rated_power_kw': 150.0,
        'max_power_kw': 320.0,
        'idle_power_kw': 15.0,
        'location': 'Bay C - Stamping Line',
        'description': '2000-ton hydraulic stamping press for body panel forming',
        'icon': 'press'
    },
    {
        'name': 'Paint Booth System',
        'machine_type': 'paint',
        'rated_power_kw': 35.0,
        'max_power_kw': 65.0,
        'idle_power_kw': 12.0,
        'location': 'Bay D - Paint Shop',
        'description': 'Automated electrostatic spray paint booth with climate control',
        'icon': 'spray'
    }
]


def generate_power(hour, machine, day_of_week, noise_scale=1.0):
    """Generate realistic power consumption based on time patterns."""
    base = machine['rated_power_kw']
    idle = machine['idle_power_kw']
    peak = machine['max_power_kw']
    m_type = machine['machine_type']

    # Weekend reduction
    is_weekend = day_of_week >= 5
    weekend_factor = 0.3 if is_weekend else 1.0

    # Night shift reduction (22:00-06:00)
    if hour < 6 or hour >= 22:
        shift_factor = 0.25
    elif 6 <= hour < 8:  # Morning ramp-up
        shift_factor = 0.5 + (hour - 6) * 0.25
    elif 8 <= hour < 12:  # Morning peak
        shift_factor = 1.0
    elif 12 <= hour < 13:  # Lunch dip
        shift_factor = 0.4
    elif 13 <= hour < 17:  # Afternoon production
        shift_factor = 0.95
    elif 17 <= hour < 19:  # Wind-down
        shift_factor = 0.6
    else:  # Evening
        shift_factor = 0.35

    effective_factor = shift_factor * weekend_factor

    # Machine-specific behavior
    if m_type == 'cnc':
        # CNC has frequent start/stop cycles, moderate variability
        cycle_var = np.sin(hour * np.pi / 6) * 0.15
        power = idle + (base - idle) * effective_factor * (1 + cycle_var)
        power += np.random.normal(0, 3 * noise_scale)
    elif m_type == 'welding':
        # Welding has sharp, high-frequency spikes
        spike = np.random.random() < 0.15 * effective_factor
        if spike:
            power = base * effective_factor + np.random.uniform(20, 50)
        else:
            power = idle + (base - idle) * effective_factor * 0.8
        power += np.random.normal(0, 5 * noise_scale)
    elif m_type == 'press':
        # Hydraulic press has massive intermittent draws
        pressing = np.random.random() < 0.4 * effective_factor
        if pressing:
            power = base * 1.2 * effective_factor + np.random.uniform(0, 80)
        else:
            power = idle + np.random.uniform(0, 10)
        power += np.random.normal(0, 8 * noise_scale)
    elif m_type == 'paint':
        # Paint booth is relatively steady when on, with climate control overhead
        if effective_factor > 0.3:
            power = base * effective_factor * 0.9 + np.random.normal(0, 2)
            # Climate control adds consistent overhead
            power += 5 + np.random.normal(0, 1)
        else:
            power = idle + np.random.uniform(0, 3)
    else:
        power = idle + (base - idle) * effective_factor

    return max(idle * 0.5, min(power, peak * 1.05))


def seed_database():
    """Seed the database with 14 days of hourly readings for all machines."""
    from flask import Flask
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)

    with app.app_context():
        print("Dropping existing tables...")
        db.drop_all()
        print("Creating tables...")
        db.create_all()

        # Insert machines
        print("Inserting machines...")
        machine_objs = []
        for m_data in MACHINES:
            machine = Machine(**m_data)
            db.session.add(machine)
            machine_objs.append(machine)
        db.session.commit()

        # Insert employees
        print("Inserting employees...")
        for emp_data in EMPLOYEES:
            emp = Employee(**emp_data)
            db.session.add(emp)
        db.session.commit()
        print(f"  -> {len(EMPLOYEES)} employees created (IDs: EMP001 - EMP005)")

        # Generate readings
        print("Generating 14 days of energy readings...")
        now = datetime.utcnow()
        start_time = now - timedelta(days=14)
        total_readings = 0

        for machine_obj, m_data in zip(machine_objs, MACHINES):
            print(f"  Generating data for {m_data['name']}...")
            readings_batch = []
            current_time = start_time

            while current_time <= now:
                hour = current_time.hour
                dow = current_time.weekday()
                power = generate_power(hour, m_data, dow)

                # Determine states
                is_idle = power < m_data['idle_power_kw'] * 1.5
                is_operating = not is_idle and power > m_data['idle_power_kw'] * 2
                is_overloaded = power > m_data['max_power_kw'] * 0.87

                # Calculate derived values
                voltage = 380 + np.random.normal(0, 5)
                current_amps = (power * 1000) / (voltage * np.sqrt(3) * 0.9) if voltage > 0 else 0
                power_factor = 0.85 + np.random.uniform(0, 0.13) if is_operating else 0.6 + np.random.uniform(0, 0.15)
                temperature = 25 + power / m_data['max_power_kw'] * 35 + np.random.normal(0, 2)
                vibration = power / m_data['max_power_kw'] * 8 + np.random.normal(0, 0.5) if is_operating else np.random.uniform(0, 0.3)

                # Energy for this hour
                energy_kwh = power * 1.0  # 1 hour interval
                # Waste = energy above optimal + idle waste
                optimal_power = m_data['rated_power_kw'] * 0.85 if is_operating else m_data['idle_power_kw']
                waste_kwh = max(0, (power - optimal_power) * 0.3) if power > optimal_power else 0
                if is_idle:
                    waste_kwh += max(0, power - m_data['idle_power_kw'] * 0.7) * 0.5

                production_units = int(max(0, (power / m_data['rated_power_kw']) * 8 + np.random.normal(0, 2))) if is_operating else 0

                reading = EnergyReading(
                    machine_id=machine_obj.id,
                    timestamp=current_time,
                    power_kw=round(power, 2),
                    voltage=round(voltage, 1),
                    current_amps=round(current_amps, 1),
                    power_factor=round(power_factor, 3),
                    temperature_c=round(temperature, 1),
                    vibration_mm_s=round(max(0, vibration), 2),
                    is_operating=is_operating,
                    is_idle=is_idle,
                    is_overloaded=is_overloaded,
                    production_units=production_units,
                    energy_kwh=round(energy_kwh, 3),
                    waste_kwh=round(max(0, waste_kwh), 3)
                )
                readings_batch.append(reading)
                total_readings += 1
                current_time += timedelta(hours=1)

            db.session.bulk_save_objects(readings_batch)
            db.session.commit()
            print(f"    -> {len(readings_batch)} readings created")

        print(f"\nDatabase seeded successfully!")
        print(f"Total machines: {len(MACHINES)}")
        print(f"Total readings: {total_readings}")
        print(f"Time range: {start_time.strftime('%Y-%m-%d %H:%M')} to {now.strftime('%Y-%m-%d %H:%M')}")


if __name__ == '__main__':
    seed_database()
