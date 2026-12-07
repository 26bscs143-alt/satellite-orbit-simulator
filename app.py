
import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import requests
from datetime import datetime, timezone
from orbit_positions import (
    download_group_data,
    load_saved_group_data,
    get_snapshot_date,
    calculate_group_positions,
    calculate_ground_track,
    find_close_approaches,
)
import os
from PIL import Image

from physics_model import (
    EARTH_RADIUS,
    orbital_radius,
    orbital_velocity,
    orbital_period,
    gravitational_acceleration,
    orbital_energy_per_kg,
)

from simulation import simulate_orbit
from validation import run_validation


# =========================================
# REAL SATELLITE DATA LOADER
# =========================================

SATELLITE_GROUPS = [
    ("stations", "Space Stations"),
    ("gnss", "Navigation Satellites"),
    ("weather", "Weather Satellites"),
    ("fengyun-1c-debris", "Space Debris"),
    ("iridium-33-debris", "Space Debris"),
    ("cosmos-2251-debris", "Space Debris"),
]


@st.cache_data(ttl=7200, show_spinner=False)
def load_raw_catalog(include_starlink=False):
    """Internet se data download karta hai (har 2 ghante mein ek dafa)."""

    raw_groups = []
    errors = []

    groups = list(SATELLITE_GROUPS)

    if include_starlink:
        groups.append(("starlink", "Starlink"))

    live_ok = True
    used_saved = False

    
    for group, category in groups:
        rows = None

        # Pehle live download try karo
        if live_ok:
            try:
                rows = download_group_data(group, timeout=(5, 20))
            except requests.RequestException as e:
                errors.append(
                    f"{group}: CelesTrak connection failed: "
                    f"{type(e).__name__}: {e}"
                )
                live_ok = False

        # Live data na mile to saved copy use karo
                if rows is None:
                    try:
                        rows = load_saved_group_data(group)
                        used_saved = True

                    except OSError as e:
                        errors.append(
                          f"{group}: saved file error: {type(e).__name__}: {e}"
                    )
                    continue
        raw_groups.append((category, rows))


    if used_saved:
        saved_date = get_snapshot_date() or "an earlier date"
        errors.append(
            "Live CelesTrak data could not be reached from this server. "
            f"Showing a saved copy of the orbital data from {saved_date}, "
            "so satellite positions are approximate."
        )

    return raw_groups, errors


@st.cache_data(ttl=60, show_spinner=False)
def load_catalog_positions(include_starlink=False):
    """Positions ka hisaab karta hai (har 60 second baad dobara)."""

    raw_groups, errors = load_raw_catalog(include_starlink)

    all_positions = []
    
        for category, rows in raw_groups:
                if rows is None:
                    errors.append(f"{category}: data is None")
                    continue

                 all_positions.extend(
                            calculate_group_positions(rows, category)
        )
    updated_at = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")

    return all_positions, errors, updated_at



def find_raw_row(norad_id, include_starlink=False):
    """NORAD ID se satellite ka raw orbital data dhoondta hai."""

    raw_groups, _ = load_raw_catalog(include_starlink)

    for category, rows in raw_groups:
        for row in rows:
            if str(row.get("NORAD_CAT_ID")) == str(norad_id):
                return row

    return None



# =========================================
# PAGE CONFIGURATION
# =========================================

st.set_page_config(
    page_title="Satellite Orbit Simulator",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)



# =========================================
# FUTURISTIC SPACE MISSION CONTROL DESIGN
# =========================================

