
import requests
import csv
import io
import os
import math
import numpy as np
from datetime import datetime, timedelta, timezone

from sgp4.api import Satrec, SatrecArray, jday
from sgp4 import omm
import reverse_geocoder as rg
import pycountry

from physics_model import EARTH_RADIUS_KM

DATA_FOLDER = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "data"
)


def download_group_data(group, timeout=40):
    """Sirf download karta hai (internet wala hissa)."""
    url = (
        "https://celestrak.org/NORAD/elements/gp.php"
        f"?GROUP={group}&FORMAT=CSV"
    )

    response = requests.get(
        url,
        timeout=timeout,
        headers={"User-Agent": "SatelliteOrbitSimulator/1.0"}
    )
    response.raise_for_status()

    return list(csv.DictReader(io.StringIO(response.text)))


def load_saved_group_data(group):
    """Repo mein rakhi hui saved copy (data/<group>.csv) parhta hai."""
    path = os.path.join(DATA_FOLDER, f"{group}.csv")

    with open(path, newline="", encoding="utf-8") as file:
        data = list(csv.DictReader(file))
        print("SAVED DATA TYPE:", type(data))
        print("SAVED DATA SAMPLE:", data[:1])
        return data


def get_snapshot_date():
    """Saved data kab download hua tha (text), warna None."""
    path = os.path.join(DATA_FOLDER, "snapshot_Sdate.txt")

    try:
        with open(path, encoding="utf-8") as file:
            return file.read().strip()
    except OSError:
        return None


def calculate_group_positions(rows, category):
    """Sirf hisaab karta hai (internet nahi)."""
    now = datetime.now(timezone.utc)

    jd, fr = jday(
        now.year,
        now.month,
        now.day,
        now.hour,
        now.minute,
        now.second + now.microsecond / 1_000_000
    )

    results = []

    t = (jd + fr - 2451545.0) / 36525.0

    gmst = (
        280.46061837
        + 360.98564736629 * (jd + fr - 2451545.0)
        + 0.000387933 * t**2
        - t**3 / 38710000
    )

    angle = math.radians(gmst % 360)

    cos_angle = math.cos(angle)
    sin_angle = math.sin(angle)

    for fields in rows:
        try:
            satellite = Satrec()
            omm.initialize(satellite, fields)

            error, position, velocity = satellite.sgp4(jd, fr)

            if error != 0:
                continue

            x, y, z = position
            vx, vy, vz = velocity

            earth_x = cos_angle * x + sin_angle * y
            earth_y = -sin_angle * x + cos_angle * y

            speed = math.sqrt(vx**2 + vy**2 + vz**2)

            radius = math.sqrt(
                earth_x**2 + earth_y**2 + z**2
            )

            latitude = math.degrees(
                math.asin(z / radius)
            )

            longitude = math.degrees(
                math.atan2(earth_y, earth_x)
            )

            altitude = math.sqrt(x**2 + y**2 + z**2) - EARTH_RADIUS_KM

            results.append({
                "name": fields.get("OBJECT_NAME", "Unknown"),
                "x": earth_x,
                "y": earth_y,
                "z": z,
                "altitude": altitude,
                "speed": speed,
                "latitude": latitude,
                "longitude": longitude,
                "country_above": "Unknown",
                "category": category,
                "norad_id": satellite.satnum
            })

        except (ValueError, TypeError, KeyError):
            continue

    # Perform country lookup for all objects together
    if results:
        coordinates = [
            (item["latitude"], item["longitude"])
            for item in results
        ]

        locations = rg.search(coordinates, mode=1)

        for item, location in zip(results, locations):
            country_code = location["cc"]

            country_info = pycountry.countries.get(
                alpha_2=country_code
            )

            item["country_above"] = (
                country_info.name
                if country_info
                else "Unknown"
            )

    return results


def get_group_positions(group, category):
    """Purane code ke liye: download + hisaab ek saath."""
    return calculate_group_positions(
        download_group_data(group), category
    )


