import math

from physics_model import (
    orbital_radius,
    orbital_velocity,
    orbital_period,
    gravitational_acceleration,
    orbital_energy_per_kg,
)

# Well-known real values to compare the model against.
# (altitude km, velocity km/s, period hours, name)
REFERENCE_ORBITS = [
    (400, 7.67, 1.54, "ISS / LEO"),
    (20200, 3.87, 11.967, "GPS / MEO"),
    (35786, 3.07, 23.934, "Geostationary"),
]

VELOCITY_TOLERANCE_PERCENT = 1.0
PERIOD_TOLERANCE_PERCENT = 1.0


def percent_error(value, expected):
    return abs(value - expected) / expected * 100


def run_validation():
    results = []

    for altitude, expected_velocity, expected_period, name in REFERENCE_ORBITS:
        radius = orbital_radius(altitude)
        velocity = orbital_velocity(altitude) / 1000      # km/s
        period = orbital_period(altitude) / 3600          # hours
        acceleration = gravitational_acceleration(altitude)
        energy = orbital_energy_per_kg(altitude)

        velocity_error = percent_error(velocity, expected_velocity)
        period_error = percent_error(period, expected_period)

        passed = (
            all(math.isfinite(v) for v in
                (radius, velocity, period, acceleration, energy))
            and energy < 0   # bound orbit has negative energy
            and velocity_error < VELOCITY_TOLERANCE_PERCENT
            and period_error < PERIOD_TOLERANCE_PERCENT
        )

        results.append({
            "Orbit": name,
            "Altitude (km)": altitude,
            "Velocity (km/s)": round(velocity, 3),
            "Real Velocity (km/s)": expected_velocity,
            "Period (hours)": round(period, 3),
            "Real Period (hours)": expected_period,
            "Period Error (%)": round(period_error, 3),
            "Status": "PASS" if passed else "FAIL",
        })

    return results