st.markdown("""
<style>

/* MAIN BACKGROUND */
.stApp {
    background:
        radial-gradient(ellipse at 15% 0%, #14294a 0%, transparent 38%),
        radial-gradient(ellipse at 90% 15%, #21133e 0%, transparent 35%),
        #070b14;
    color: #e8f1ff;
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1500px;
}

/* SIDEBAR */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #101b30, #090f1c);
    border-right: 1px solid #263d5d;
}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] label {
    color: #e8f1ff !important;
}

/* HEADINGS */
h1, h2, h3 {
    color: #f1f6ff !important;
    letter-spacing: -0.5px;
}

h1 {
    font-size: 2.8rem !important;
    font-weight: 850 !important;
}

h2, h3 {
    font-weight: 750 !important;
}

/* TEXT */
p, label, li {
    color: #b7c8df;
}

/* METRIC CARDS */
[data-testid="stMetric"] {
    background: linear-gradient(145deg, #14243b, #0d1728);
    border: 1px solid #294466;
    border-radius: 16px;
    padding: 20px 18px;
    box-shadow: 0 8px 25px rgba(0, 0, 0, 0.22);
    transition: all 0.25s ease;
}

[data-testid="stMetric"]:hover {
    border-color: #00d9ff;
    transform: translateY(-4px);
    box-shadow: 0 8px 28px rgba(0, 217, 255, 0.12);
}

[data-testid="stMetricLabel"] {
    color: #9db5d3 !important;
    font-weight: 600;
}

[data-testid="stMetricValue"] {
    color: #00e5ff !important;
    font-weight: 800;
}

/* BUTTONS */
.stButton > button {
    background: linear-gradient(110deg, #087fa8, #5542b9);
    color: white;
    border: 1px solid #399bc9;
    border-radius: 10px;
    font-weight: 700;
    transition: all 0.25s ease;
}

.stButton > button:hover {
    border-color: #00e5ff;
    box-shadow: 0 0 18px rgba(0, 229, 255, 0.25);
}

/* INPUTS */
.stSelectbox div[data-baseweb="select"],
.stMultiSelect div[data-baseweb="select"],
.stTextInput input,
.stNumberInput input {
    background-color: #111e31;
    border-radius: 9px;
}

/* DIVIDERS */
hr {
    border-color: #243a58;
    margin-top: 1.5rem;
    margin-bottom: 1.5rem;
}

/* ALERTS */
[data-testid="stAlert"] {
    background: #12233a;
    border: 1px solid #294b70;
    border-radius: 12px;
}

/* DATAFRAME */
[data-testid="stDataFrame"] {
    border: 1px solid #294466;
    border-radius: 12px;
    overflow: hidden;
}

/* CAPTIONS */
.stCaption, small {
    color: #829bb9 !important;
}

/* PLOTLY CONTAINERS */
[data-testid="stPlotlyChart"] {
    background: linear-gradient(145deg, #0d1728, #0a1220);
    border: 1px solid #203753;
    border-radius: 16px;
    padding: 8px;
}

/* HERO SECTION */
.hero-box {
    background:
        linear-gradient(110deg,
        rgba(13, 35, 61, 0.96),
        rgba(28, 22, 58, 0.92));
    border: 1px solid #31577e;
    border-radius: 20px;
    padding: 30px;
    margin-bottom: 22px;
    box-shadow: 0 12px 35px rgba(0,0,0,0.25);
}

.hero-tag {
    color: #00e5ff;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 3px;
}

.hero-title {
    color: #f3f8ff;
    font-size: 38px;
    font-weight: 900;
    margin-top: 10px;
}

.hero-description {
    color: #a9bfd9;
    font-size: 15px;
    line-height: 1.7;
}

.status-pill {
    display: inline-block;
    color: #67f5c1;
    background: rgba(28, 190, 135, 0.12);
    border: 1px solid rgba(28, 190, 135, 0.35);
    border-radius: 30px;
    padding: 7px 13px;
    font-size: 12px;
    font-weight: 700;
}

/* FOOTER */
.custom-footer {
    text-align: center;
    color: #8295ad;
    padding: 25px 10px;
    border-top: 1px solid #263b56;
    font-size: 13px;
}

</style>
""", unsafe_allow_html=True)



# =========================================
# SPACE MISSION CONTROL HEADER
# =========================================

st.markdown("""
<div class="hero-box">
    <div class="hero-tag">
        SPACE TECHNOLOGY • ORBITAL SYSTEMS
    </div>

    <div class="hero-title">
        🛰️ SATELLITE ORBIT SIMULATOR
    </div>

    <p class="hero-description">
        An interactive orbital mechanics and satellite tracking
        platform for GPS, communication satellites and space debris.
    </p>

    <span class="status-pill">
        ● SIMULATION SYSTEM READY
    </span>
</div>
""", unsafe_allow_html=True)

st.divider()


# =========================================
# SIDEBAR CONTROLS
# =========================================

st.sidebar.title("⚙️ Orbit Controls")

preset = st.sidebar.selectbox(
    "Select Orbit Type",
    ["Custom", "LEO", "GPS / MEO", "GEO"]
)

preset_altitudes = {
    "LEO": 400,
    "GPS / MEO": 20200,
    "GEO": 35786,
}

default_altitude = preset_altitudes.get(preset, 20200)

altitude = st.sidebar.slider(
    "Satellite Altitude (km)",
    min_value=200,
    max_value=40000,
    value=default_altitude,
    step=100,
)

inclination = st.sidebar.slider(
    "Orbital Inclination (degrees)",
    min_value=0,
    max_value=180,
    value=45,
    step=1,
)

