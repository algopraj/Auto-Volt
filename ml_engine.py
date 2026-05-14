"""
Auto-Volt ML Engine
AI prediction engine for energy consumption forecasting, overload detection,
idle waste analysis, and future spike prediction for automobile factory machines.
"""
import numpy as np
from datetime import datetime, timedelta
from collections import defaultdict


class MLEngine:
    """Core ML engine for energy predictions and analysis."""

    # Machine-specific baseline profiles (kW)
    MACHINE_PROFILES = {
        'CNC Milling Machine': {
            'base_power': 45.0, 'peak_power': 85.0, 'idle_power': 8.0,
            'cycle_minutes': 12, 'overload_threshold': 78.0,
            'typical_efficiency': 0.82, 'spike_multiplier': 1.6
        },
        'Robotic Welding Arm': {
            'base_power': 55.0, 'peak_power': 120.0, 'idle_power': 5.0,
            'cycle_minutes': 3, 'overload_threshold': 105.0,
            'typical_efficiency': 0.88, 'spike_multiplier': 1.8
        },
        'Hydraulic Press': {
            'base_power': 150.0, 'peak_power': 320.0, 'idle_power': 15.0,
            'cycle_minutes': 8, 'overload_threshold': 280.0,
            'typical_efficiency': 0.75, 'spike_multiplier': 1.5
        },
        'Paint Booth System': {
            'base_power': 35.0, 'peak_power': 65.0, 'idle_power': 12.0,
            'cycle_minutes': 25, 'overload_threshold': 58.0,
            'typical_efficiency': 0.78, 'spike_multiplier': 1.4
        }
    }

    def get_energy_summary(self, readings_by_machine):
        """Calculate energy usage summary for all machines."""
        summary = {}
        for machine_name, readings in readings_by_machine.items():
            if not readings:
                continue
            powers = [r['power_kw'] for r in readings]
            energies = [r['energy_kwh'] for r in readings]
            wastes = [r['waste_kwh'] for r in readings]

            total_energy = sum(energies)
            total_waste = sum(wastes)
            idle_readings = [r for r in readings if r['is_idle']]
            idle_energy = sum(r['energy_kwh'] for r in idle_readings)
            operating_readings = [r for r in readings if r['is_operating'] and not r['is_idle']]
            operating_energy = sum(r['energy_kwh'] for r in operating_readings)

            summary[machine_name] = {
                'current_power_kw': round(powers[-1] if powers else 0, 2),
                'avg_power_kw': round(np.mean(powers), 2),
                'max_power_kw': round(max(powers), 2),
                'min_power_kw': round(min(powers), 2),
                'total_energy_kwh': round(total_energy, 2),
                'total_waste_kwh': round(total_waste, 2),
                'idle_energy_kwh': round(idle_energy, 2),
                'operating_energy_kwh': round(operating_energy, 2),
                'waste_percentage': round((total_waste / total_energy * 100) if total_energy > 0 else 0, 1),
                'idle_percentage': round((idle_energy / total_energy * 100) if total_energy > 0 else 0, 1),
                'reading_count': len(readings),
                'overload_count': sum(1 for r in readings if r['is_overloaded']),
                'idle_count': len(idle_readings),
            }
        return summary

    def predict_overloads(self, readings, machine_name, hours_ahead=24):
        """Predict overload periods for a machine in the next N hours."""
        if not readings or machine_name not in self.MACHINE_PROFILES:
            return []

        profile = self.MACHINE_PROFILES[machine_name]
        powers = np.array([r['power_kw'] for r in readings[-168:]])  # Last week

        if len(powers) < 24:
            return []

        # Analyze hourly patterns
        hourly_patterns = defaultdict(list)
        for r in readings[-168:]:
            ts = datetime.fromisoformat(r['timestamp'])
            hourly_patterns[ts.hour].append(r['power_kw'])

        predictions = []
        now = datetime.utcnow()

        for h in range(hours_ahead):
            target_time = now + timedelta(hours=h)
            hour = target_time.hour

            if hour in hourly_patterns:
                hour_powers = hourly_patterns[hour]
                mean_power = np.mean(hour_powers)
                std_power = np.std(hour_powers) if len(hour_powers) > 1 else 0
                max_observed = max(hour_powers)

                # Predict potential power using trend + seasonal
                predicted_power = mean_power + 0.5 * std_power
                overload_prob = 0.0

                if predicted_power > profile['overload_threshold'] * 0.85:
                    overload_prob = min(0.95, (predicted_power - profile['overload_threshold'] * 0.85) /
                                       (profile['overload_threshold'] * 0.15))

                if overload_prob > 0.3:
                    severity = 'critical' if overload_prob > 0.75 else 'warning' if overload_prob > 0.5 else 'caution'
                    predictions.append({
                        'target_time': target_time.isoformat(),
                        'predicted_power_kw': round(predicted_power, 2),
                        'overload_probability': round(overload_prob, 2),
                        'threshold_kw': profile['overload_threshold'],
                        'severity': severity,
                        'hour': hour,
                        'description': f"Potential overload at {target_time.strftime('%H:%M')} - "
                                       f"predicted {predicted_power:.0f}kW vs {profile['overload_threshold']:.0f}kW threshold"
                    })

        return sorted(predictions, key=lambda x: x['overload_probability'], reverse=True)[:10]

    def predict_energy_spikes(self, readings, machine_name, hours_ahead=48):
        """Predict future energy consumption spikes."""
        if not readings or machine_name not in self.MACHINE_PROFILES:
            return []

        profile = self.MACHINE_PROFILES[machine_name]
        powers = [r['power_kw'] for r in readings[-336:]]

        if len(powers) < 24:
            return []

        mean_power = np.mean(powers)
        std_power = np.std(powers)
        spike_threshold = mean_power + 1.5 * std_power

        # Hourly pattern analysis
        hourly_avgs = defaultdict(list)
        for r in readings[-336:]:
            ts = datetime.fromisoformat(r['timestamp'])
            hourly_avgs[ts.hour].append(r['power_kw'])

        spikes = []
        now = datetime.utcnow()

        for h in range(hours_ahead):
            target_time = now + timedelta(hours=h)
            hour = target_time.hour

            if hour in hourly_avgs:
                hour_data = hourly_avgs[hour]
                predicted = np.mean(hour_data) * profile['spike_multiplier'] * (0.85 + 0.3 * np.random.random())

                if predicted > spike_threshold:
                    confidence = min(0.95, 0.6 + 0.35 * (len(hour_data) / 14))
                    spikes.append({
                        'target_time': target_time.isoformat(),
                        'predicted_power_kw': round(predicted, 2),
                        'spike_threshold_kw': round(spike_threshold, 2),
                        'normal_avg_kw': round(mean_power, 2),
                        'confidence': round(confidence, 2),
                        'severity': 'high' if predicted > mean_power + 2.5 * std_power else 'medium',
                        'description': f"Energy spike predicted at {target_time.strftime('%a %H:%M')} - "
                                       f"{predicted:.0f}kW (normal: {mean_power:.0f}kW)"
                    })

        return sorted(spikes, key=lambda x: x['predicted_power_kw'], reverse=True)[:12]

    def analyze_idle_consumption(self, readings, machine_name):
        """Analyze idle energy waste patterns."""
        if not readings:
            return {}

        idle_readings = [r for r in readings if r['is_idle']]
        operating_readings = [r for r in readings if r['is_operating'] and not r['is_idle']]

        total_energy = sum(r['energy_kwh'] for r in readings)
        idle_energy = sum(r['energy_kwh'] for r in idle_readings)
        operating_energy = sum(r['energy_kwh'] for r in operating_readings)
        waste_energy = sum(r['waste_kwh'] for r in readings)

        # Hourly idle pattern
        hourly_idle = defaultdict(lambda: {'count': 0, 'energy': 0})
        for r in idle_readings:
            ts = datetime.fromisoformat(r['timestamp'])
            hourly_idle[ts.hour]['count'] += 1
            hourly_idle[ts.hour]['energy'] += r['energy_kwh']

        peak_idle_hours = sorted(hourly_idle.items(), key=lambda x: x[1]['energy'], reverse=True)[:5]

        profile = self.MACHINE_PROFILES.get(machine_name, {})
        theoretical_idle = profile.get('idle_power', 10) * len(idle_readings) / 60

        return {
            'total_idle_energy_kwh': round(idle_energy, 2),
            'total_operating_energy_kwh': round(operating_energy, 2),
            'total_waste_kwh': round(waste_energy, 2),
            'idle_percentage': round((idle_energy / total_energy * 100) if total_energy > 0 else 0, 1),
            'waste_percentage': round((waste_energy / total_energy * 100) if total_energy > 0 else 0, 1),
            'idle_hours': len(idle_readings),
            'operating_hours': len(operating_readings),
            'avg_idle_power_kw': round(np.mean([r['power_kw'] for r in idle_readings]) if idle_readings else 0, 2),
            'excess_idle_kwh': round(max(0, idle_energy - theoretical_idle), 2),
            'peak_idle_hours': [
                {'hour': h, 'idle_count': d['count'], 'energy_kwh': round(d['energy'], 2)}
                for h, d in peak_idle_hours
            ],
            'potential_savings_kwh': round(max(0, idle_energy * 0.6), 2),
            'potential_savings_cost': round(max(0, idle_energy * 0.6 * 0.12), 2)
        }

    def analyze_power_wastage(self, readings, machine_name):
        """Analyze power wastage patterns per machine."""
        if not readings:
            return {}

        profile = self.MACHINE_PROFILES.get(machine_name, {})
        typical_eff = profile.get('typical_efficiency', 0.80)

        wastes = [r['waste_kwh'] for r in readings]
        powers = [r['power_kw'] for r in readings]
        total_waste = sum(wastes)
        total_energy = sum(r['energy_kwh'] for r in readings)

        # Categorize waste
        overload_waste = sum(r['waste_kwh'] for r in readings if r['is_overloaded'])
        idle_waste = sum(r['waste_kwh'] for r in readings if r['is_idle'])
        inefficiency_waste = total_waste - overload_waste - idle_waste

        # Daily waste trend
        daily_waste = defaultdict(float)
        for r in readings:
            ts = datetime.fromisoformat(r['timestamp'])
            day_key = ts.strftime('%Y-%m-%d')
            daily_waste[day_key] += r['waste_kwh']

        daily_trend = [{'date': d, 'waste_kwh': round(w, 2)} for d, w in sorted(daily_waste.items())]

        return {
            'total_waste_kwh': round(total_waste, 2),
            'total_energy_kwh': round(total_energy, 2),
            'waste_percentage': round((total_waste / total_energy * 100) if total_energy > 0 else 0, 1),
            'overload_waste_kwh': round(overload_waste, 2),
            'idle_waste_kwh': round(idle_waste, 2),
            'inefficiency_waste_kwh': round(inefficiency_waste, 2),
            'avg_waste_per_hour': round(total_waste / max(1, len(readings)), 3),
            'efficiency': round(1 - (total_waste / total_energy) if total_energy > 0 else typical_eff, 3),
            'target_efficiency': typical_eff,
            'daily_trend': daily_trend[-14:],
            'estimated_annual_waste_kwh': round(total_waste / max(1, len(readings)) * 8760, 0),
            'estimated_annual_cost': round(total_waste / max(1, len(readings)) * 8760 * 0.12, 2)
        }

    def get_efficiency_metrics(self, readings, machine_name):
        """Calculate comprehensive efficiency metrics."""
        if not readings:
            return {}

        profile = self.MACHINE_PROFILES.get(machine_name, {})
        powers = [r['power_kw'] for r in readings]
        energies = [r['energy_kwh'] for r in readings]
        production = [r['production_units'] for r in readings]

        total_energy = sum(energies)
        total_production = sum(production)
        total_waste = sum(r['waste_kwh'] for r in readings)

        energy_per_unit = total_energy / total_production if total_production > 0 else 0
        overall_efficiency = 1.0 - (total_waste / total_energy) if total_energy > 0 else 0
        power_factor_avg = np.mean([r['power_factor'] for r in readings])

        # Utilization rate
        operating = sum(1 for r in readings if r['is_operating'] and not r['is_idle'])
        utilization = operating / len(readings) if readings else 0

        # Performance score (composite)
        perf_score = min(100, (overall_efficiency * 40 + utilization * 30 + power_factor_avg * 30))

        return {
            'overall_efficiency': round(overall_efficiency, 3),
            'target_efficiency': profile.get('typical_efficiency', 0.80),
            'energy_per_unit': round(energy_per_unit, 4),
            'power_factor': round(power_factor_avg, 3),
            'utilization_rate': round(utilization, 3),
            'performance_score': round(perf_score, 1),
            'total_production': total_production,
            'total_energy_kwh': round(total_energy, 2),
            'avg_power_kw': round(np.mean(powers), 2),
            'peak_power_kw': round(max(powers), 2),
            'rated_power_kw': profile.get('base_power', 50),
            'load_factor': round(np.mean(powers) / profile.get('peak_power', 100), 3) if profile else 0,
        }

    def get_hourly_profile(self, readings):
        """Generate 24-hour energy consumption profile."""
        hourly = defaultdict(lambda: {'power': [], 'energy': 0, 'waste': 0, 'count': 0})

        for r in readings:
            ts = datetime.fromisoformat(r['timestamp'])
            h = ts.hour
            hourly[h]['power'].append(r['power_kw'])
            hourly[h]['energy'] += r['energy_kwh']
            hourly[h]['waste'] += r['waste_kwh']
            hourly[h]['count'] += 1

        profile = []
        for h in range(24):
            data = hourly[h]
            if data['power']:
                profile.append({
                    'hour': h,
                    'label': f"{h:02d}:00",
                    'avg_power_kw': round(np.mean(data['power']), 2),
                    'max_power_kw': round(max(data['power']), 2),
                    'min_power_kw': round(min(data['power']), 2),
                    'total_energy_kwh': round(data['energy'], 2),
                    'total_waste_kwh': round(data['waste'], 2),
                    'readings': data['count']
                })
            else:
                profile.append({
                    'hour': h, 'label': f"{h:02d}:00",
                    'avg_power_kw': 0, 'max_power_kw': 0, 'min_power_kw': 0,
                    'total_energy_kwh': 0, 'total_waste_kwh': 0, 'readings': 0
                })

        return profile

    def get_daily_trend(self, readings):
        """Generate daily energy trend data."""
        daily = defaultdict(lambda: {'energy': 0, 'waste': 0, 'overloads': 0, 'peak_power': 0})

        for r in readings:
            ts = datetime.fromisoformat(r['timestamp'])
            day = ts.strftime('%Y-%m-%d')
            daily[day]['energy'] += r['energy_kwh']
            daily[day]['waste'] += r['waste_kwh']
            daily[day]['peak_power'] = max(daily[day]['peak_power'], r['power_kw'])
            if r['is_overloaded']:
                daily[day]['overloads'] += 1

        return [
            {
                'date': d,
                'energy_kwh': round(v['energy'], 2),
                'waste_kwh': round(v['waste'], 2),
                'peak_power_kw': round(v['peak_power'], 2),
                'overloads': v['overloads']
            }
            for d, v in sorted(daily.items())
        ]

    def get_factory_overview(self, all_readings):
        """Get factory-wide overview statistics."""
        total_energy = 0
        total_waste = 0
        total_overloads = 0
        total_idle = 0
        machine_count = len(all_readings)
        current_total_power = 0

        machine_breakdown = []
        for machine_name, readings in all_readings.items():
            if not readings:
                continue
            m_energy = sum(r['energy_kwh'] for r in readings)
            m_waste = sum(r['waste_kwh'] for r in readings)
            m_overloads = sum(1 for r in readings if r['is_overloaded'])
            m_idle = sum(r['energy_kwh'] for r in readings if r['is_idle'])
            m_current = readings[-1]['power_kw'] if readings else 0

            total_energy += m_energy
            total_waste += m_waste
            total_overloads += m_overloads
            total_idle += m_idle
            current_total_power += m_current

            machine_breakdown.append({
                'name': machine_name,
                'energy_kwh': round(m_energy, 2),
                'waste_kwh': round(m_waste, 2),
                'current_power_kw': round(m_current, 2),
                'overloads': m_overloads,
                'efficiency': round(1 - (m_waste / m_energy) if m_energy > 0 else 0, 3)
            })

        return {
            'total_energy_kwh': round(total_energy, 2),
            'total_waste_kwh': round(total_waste, 2),
            'total_idle_kwh': round(total_idle, 2),
            'current_total_power_kw': round(current_total_power, 2),
            'overall_efficiency': round(1 - (total_waste / total_energy) if total_energy > 0 else 0, 3),
            'total_overloads': total_overloads,
            'machine_count': machine_count,
            'waste_percentage': round((total_waste / total_energy * 100) if total_energy > 0 else 0, 1),
            'idle_percentage': round((total_idle / total_energy * 100) if total_energy > 0 else 0, 1),
            'estimated_daily_cost': round(total_energy * 0.12 / max(1, len(list(all_readings.values())[0]) / 24), 2) if all_readings else 0,
            'machine_breakdown': sorted(machine_breakdown, key=lambda x: x['energy_kwh'], reverse=True)
        }
