"""
Auto-Volt - Flask Application
AI-powered energy consumption prediction for automobile factory machines.
"""
from flask import Flask, jsonify, request, render_template, redirect, url_for, session
from flask_cors import CORS
from config import Config
from models import db, Machine, EnergyReading, Prediction, Employee
from functools import wraps
from ml_engine import MLEngine
from gemini_service import GeminiService
from datetime import datetime, timedelta

ml = MLEngine()
gemini = GeminiService()


def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.config.from_object(Config)
    CORS(app)
    db.init_app(app)

    # ──────────────────────────────────────────────
    #  AUTH HELPERS
    # ──────────────────────────────────────────────

    def login_required(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if 'employee_id' not in session:
                if request.path.startswith('/api/'):
                    return jsonify({'error': 'Authentication required'}), 401
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return decorated

    # ──────────────────────────────────────────────
    #  PAGE ROUTES
    # ──────────────────────────────────────────────

    @app.route('/')
    def index():
        if 'employee_id' in session:
            return render_template('index.html')
        return redirect(url_for('login'))

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        error = None
        if request.method == 'POST':
            emp_id = request.form.get('employee_id', '').strip().upper()
            if not emp_id:
                error = 'Please enter your Employee ID'
            else:
                employee = Employee.query.filter_by(employee_id=emp_id, is_active=True).first()
                if employee:
                    session['employee_id'] = employee.employee_id
                    session['employee_name'] = employee.name
                    session['employee_role'] = employee.role
                    return redirect(url_for('index'))
                else:
                    error = 'Invalid Employee ID. Access denied.'
        return render_template('login.html', error=error)

    @app.route('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'))

    @app.route('/dashboard')
    @login_required
    def dashboard():
        return render_template('dashboard.html')

    # ──────────────────────────────────────────────
    #  API: AUTH
    # ──────────────────────────────────────────────

    @app.route('/api/auth/me', methods=['GET'])
    def auth_me():
        if 'employee_id' in session:
            return jsonify({
                'logged_in': True,
                'employee_id': session['employee_id'],
                'name': session.get('employee_name', ''),
                'role': session.get('employee_role', '')
            })
        return jsonify({'logged_in': False}), 401

    # ──────────────────────────────────────────────
    #  API: MACHINES
    # ──────────────────────────────────────────────

    @app.route('/api/machines', methods=['GET'])
    @login_required
    def get_machines():
        machines = Machine.query.all()
        return jsonify([m.to_dict() for m in machines])

    # ──────────────────────────────────────────────
    #  API: REAL-TIME ALERTS
    # ──────────────────────────────────────────────

    OVERLOAD_THRESHOLDS = {
        'cnc': {'limit_kw': 80, 'label': 'CNC Milling Machine'},
        'welding': {'limit_kw': 200, 'label': 'Robotic Welding Arm'},
        'press': {'limit_kw': 150, 'label': 'Hydraulic Press'},
        'paint': {'limit_kw': 150, 'label': 'Paint Booth System'},
    }

    @app.route('/api/alerts', methods=['GET'])
    @login_required
    def get_alerts():
        """Check current power against thresholds and return active alerts."""
        machines_db = Machine.query.all()
        alerts = []
        for m in machines_db:
            latest = EnergyReading.query.filter_by(machine_id=m.id)\
                .order_by(EnergyReading.timestamp.desc()).first()
            if not latest:
                continue
            threshold = OVERLOAD_THRESHOLDS.get(m.machine_type)
            if threshold and latest.power_kw > threshold['limit_kw']:
                alerts.append({
                    'machine_id': m.id,
                    'machine_name': m.name,
                    'machine_type': m.machine_type,
                    'current_power_kw': round(latest.power_kw, 1),
                    'threshold_kw': threshold['limit_kw'],
                    'excess_kw': round(latest.power_kw - threshold['limit_kw'], 1),
                    'excess_pct': round((latest.power_kw - threshold['limit_kw']) / threshold['limit_kw'] * 100, 1),
                    'timestamp': latest.timestamp.isoformat(),
                    'severity': 'critical' if latest.power_kw > threshold['limit_kw'] * 1.3 else 'warning'
                })
        return jsonify({'alerts': alerts, 'count': len(alerts)})


    @app.route('/api/machines/<int:machine_id>', methods=['GET'])
    def get_machine(machine_id):
        machine = Machine.query.get_or_404(machine_id)
        return jsonify(machine.to_dict())

    # ──────────────────────────────────────────────
    #  API: ENERGY READINGS
    # ──────────────────────────────────────────────

    @app.route('/api/energy/current', methods=['GET'])
    def get_current_energy():
        """Get latest reading for each machine."""
        machines = Machine.query.all()
        result = []
        for m in machines:
            latest = EnergyReading.query.filter_by(machine_id=m.id)\
                .order_by(EnergyReading.timestamp.desc()).first()
            if latest:
                data = latest.to_dict()
                data['machine_name'] = m.name
                data['machine_type'] = m.machine_type
                data['rated_power_kw'] = m.rated_power_kw
                data['max_power_kw'] = m.max_power_kw
                result.append(data)
        return jsonify(result)

    @app.route('/api/energy/history/<int:machine_id>', methods=['GET'])
    def get_energy_history(machine_id):
        """Get historical readings for a machine."""
        hours = request.args.get('hours', 168, type=int)  # Default 7 days
        since = datetime.utcnow() - timedelta(hours=hours)
        readings = EnergyReading.query.filter(
            EnergyReading.machine_id == machine_id,
            EnergyReading.timestamp >= since
        ).order_by(EnergyReading.timestamp.asc()).all()
        return jsonify([r.to_dict() for r in readings])

    # ──────────────────────────────────────────────
    #  API: FACTORY OVERVIEW
    # ──────────────────────────────────────────────

    @app.route('/api/factory/overview', methods=['GET'])
    def get_factory_overview():
        """Get factory-wide energy overview."""
        hours = request.args.get('hours', 168, type=int)
        since = datetime.utcnow() - timedelta(hours=hours)
        machines = Machine.query.all()

        all_readings = {}
        for m in machines:
            readings = EnergyReading.query.filter(
                EnergyReading.machine_id == m.id,
                EnergyReading.timestamp >= since
            ).order_by(EnergyReading.timestamp.asc()).all()
            all_readings[m.name] = [r.to_dict() for r in readings]

        overview = ml.get_factory_overview(all_readings)
        return jsonify(overview)

    @app.route('/api/factory/summary', methods=['GET'])
    def get_factory_summary():
        """Get per-machine energy summary."""
        hours = request.args.get('hours', 168, type=int)
        since = datetime.utcnow() - timedelta(hours=hours)
        machines = Machine.query.all()

        all_readings = {}
        for m in machines:
            readings = EnergyReading.query.filter(
                EnergyReading.machine_id == m.id,
                EnergyReading.timestamp >= since
            ).order_by(EnergyReading.timestamp.asc()).all()
            all_readings[m.name] = [r.to_dict() for r in readings]

        summary = ml.get_energy_summary(all_readings)
        return jsonify(summary)

    # ──────────────────────────────────────────────
    #  API: PREDICTIONS
    # ──────────────────────────────────────────────

    @app.route('/api/predictions/overloads/<int:machine_id>', methods=['GET'])
    def predict_overloads(machine_id):
        """Predict overload periods for a machine."""
        machine = Machine.query.get_or_404(machine_id)
        hours_ahead = request.args.get('hours', 24, type=int)
        since = datetime.utcnow() - timedelta(days=7)

        readings = EnergyReading.query.filter(
            EnergyReading.machine_id == machine_id,
            EnergyReading.timestamp >= since
        ).order_by(EnergyReading.timestamp.asc()).all()

        readings_data = [r.to_dict() for r in readings]
        predictions = ml.predict_overloads(readings_data, machine.name, hours_ahead)
        return jsonify({
            'machine': machine.name,
            'predictions': predictions,
            'hours_ahead': hours_ahead
        })

    @app.route('/api/predictions/spikes/<int:machine_id>', methods=['GET'])
    def predict_spikes(machine_id):
        """Predict future energy spikes for a machine."""
        machine = Machine.query.get_or_404(machine_id)
        hours_ahead = request.args.get('hours', 48, type=int)
        since = datetime.utcnow() - timedelta(days=14)

        readings = EnergyReading.query.filter(
            EnergyReading.machine_id == machine_id,
            EnergyReading.timestamp >= since
        ).order_by(EnergyReading.timestamp.asc()).all()

        readings_data = [r.to_dict() for r in readings]
        spikes = ml.predict_energy_spikes(readings_data, machine.name, hours_ahead)
        return jsonify({
            'machine': machine.name,
            'spikes': spikes,
            'hours_ahead': hours_ahead
        })

    @app.route('/api/predictions/all-overloads', methods=['GET'])
    def predict_all_overloads():
        """Predict overloads for all machines."""
        machines = Machine.query.all()
        hours_ahead = request.args.get('hours', 24, type=int)
        since = datetime.utcnow() - timedelta(days=7)
        result = {}

        for m in machines:
            readings = EnergyReading.query.filter(
                EnergyReading.machine_id == m.id,
                EnergyReading.timestamp >= since
            ).order_by(EnergyReading.timestamp.asc()).all()
            readings_data = [r.to_dict() for r in readings]
            result[m.name] = ml.predict_overloads(readings_data, m.name, hours_ahead)

        return jsonify(result)

    @app.route('/api/predictions/all-spikes', methods=['GET'])
    def predict_all_spikes():
        """Predict energy spikes for all machines."""
        machines = Machine.query.all()
        hours_ahead = request.args.get('hours', 48, type=int)
        since = datetime.utcnow() - timedelta(days=14)
        result = {}

        for m in machines:
            readings = EnergyReading.query.filter(
                EnergyReading.machine_id == m.id,
                EnergyReading.timestamp >= since
            ).order_by(EnergyReading.timestamp.asc()).all()
            readings_data = [r.to_dict() for r in readings]
            result[m.name] = ml.predict_energy_spikes(readings_data, m.name, hours_ahead)

        return jsonify(result)

    # ──────────────────────────────────────────────
    #  API: ANALYSIS
    # ──────────────────────────────────────────────

    @app.route('/api/analysis/idle/<int:machine_id>', methods=['GET'])
    def analyze_idle(machine_id):
        """Analyze idle consumption for a machine."""
        machine = Machine.query.get_or_404(machine_id)
        hours = request.args.get('hours', 168, type=int)
        since = datetime.utcnow() - timedelta(hours=hours)

        readings = EnergyReading.query.filter(
            EnergyReading.machine_id == machine_id,
            EnergyReading.timestamp >= since
        ).order_by(EnergyReading.timestamp.asc()).all()

        readings_data = [r.to_dict() for r in readings]
        analysis = ml.analyze_idle_consumption(readings_data, machine.name)
        analysis['machine'] = machine.name
        return jsonify(analysis)

    @app.route('/api/analysis/wastage/<int:machine_id>', methods=['GET'])
    def analyze_wastage(machine_id):
        """Analyze power wastage for a machine."""
        machine = Machine.query.get_or_404(machine_id)
        hours = request.args.get('hours', 168, type=int)
        since = datetime.utcnow() - timedelta(hours=hours)

        readings = EnergyReading.query.filter(
            EnergyReading.machine_id == machine_id,
            EnergyReading.timestamp >= since
        ).order_by(EnergyReading.timestamp.asc()).all()

        readings_data = [r.to_dict() for r in readings]
        analysis = ml.analyze_power_wastage(readings_data, machine.name)
        analysis['machine'] = machine.name
        return jsonify(analysis)

    @app.route('/api/analysis/efficiency/<int:machine_id>', methods=['GET'])
    def analyze_efficiency(machine_id):
        """Get efficiency metrics for a machine."""
        machine = Machine.query.get_or_404(machine_id)
        hours = request.args.get('hours', 168, type=int)
        since = datetime.utcnow() - timedelta(hours=hours)

        readings = EnergyReading.query.filter(
            EnergyReading.machine_id == machine_id,
            EnergyReading.timestamp >= since
        ).order_by(EnergyReading.timestamp.asc()).all()

        readings_data = [r.to_dict() for r in readings]
        metrics = ml.get_efficiency_metrics(readings_data, machine.name)
        metrics['machine'] = machine.name
        return jsonify(metrics)

    # ──────────────────────────────────────────────
    #  API: CHARTS DATA
    # ──────────────────────────────────────────────

    @app.route('/api/charts/hourly/<int:machine_id>', methods=['GET'])
    def get_hourly_chart(machine_id):
        """Get 24-hour consumption profile for charts."""
        machine = Machine.query.get_or_404(machine_id)
        hours = request.args.get('hours', 168, type=int)
        since = datetime.utcnow() - timedelta(hours=hours)

        readings = EnergyReading.query.filter(
            EnergyReading.machine_id == machine_id,
            EnergyReading.timestamp >= since
        ).order_by(EnergyReading.timestamp.asc()).all()

        readings_data = [r.to_dict() for r in readings]
        profile = ml.get_hourly_profile(readings_data)
        return jsonify({'machine': machine.name, 'profile': profile})

    @app.route('/api/charts/daily/<int:machine_id>', methods=['GET'])
    def get_daily_chart(machine_id):
        """Get daily trend data for charts."""
        machine = Machine.query.get_or_404(machine_id)
        since = datetime.utcnow() - timedelta(days=14)

        readings = EnergyReading.query.filter(
            EnergyReading.machine_id == machine_id,
            EnergyReading.timestamp >= since
        ).order_by(EnergyReading.timestamp.asc()).all()

        readings_data = [r.to_dict() for r in readings]
        trend = ml.get_daily_trend(readings_data)
        return jsonify({'machine': machine.name, 'trend': trend})

    @app.route('/api/charts/comparison', methods=['GET'])
    def get_comparison_chart():
        """Get energy comparison data across all machines for pie/bar charts."""
        hours = request.args.get('hours', 168, type=int)
        since = datetime.utcnow() - timedelta(hours=hours)
        machines = Machine.query.all()

        comparison = []
        for m in machines:
            readings = EnergyReading.query.filter(
                EnergyReading.machine_id == m.id,
                EnergyReading.timestamp >= since
            ).order_by(EnergyReading.timestamp.asc()).all()

            total_energy = sum(r.energy_kwh for r in readings)
            total_waste = sum(r.waste_kwh for r in readings)
            idle_energy = sum(r.energy_kwh for r in readings if r.is_idle)
            overloads = sum(1 for r in readings if r.is_overloaded)
            avg_power = sum(r.power_kw for r in readings) / max(1, len(readings))

            comparison.append({
                'machine_id': m.id,
                'name': m.name,
                'type': m.machine_type,
                'total_energy_kwh': round(total_energy, 2),
                'total_waste_kwh': round(total_waste, 2),
                'idle_energy_kwh': round(idle_energy, 2),
                'avg_power_kw': round(avg_power, 2),
                'overloads': overloads,
                'efficiency': round(1 - (total_waste / total_energy) if total_energy > 0 else 0, 3),
                'waste_pct': round((total_waste / total_energy * 100) if total_energy > 0 else 0, 1),
                'idle_pct': round((idle_energy / total_energy * 100) if total_energy > 0 else 0, 1)
            })

        return jsonify(comparison)

    # ──────────────────────────────────────────────
    #  API: GEMINI AI
    # ──────────────────────────────────────────────

    @app.route('/api/ai/chat', methods=['POST'])
    def ai_chat():
        """Chat with Gemini AI about factory energy."""
        data = request.get_json()
        prompt = data.get('message', '')
        if not prompt:
            return jsonify({'error': 'No message provided'}), 400

        # Gather context
        hours = 168
        since = datetime.utcnow() - timedelta(hours=hours)
        machines = Machine.query.all()
        context_parts = []
        for m in machines:
            readings = EnergyReading.query.filter(
                EnergyReading.machine_id == m.id,
                EnergyReading.timestamp >= since
            ).order_by(EnergyReading.timestamp.asc()).all()
            if readings:
                total_e = sum(r.energy_kwh for r in readings)
                total_w = sum(r.waste_kwh for r in readings)
                context_parts.append(
                    f"{m.name}: {total_e:.0f} kWh total, {total_w:.0f} kWh waste, "
                    f"current {readings[-1].power_kw:.1f} kW"
                )

        context = "\n".join(context_parts)
        result = gemini.get_insight(prompt, context)
        return jsonify(result)

    @app.route('/api/ai/analyze', methods=['GET'])
    def ai_analyze():
        """Get AI analysis of the entire factory."""
        hours = request.args.get('hours', 168, type=int)
        since = datetime.utcnow() - timedelta(hours=hours)
        machines = Machine.query.all()

        all_readings = {}
        for m in machines:
            readings = EnergyReading.query.filter(
                EnergyReading.machine_id == m.id,
                EnergyReading.timestamp >= since
            ).order_by(EnergyReading.timestamp.asc()).all()
            all_readings[m.name] = [r.to_dict() for r in readings]

        overview = ml.get_factory_overview(all_readings)
        analysis = gemini.analyze_factory(overview)
        return jsonify(analysis)

    @app.route('/api/ai/status', methods=['GET'])
    def ai_status():
        """Check if Gemini API is available."""
        return jsonify({
            'gemini_available': gemini.is_available(),
            'engine': 'gemini-2.5-flash' if gemini.is_available() else 'local-rule-engine'
        })

    # ──────────────────────────────────────────────
    #  ERROR HANDLERS
    # ──────────────────────────────────────────────

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({'error': 'Not found'}), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({'error': 'Internal server error'}), 500

    return app


if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        db.create_all()
    print("\nAuto-Volt Energy Prediction System starting...")
    print("Dashboard: http://localhost:5000")
    print("API Base:  http://localhost:5000/api")
    app.run(debug=True, host='0.0.0.0', port=5000)