satellite_mass = st.sidebar.number_input(
    "Satellite Mass (kg)",
    min_value=1,
    max_value=10000,
    value=500,
    step=50,
)

st.sidebar.divider()

st.sidebar.caption(
    "Model assumption: Ideal circular orbit around Earth."
)


# =========================================
# PHYSICS CALCULATIONS
# =========================================

radius = orbital_radius(altitude)
velocity = orbital_velocity(altitude)
period = orbital_period(altitude)
gravity = gravitational_acceleration(altitude)
energy = orbital_energy_per_kg(altitude)

total_energy = energy * satellite_mass
orbital_circumference = 2 * np.pi * radius


# =========================================
# MAIN METRICS
# =========================================

st.subheader("📊 Live Orbital Parameters")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        "Orbital Velocity",
        f"{velocity / 1000:.2f} km/s"
    )

with col2:
    st.metric(
        "Orbital Period",
        f"{period / 3600:.2f} hours"
    )

with col3:
    st.metric(
        "Orbital Radius",
        f"{radius / 1000:,.0f} km"
    )

with col4:
    st.metric(
        "Gravity",
        f"{gravity:.3f} m/s²"
    )

st.divider()


# =========================================
# FUTURISTIC 3D EARTH AND ORBIT VISUALIZATION
# =========================================

st.subheader("🌍 3D Satellite Orbit Visualization")

orbit_data = simulate_orbit(
    altitude,
    inclination,
    points=500
)

earth_radius_km = EARTH_RADIUS / 1000

# Build the textured 3D Earth (cached, so it is made only once)
# Orbit globe: sharper.  Tracking globe: lighter (it also carries thousands of dots)
EARTH_MESH_WIDTH = 300
EARTH_MESH_HEIGHT = 150
TRACKING_MESH_WIDTH = 180
TRACKING_MESH_HEIGHT = 90


@st.cache_data(show_spinner="Building 3D Earth...")
def build_earth_mesh(radius_km, width, height):
    texture_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "earth_texture.png"
    )

    image = Image.open(texture_path).convert("RGB")
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    texture = np.array(image)

    # Texture starts at longitude -180 and ends at +180
    lon = np.linspace(-np.pi, np.pi, width)
    lat = np.linspace(np.pi / 2, -np.pi / 2, height)
    lon_grid, lat_grid = np.meshgrid(lon, lat)

    mesh_x = np.round(radius_km * np.cos(lat_grid) * np.cos(lon_grid), 1)
    mesh_y = np.round(radius_km * np.cos(lat_grid) * np.sin(lon_grid), 1)
    mesh_z = np.round(radius_km * np.sin(lat_grid), 1)

    vertex_colors = [
        f"rgb({r},{g},{b})"
        for r, g, b in texture.reshape(-1, 3)
    ]

    # Triangle faces (two triangles for every grid square)
    row_idx, col_idx = np.meshgrid(
        np.arange(height - 1),
        np.arange(width - 1),
        indexing="ij",
    )
    p1 = (row_idx * width + col_idx).ravel()
    p2 = p1 + 1
    p3 = p1 + width
    p4 = p3 + 1

    faces_i = np.stack([p1, p2], axis=1).ravel()
    faces_j = np.stack([p3, p3], axis=1).ravel()
    faces_k = np.stack([p2, p4], axis=1).ravel()

    return mesh_x, mesh_y, mesh_z, vertex_colors, faces_i, faces_j, faces_k


(
    earth_mesh_x,
    earth_mesh_y,
    earth_mesh_z,
    earth_vertex_colors,
    face_i,
    face_j,
    face_k,
) = build_earth_mesh(
    earth_radius_km,
    EARTH_MESH_WIDTH,
    EARTH_MESH_HEIGHT,
)

# Lighter Earth for the real-tracking globe
(
    globe_mesh_x,
    globe_mesh_y,
    globe_mesh_z,
    globe_vertex_colors,
    globe_face_i,
    globe_face_j,
    globe_face_k,
) = build_earth_mesh(
    earth_radius_km,
    TRACKING_MESH_WIDTH,
    TRACKING_MESH_HEIGHT,
)

# Create Earth sphere
u = np.linspace(0, 2 * np.pi, 100)
v = np.linspace(0, np.pi, 70)

# Create a fresh figure for realistic Earth
fig = go.Figure()

earth_x = earth_radius_km * np.outer(
    np.cos(u), np.sin(v)
)
earth_y = earth_radius_km * np.outer(
    np.sin(u), np.sin(v)
)
earth_z = earth_radius_km * np.outer(
    np.ones(np.size(u)), np.cos(v)
)


