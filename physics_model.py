
import math

# Satellite Orbit Simulator
# Physics calculations for circular orbits around Earth

# Earth's physical constants
G = 6.67430e-11              # Gravitational constant (N m^2/kg^2)
EARTH_MASS = 5.972e24        # Mass of Earth (kg)
EARTH_RADIUS = 6.371e6       # Mean radius of Earth (meters)
EARTH_RADIUS_KM = EARTH_RADIUS / 1000

# Earth's standard gravitational parameter
MU = G * EARTH_MASS


def orbital_radius(altitude_km):
    """Calculate distance from Earth's center."""
    altitude_m = altitude_km * 1000
    return EARTH_RADIUS + altitude_m


def orbital_velocity(altitude_km):
    """Calculate circular orbital velocity in m/s."""
    radius = orbital_radius(altitude_km)
    return (MU / radius) ** 0.5


def orbital_period(altitude_km):
    """Calculate orbital period in seconds."""
    radius = orbital_radius(altitude_km)
    return 2 * math.pi * (radius ** 3 / MU) ** 0.5


def gravitational_acceleration(altitude_km):
    """Calculate gravitational acceleration in m/s^2."""
    radius = orbital_radius(altitude_km)
    return MU / (radius ** 2)


def orbital_energy_per_kg(altitude_km):
    """Calculate specific orbital energy in J/kg."""
    radius = orbital_radius(altitude_km)
    return -MU / (2 * radius)
