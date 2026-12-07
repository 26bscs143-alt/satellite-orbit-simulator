
import numpy as np

from physics_model import (
    orbital_radius,
    orbital_velocity,
    orbital_period,
)


def simulate_orbit(altitude_km, inclination_deg=0, points=500):
    """
    Simulate an ideal circular satellite orbit.

    Returns satellite position and velocity data.
    """

    radius = orbital_radius(altitude_km)
    speed = orbital_velocity(altitude_km)
    period = orbital_period(altitude_km)

    # Time values for one complete orbit
    time = np.linspace(0, period, points)

    # Angular position
    angle = 2 * np.pi * time / period

    # Circular orbit coordinates
    x = radius * np.cos(angle)
    y = radius * np.sin(angle)

    # Apply orbital inclination
    inclination = np.radians(inclination_deg)

    y_inclined = y * np.cos(inclination)
    z = y * np.sin(inclination)

    # Velocity components
    vx = -speed * np.sin(angle)
    vy = speed * np.cos(angle) * np.cos(inclination)
    vz = speed * np.cos(angle) * np.sin(inclination)

    return {
        "time": time,
        "x": x,
        "y": y_inclined,
        "z": z,
        "vx": vx,
        "vy": vy,
        "vz": vz,
        "speed": speed,
        "period": period,
        "radius": radius,
    }