# 1. Realistic NASA Earth surface with original RGB texture
fig.add_trace(
    go.Mesh3d(
        x=earth_mesh_x.flatten(),
        y=earth_mesh_y.flatten(),
        z=earth_mesh_z.flatten(),
        i=face_i,
        j=face_j,
        k=face_k,
        vertexcolor=earth_vertex_colors,
        flatshading=False,
        showscale=False,
        opacity=1,
        name="Earth",
        hoverinfo="skip",
        lighting=dict(
        ambient=0.45,
        diffuse=0.90,
        specular=0.20,
        roughness=0.75,
        fresnel=0.15,
        ),
        lightposition=dict(
            x=10000,
            y=15000,
            z=20000,
        ),
    )
)


# 2. Atmospheric glow
atmosphere_radius = earth_radius_km * 1.025

atmosphere_x = atmosphere_radius * np.outer(
    np.cos(u), np.sin(v)
)
atmosphere_y = atmosphere_radius * np.outer(
    np.sin(u), np.sin(v)
)
atmosphere_z = atmosphere_radius * np.outer(
    np.ones(np.size(u)), np.cos(v)
)

fig.add_trace(
    go.Surface(
        x=atmosphere_x,
        y=atmosphere_y,
        z=atmosphere_z,
        colorscale=[
            [0, "#00aaff"],
            [1, "#00e5ff"],
        ],
        showscale=False,
        opacity=0.16,
        name="Atmosphere",
        hoverinfo="skip",
    )
)


# 4. Background stars
rng = np.random.default_rng(42)

star_count = 450

star_radius = earth_radius_km * 2.5

star_theta = rng.uniform(0, 2 * np.pi, star_count)
star_phi = np.arccos(
    rng.uniform(-1, 1, star_count)
)

star_x = (
    star_radius * np.sin(star_phi) *
    np.cos(star_theta)
)

star_y = (
    star_radius * np.sin(star_phi) *
    np.sin(star_theta)
)

star_z = star_radius * np.cos(star_phi)

fig.add_trace(
    go.Scatter3d(
        x=star_x,
        y=star_y,
        z=star_z,
        mode="markers",
        marker=dict(
            size=1.5,
            color="#d9eeff",
            opacity=0.8,
        ),
        name="Stars",
        hoverinfo="skip",
    )
)

# 5. Glowing orbit outer layer
orbit_x = orbit_data["x"] / 1000
orbit_y = orbit_data["y"] / 1000
orbit_z = orbit_data["z"] / 1000

fig.add_trace(
    go.Scatter3d(
        x=orbit_x,
        y=orbit_y,
        z=orbit_z,
        mode="lines",
        line=dict(
            color="#0077ff",
            width=13,
        ),
        opacity=0.12,
        name="Orbit Glow",
        hoverinfo="skip",
    )
)

# 6. Bright cyan orbit line
fig.add_trace(
    go.Scatter3d(
        x=orbit_x,
        y=orbit_y,
        z=orbit_z,
        mode="lines",
        line=dict(
            color="#00eaff",
            width=4,
        ),
        name="Satellite Orbit",
        hoverinfo="skip",
    )
)

# 7. Satellite outer glow
fig.add_trace(
    go.Scatter3d(
        x=[orbit_x[0]],
        y=[orbit_y[0]],
        z=[orbit_z[0]],
        mode="markers",
        marker=dict(
            size=19,
            color="#ffb000",
            opacity=0.25,
        ),
        name="Satellite Glow",
        hoverinfo="skip",
    )
)

# 8. Main satellite marker
fig.add_trace(
    go.Scatter3d(
        x=[orbit_x[0]],
        y=[orbit_y[0]],
        z=[orbit_z[0]],
        mode="markers",
        marker=dict(
            size=8,
            color="#ffd43b",
            symbol="diamond",
            line=dict(
                color="#ffffff",
                width=2,
            ),
        ),
        name="Satellite",
    )
)


# Animation frames: satellite movement only
# (the heavy Earth mesh is NOT resent in every frame)
frames = []

total_frames = 60

for i in range(total_frames):

    satellite_index = int(
        i * (499 / (total_frames - 1))
    )

    frames.append(
        go.Frame(
            data=[
                go.Scatter3d(
                    x=[orbit_x[satellite_index]],
                    y=[orbit_y[satellite_index]],
                    z=[orbit_z[satellite_index]],
                ),

                go.Scatter3d(
                    x=[orbit_x[satellite_index]],
                    y=[orbit_y[satellite_index]],
                    z=[orbit_z[satellite_index]],
                ),
            ],
            traces=[5, 6],
            name=str(i),
        )
    )