def calculate_ground_track(fields, minutes=90, step_seconds=30):
    """Satellite ka agle 'minutes' ka raasta (latitude, longitude) deta hai."""

    satellite = Satrec()
    omm.initialize(satellite, fields)

    start = datetime.now(timezone.utc)
    track = []

    for seconds in range(0, minutes * 60 + 1, step_seconds):
        moment = start + timedelta(seconds=seconds)

        jd, fr = jday(
            moment.year,
            moment.month,
            moment.day,
            moment.hour,
            moment.minute,
            moment.second + moment.microsecond / 1_000_000
        )

        error, position, velocity = satellite.sgp4(jd, fr)

        if error != 0:
            continue

        x, y, z = position

        # Earth ki rotation (GMST) - upar wale function jaisa hi
        t = (jd + fr - 2451545.0) / 36525.0

        gmst = (
            280.46061837
            + 360.98564736629 * (jd + fr - 2451545.0)
            + 0.000387933 * t**2
            - t**3 / 38710000
        )

        angle = math.radians(gmst % 360)

        earth_x = math.cos(angle) * x + math.sin(angle) * y
        earth_y = -math.sin(angle) * x + math.cos(angle) * y

        radius = math.sqrt(earth_x**2 + earth_y**2 + z**2)

        latitude = math.degrees(math.asin(z / radius))
        longitude = math.degrees(math.atan2(earth_y, earth_x))

        track.append((latitude, longitude))

    return track


def _julian_arrays(times):
    """datetime list ko sgp4 ke liye (jd, fr) arrays mein badalta hai."""
    jd_list = []
    fr_list = []

    for moment in times:
        jd, fr = jday(
            moment.year,
            moment.month,
            moment.day,
            moment.hour,
            moment.minute,
            moment.second + moment.microsecond / 1_000_000
        )
        jd_list.append(jd)
        fr_list.append(fr)

    return np.array(jd_list), np.array(fr_list)


def find_close_approaches(
    target_fields,
    other_objects,
    minutes=90,
    step_seconds=30,
    top_n=5,
):
    """
    Selected object ke sabse qareeb aane wale objects dhoondta hai.

    other_objects: [(category, fields), ...]
    Return: list of dicts (name, category, distance_km, time)
    """

    target = Satrec()
    omm.initialize(target, target_fields)

    others = []
    info = []

    for category, fields in other_objects:
        try:
            sat = Satrec()
            omm.initialize(sat, fields)
        except (ValueError, TypeError, KeyError):
            continue

        if sat.satnum == target.satnum:
            continue

        others.append(sat)
        info.append((fields.get("OBJECT_NAME", "Unknown"), category))

    if not others:
        return []

    start = datetime.now(timezone.utc)

    times = [
        start + timedelta(seconds=sec)
        for sec in range(0, minutes * 60 + 1, step_seconds)
    ]

    jd, fr = _julian_arrays(times)

    # Pehla pass: sab objects ko har 'step_seconds' par check karo
    target_err, target_pos, _ = target.sgp4_array(jd, fr)
    err, pos, _ = SatrecArray(others).sgp4(jd, fr)

    distance = np.linalg.norm(
        pos - target_pos[None, :, :], axis=2
    )

    distance[err != 0] = np.inf
    distance[:, target_err != 0] = np.inf
    distance[np.isnan(distance)] = np.inf

    # Docked / saath chalne wale objects (jaise ISS ke modules) ko hatao:
    # agar poore 90 minute mein doori 10 km se kam rahe to wo saath hain
    largest_distance = np.where(
        np.isfinite(distance), distance, -1
    ).max(axis=1)

    distance[largest_distance < 10] = np.inf

    best_step = distance.argmin(axis=1)
    best_distance = distance[np.arange(len(others)), best_step]

    candidates = np.argsort(best_distance)[:top_n]

    # Doosra pass: sirf top objects ko har 1 second par dobara check karo
    results = []

    for index in candidates:
        if not np.isfinite(best_distance[index]):
            continue

        center = times[best_step[index]]

        fine_times = [
            center + timedelta(seconds=sec)
            for sec in range(-step_seconds, step_seconds + 1)
        ]

        fine_jd, fine_fr = _julian_arrays(fine_times)

        e1, p1, _ = target.sgp4_array(fine_jd, fine_fr)
        e2, p2, _ = others[index].sgp4_array(fine_jd, fine_fr)

        fine_distance = np.linalg.norm(p1 - p2, axis=1)
        fine_distance[(e1 != 0) | (e2 != 0)] = np.inf
        fine_distance[np.isnan(fine_distance)] = np.inf

        best = int(fine_distance.argmin())

        if not np.isfinite(fine_distance[best]):
            continue

        name, category = info[index]

        results.append({
            "name": name,
            "category": category,
            "distance_km": float(fine_distance[best]),
            "time": fine_times[best],
        })

    results.sort(key=lambda item: item["distance_km"])

    return results