fig.frames = frames

rotation_speed = st.slider(
    "⏩ Animation Speed",
    min_value=0.5,
    max_value=3.0,
    value=1.0,
    step=0.5,
    format="%.1fx",
)

st.metric(
    "Playback Speed",
    f"{rotation_speed:.1f}x"
)

# Layout and animation controls
fig.update_layout(

    height=720,

    paper_bgcolor="#050914",
    plot_bgcolor="#050914",

    font=dict(
        color="#dcecff",
        family="Arial",
        size=12,
    ),

    scene=dict(

        bgcolor="#050914",

        xaxis=dict(
            visible=False,
            showbackground=False,
        ),

        yaxis=dict(
            visible=False,
            showbackground=False,
        ),

        zaxis=dict(
            visible=False,
            showbackground=False,
        ),

        aspectmode="data",

        camera=dict(
            eye=dict(
                x=1.65,
                y=1.65,
                z=1.15,
            )
        ),
    ),

   
    updatemenus=[
        dict(
            type="buttons",
            direction="left",
            showactive=False,
            x=0.02,
            y=1.08,
            buttons=[
                dict(
                    label="▶ START",
                    method="animate",
                    args=[
                        None,
                        {
                            "frame": {
                                "duration": int(100 / rotation_speed),
                                "redraw": True,
                            },
                            "transition": {
                                "duration": 0,
                            },
                            "fromcurrent": True,
                            "mode": "immediate",
                        },
                    ],
                ),
                dict(
                    label="Ⅱ PAUSE",
                    method="animate",
                    args=[
                        [None],
                        {
                            "frame": {
                                "duration": 0,
                                "redraw": True,
                            },
                            "mode": "immediate",
                        },
                    ],
                ),
            ],
        )
    ],


    sliders=[
        dict(
            active=0,

            currentvalue=dict(
                prefix="ORBIT POSITION  ",
                font=dict(
                    color="#00eaff",
                    size=13,
                ),
            ),

            steps=[
                dict(
                    method="animate",
                    args=[
                        [str(i)],
                        {
                            "mode": "immediate",
                            "frame": {
                                "duration": 0,
                                "redraw": True,
                            },
                            "transition": {
                                "duration": 0,
                            },
                        },
                    ],
                    label=str(i),
                )
                for i in range(total_frames)
            ],
        )
    ],

    margin=dict(
        l=0,
        r=0,
        t=55,
        b=15,
    ),

    legend=dict(
        bgcolor="rgba(8, 20, 40, 0.75)",
        bordercolor="#17466b",
        borderwidth=1,
        font=dict(color="#dcecff"),
    ),
)

# Display visualization
st.plotly_chart(
    fig,
    width="stretch",
    key="smooth_satellite_animation",
)

st.info(
    "Use START to move the satellite, PAUSE to stop it, "
    "and the slider to select its orbital position."
)

st.caption(
    "The yellow diamond represents the simulated satellite. "
    "The cyan line shows its calculated circular orbit."
)

st.divider()



# =========================================
# REAL SATELLITE TRACKING SYSTEM
# =========================================

st.subheader("🌍 Real Satellite & Space Debris Tracking")

st.write(
    "Explore calculated positions of catalogued satellites "
    "and space debris around Earth."
)

show_starlink = st.checkbox(
    "Show Starlink satellites (thousands of objects, slower)",
    value=False,
)

with st.spinner("Loading satellite and debris orbital data..."):
    catalog_positions, catalog_errors, updated_at = load_catalog_positions(
        show_starlink
    )

refresh_col, time_col = st.columns([1, 3])

with refresh_col:
    if st.button("🔄 Refresh Positions"):
        load_catalog_positions.clear()
        st.rerun()

with time_col:
    st.caption(f"Positions last calculated at: {updated_at}")

if catalog_errors:
    for error in catalog_errors:
        st.warning(error)

if catalog_positions:

    # Category filters
    available_categories = sorted(
        set(item["category"] for item in catalog_positions)
    )

    selected_categories = st.multiselect(
        "Filter Object Categories",
        options=available_categories,
        default=available_categories,
    )

    # Search
    search_query = st.text_input(
        "🔎 Search Satellite by Name or NORAD ID",
        placeholder="Example: ISS or 25544"
    ).strip().lower()

    filtered_positions = [
        item for item in catalog_positions
        if item["category"] in selected_categories
        and (
            search_query in item["name"].lower()
            or search_query in str(item["norad_id"])
        )
    ]

    # Object counts
    satellite_count = sum(
        item["category"] != "Space Debris"
        for item in catalog_positions
    )

    debris_count = sum(
        item["category"] == "Space Debris"
        for item in catalog_positions
    )

    count1, count2, count3 = st.columns(3)

    count1.metric("Total Objects", f"{len(catalog_positions):,}")
    count2.metric("Satellites", f"{satellite_count:,}")
    count3.metric("Space Debris", f"{debris_count:,}")

    st.caption(
        f"Objects matching current filters: {len(filtered_positions):,}"
    )

        # =====================================
    # 3D EARTH GLOBE
    # =====================================

    catalog_fig = go.Figure()

    catalog_fig.add_trace(
        go.Mesh3d(
            x=globe_mesh_x.flatten(),
            y=globe_mesh_y.flatten(),
            z=globe_mesh_z.flatten(),
            i=globe_face_i,
            j=globe_face_j,
            k=globe_face_k,
            vertexcolor=globe_vertex_colors,
            flatshading=False,
            showscale=False,
            opacity=1,
            name="Earth",
            hoverinfo="skip",
            lighting=dict(
                ambient=0.65,
                diffuse=0.85,
                specular=0.15,
                roughness=0.8,
            ),
            lightposition=dict(
                x=10000,
                y=15000,
                z=20000,
            ),
        )
    )

    category_colors = {
        "Space Stations": "#ffcc33",
        "Navigation Satellites": "#00e5ff",
        "Weather Satellites": "#b58aff",
        "Space Debris": "#ff7043",
        "Starlink": "#7cfc9a",
    }
        



    # =====================================
    # SATELLITE AND DEBRIS MARKERS
    # =====================================

    for category in available_categories:

        category_data = [
            item for item in filtered_positions
            if item["category"] == category
        ]

        if not category_data:
            continue

        catalog_fig.add_trace(
            go.Scatter3d(
                x=[round(item["x"], 1) for item in category_data],
                y=[round(item["y"], 1) for item in category_data],
                z=[round(item["z"], 1) for item in category_data],

                mode="markers",

                marker=dict(
                    size=2 if category in ("Space Debris", "Starlink") else 4,
                    color=category_colors.get(category, "#ffffff"),
                    opacity=0.35 if category == "Starlink" else 0.8,
                ),

                
customdata=None if category == "Starlink" else [
    [
        item["name"],
        item["norad_id"],
        item["category"],
        round(item["altitude"], 2),
        round(item["speed"], 3),
        item["country_above"],
        round(item["latitude"], 3),
        round(item["longitude"], 3),
    ]
    for item in category_data
],

                name=category,

                hoverinfo="skip" if category == "Starlink" else None,

                hovertemplate=None if category == "Starlink" else (
    "<b>%{customdata[0]}</b><br>"
    "NORAD ID: %{customdata[1]}<br>"
    "Category: %{customdata[2]}<br>"
    "Altitude: %{customdata[3]} km<br>"
    "Speed: %{customdata[4]} km/s<br>"
    "Currently Above (Estimated): %{customdata[5]}<br>"
    "Latitude: %{customdata[6]}°<br>"
    "Longitude: %{customdata[7]}°<br>"
    "Country of Origin: Not available"
    "<extra></extra>"
),
                                hoverlabel=dict(
                    bgcolor="#0b1729",
                    bordercolor="#00d9ff",
                    font=dict(
                        family="Arial",
                        size=13,
                        color="#e8f1ff",
                    ),
                    align="left",
                    namelength=-1,
                ),
            )
        )





    catalog_fig.update_layout(
        height=700,

        paper_bgcolor="#080d18",
        plot_bgcolor="#080d18",

        font=dict(color="#e8f0ff"),

        scene=dict(
            xaxis=dict(
                title="X (km)",
                backgroundcolor="#080d18",
                gridcolor="#263b56",
            ),

            yaxis=dict(
                title="Y (km)",
                backgroundcolor="#080d18",
                gridcolor="#263b56",
            ),

            zaxis=dict(
                title="Z (km)",
                backgroundcolor="#080d18",
                gridcolor="#263b56",
            ),

            aspectmode="data",
        ),

        legend=dict(
            bgcolor="#101827",
            bordercolor="#263b56",
            borderwidth=1,
        ),

        margin=dict(l=0, r=0, t=30, b=0),
    )

    st.plotly_chart(
    catalog_fig,
    width="stretch",
    key="real_satellite_globe",
)
    
    # =====================================
    # SATELLITE DETAILS
    # =====================================

    st.markdown("### 📡 Select Object for Details")

    if filtered_positions:

        object_options = {
            f'{item["name"]} | NORAD {item["norad_id"]}': item
            for item in filtered_positions
        }

        selected_object_name = st.selectbox(
            "Choose a satellite or debris object",
            options=list(object_options.keys()),
        )

        selected_object = object_options[selected_object_name]

        detail1, detail2 = st.columns(2)

        with detail1:
            st.markdown("#### Object Information")

            st.write(f'**Name:** {selected_object["name"]}')
            st.write(f'**NORAD ID:** {selected_object["norad_id"]}')
            st.write(f'**Category:** {selected_object["category"]}')

        with detail2:
            st.markdown("#### Orbital Information")

            st.write(
                f'**Altitude:** {selected_object["altitude"]:.2f} km'
            )

            st.write(
                f'**Speed:** {selected_object["speed"]:.3f} km/s'
            )

            st.write(
                f'**X Position:** {selected_object["x"]:.2f} km'
            )

            st.write(
                f'**Y Position:** {selected_object["y"]:.2f} km'
            )

            st.write(
                f'**Z Position:** {selected_object["z"]:.2f} km'
            )

        # =================================
        # GROUND TRACK
        # =================================

        st.markdown("#### 🗺️ Ground Track")

        track_minutes = st.slider(
            "Track length (minutes)",
            min_value=30,
            max_value=360,
            value=90,
            step=30,
        )

        raw_row = find_raw_row(
            selected_object["norad_id"], show_starlink
        )

        if raw_row:
            track = calculate_ground_track(raw_row, minutes=track_minutes)

            track_lats = []
            track_lons = []

            for i, (lat, lon) in enumerate(track):
                # Date line paar karne par line ko tod do
                if i > 0 and abs(lon - track[i - 1][1]) > 180:
                    track_lats.append(None)
                    track_lons.append(None)

                track_lats.append(lat)
                track_lons.append(lon)

            track_fig = go.Figure()

            track_fig.add_trace(
                go.Scattergeo(
                    lat=track_lats,
                    lon=track_lons,
                    mode="lines",
                    line=dict(color="#00e5ff", width=2),
                    name="Ground Track",
                )
            )

            if track:
                track_fig.add_trace(
                    go.Scattergeo(
                        lat=[track[0][0]],
                        lon=[track[0][1]],
                        mode="markers",
                        marker=dict(
                            size=10,
                            color="#ffcc33",
                            symbol="diamond",
                        ),
                        name="Current Position",
                    )
                )

            track_fig.update_geos(
                projection_type="natural earth",
                showland=True,
                landcolor="#1b3a2a",
                showocean=True,
                oceancolor="#0b1a33",
                showcountries=True,
                countrycolor="#35506e",
                coastlinecolor="#4a6a8a",
                bgcolor="#070b14",
            )

            track_fig.update_layout(
                height=450,
                paper_bgcolor="#070b14",
                font=dict(color="#e8f1ff"),
                margin=dict(l=0, r=0, t=10, b=0),
                legend=dict(
                    bgcolor="#101827",
                    bordercolor="#263b56",
                    borderwidth=1,
                ),
            )

            st.plotly_chart(
                track_fig,
                width="stretch",
                key="ground_track_map",
            )

        else:
            st.info("Orbital data for this object was not found.")

        # =================================
        # CLOSE APPROACH CHECK
        # =================================

        st.markdown("#### ⚠️ Close Approach Check")

        st.caption(
            "Finds the objects that come closest to the selected object "
            "in the next 90 minutes. This is an approximate estimate, "
            "not an official collision warning."
        )

        if st.button("🔍 Check Close Approaches"):

            if raw_row:
                raw_groups, _ = load_raw_catalog(show_starlink)

                other_objects = [
                    (category, row)
                    for category, rows in raw_groups
                    for row in rows
                ]

                with st.spinner("Checking nearby objects..."):
                    approaches = find_close_approaches(
                        raw_row,
                        other_objects,
                        minutes=90,
                    )

                if approaches:
                    approach_df = pd.DataFrame([
                        {
                            "Object": item["name"],
                            "Category": item["category"],
                            "Closest Distance (km)": round(
                                item["distance_km"], 2
                            ),
                            "Time (UTC)": item["time"].strftime("%H:%M:%S"),
                        }
                        for item in approaches
                    ])

                    st.dataframe(
                        approach_df,
                        width="stretch",
                        hide_index=True,
                    )
                else:
                    st.info("No close approaches could be calculated.")

            else:
                st.info("Orbital data for this object was not found.")

    else:
        st.info("No objects match your current search or filters.")

    st.caption(
        "Orbital positions are calculated from periodically updated "
        "CelesTrak orbital elements using the SGP4 model. "
        "They are not live spacecraft telemetry."
    )

else:
    st.warning(
        "Satellite data could not be loaded. "
        "Please try refreshing the dashboard later."
    )

st.divider()



# =========================================
# DETAILED ORBIT INFORMATION
# =========================================

st.subheader("📡 Satellite Information")

info1, info2 = st.columns(2)

with info1:

    st.markdown("#### Orbital Details")

    st.write(f"**Selected Altitude:** {altitude:,} km")
    st.write(f"**Inclination:** {inclination}°")
    st.write(f"**Satellite Mass:** {satellite_mass:,} kg")

    st.write(
        f"**Orbit Circumference:** "
        f"{orbital_circumference / 1000:,.2f} km"
    )

with info2:

    st.markdown("#### Energy Information")

    st.write(
        f"**Specific Orbital Energy:** {energy:,.2f} J/kg"
    )

    st.write(
        f"**Total Orbital Energy:** {total_energy:,.2f} J"
    )

    st.write(f"**Orbital Speed:** {velocity:,.2f} m/s")

    st.write(
        f"**Gravitational Acceleration:** {gravity:.4f} m/s²"
    )

st.divider()


# =========================================
# ORBITAL DATA CHARTS
# =========================================

st.subheader("📈 Orbital Analysis")

chart_col1, chart_col2 = st.columns(2)

altitude_range = np.linspace(200, 40000, 150)

speed_values = [
    orbital_velocity(h) / 1000
    for h in altitude_range
]

period_values = [
    orbital_period(h) / 3600
    for h in altitude_range
]

with chart_col1:

    speed_fig = px.line(
        x=altitude_range,
        y=speed_values,
        labels={
            "x": "Altitude (km)",
            "y": "Velocity (km/s)",
        },
        title="Orbital Velocity vs Altitude",
    )

    speed_fig.update_traces(
        line=dict(
            color="#00d4ff",
            width=3
        )
    )

    speed_fig.update_layout(
        paper_bgcolor="#080d18",
        plot_bgcolor="#101827",
        font_color="#e8f0ff",
        title_font_color="#e8f0ff",
    )

    st.plotly_chart(
        speed_fig,
        width="stretch"
    )

with chart_col2:

    period_fig = px.line(
        x=altitude_range,
        y=period_values,
        labels={
            "x": "Altitude (km)",
            "y": "Period (hours)",
        },
        title="Orbital Period vs Altitude",
    )

    period_fig.update_traces(
        line=dict(
            color="#b58aff",
            width=3
        )
    )

    period_fig.update_layout(
        paper_bgcolor="#080d18",
        plot_bgcolor="#101827",
        font_color="#e8f0ff",
        title_font_color="#e8f0ff",
    )

    st.plotly_chart(
        period_fig,
        width="stretch"
    )

st.divider()


# =========================================
# PHYSICS EQUATIONS
# =========================================

st.subheader("🧮 Physics Behind the Simulation")

st.markdown("**1. Gravitational Force**")
st.latex(r"F = \frac{GMm}{r^2}")

st.markdown("**2. Centripetal Force**")
st.latex(r"F = \frac{mv^2}{r}")

st.markdown("**3. Orbital Velocity**")
st.latex(r"v = \sqrt{\frac{GM}{r}}")

st.markdown("**4. Orbital Period**")
st.latex(r"T = 2\pi\sqrt{\frac{r^3}{GM}}")

st.markdown("**5. Gravitational Acceleration**")
st.latex(r"g = \frac{GM}{r^2}")

st.caption(
    "G = Gravitational constant, M = Earth mass, "
    "m = Satellite mass, r = Orbital radius, v = Orbital velocity."
)

st.divider()


# =========================================
# VALIDATION AND TESTING
# =========================================

st.subheader("🧪 Physics Model Validation")

st.write(
    "The model results are compared with well-known real orbit "
    "values (ISS, GPS and geostationary satellites)."
)

validation_results = run_validation()

validation_df = pd.DataFrame(validation_results)

st.dataframe(
    validation_df,
    width="stretch",
    hide_index=True,
)

passed_tests = sum(
    result["Status"] == "PASS"
    for result in validation_results
)

st.metric(
    "Validation Tests Passed",
    f"{passed_tests} / {len(validation_results)}"
)

st.divider()


# =========================================
# FOOTER
# =========================================

st.markdown(
    "<div style='text-align:center; color:#8295ad;'>"
    "Satellite Orbit Simulator | Applied Physics CCP | "
    "Circular Motion"
    "</div>",
    unsafe_allow_html=True,
)
