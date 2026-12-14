#!/usr/bin/env python3
"""
Live Volcano Activity Monitor

Data sources:
  1. Smithsonian Global Volcanism Program (GVP) Holocene volcano database,
     via the Live Atlas mirror CSV (CC BY 4.0):
     https://raw.githubusercontent.com/liveatlasearth/volcanoes-near-cities/main/data/volcanoes_near_cities.csv
  2. NASA FIRMS (Fire Information for Resource Management System)
     near-real-time thermal detections:
     https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{source}/{west},{south},{east},{north}/{days}

Usage:
  set FIRMS_MAP_KEY=<your_key>   (optional; hotspot layer is skipped without it)
  python volcano_monitor_live.py [--limit N] [--days N] [--no-hotspots]
"""

import argparse
import datetime as dt
import io
import os
import time
from pathlib import Path

import folium
import pandas as pd
import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

GVP_CSV_URL = (
    "https://raw.githubusercontent.com/liveatlasearth/volcanoes-near-cities/"
    "main/data/volcanoes_near_cities.csv"
)
GVP_ATTRIBUTION = (
    "Volcano data: Smithsonian Global Volcanism Program (VOTW v5.2), "
    "distributed via liveatlasearth/volcanoes-near-cities (CC BY 4.0)"
)
FIRMS_ATTRIBUTION = (
    "Thermal data: NASA FIRMS (Fire Information for Resource Management "
    "System), near-real-time VIIRS products - data courtesy of NASA LANCE FIRMS"
)

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "data"
CACHE_FILE = CACHE_DIR / "holocene_volcanoes.csv"
CACHE_TTL_DAYS = 7

RECENT_YEARS = 50          # show volcanoes that erupted within this many years
FIRMS_DEFAULT_DAYS = 7     # thermal detection look-back window
FIRMS_SOURCES = "VIIRS_SNPP_NRT,VIIRS_NOAA20_NRT,VIIRS_NOAA21_NRT"
FIRMS_BBOX_DEG = 0.5       # half-size of the search box around each volcano
FIRMS_REQUEST_DELAY = 1.1  # seconds between FIRMS calls (rate limit: ~1/sec)

REQUIRED_COLUMNS = {
    "gvp_volcano_number", "volcano", "latitude", "longitude", "last_eruption_year",
}

# Used only if the live roster cannot be downloaded/parsed
FALLBACK_VOLCANOES = [
    {"name": "Mount Etna", "latitude": 37.748, "longitude": 14.999, "region": "Italy",
     "last_eruption_year": 2023, "gvp_volcano_number": "211020", "volcano_type": "Stratovolcano"},
    {"name": "Kilauea", "latitude": 19.421, "longitude": -155.287, "region": "United States",
     "last_eruption_year": 2018, "gvp_volcano_number": "332010", "volcano_type": "Shield volcano"},
    {"name": "Nyiragongo", "latitude": -1.517, "longitude": 29.497, "region": "DR Congo",
     "last_eruption_year": 2021, "gvp_volcano_number": "223020", "volcano_type": "Stratovolcano"},
    {"name": "Popocatepetl", "latitude": 19.445, "longitude": -98.670, "region": "Mexico",
     "last_eruption_year": 2023, "gvp_volcano_number": "343010", "volcano_type": "Stratovolcano"},
    {"name": "Mount St. Helens", "latitude": 46.200, "longitude": -122.186, "region": "United States",
     "last_eruption_year": 2008, "gvp_volcano_number": "321030", "volcano_type": "Volcanic dome"},
    {"name": "Mount Vesuvius", "latitude": 40.821, "longitude": 14.422, "region": "Italy",
     "last_eruption_year": 1944, "gvp_volcano_number": "211010", "volcano_type": "Stratovolcano"},
    {"name": "Fuji", "latitude": 35.360, "longitude": 138.727, "region": "Japan",
     "last_eruption_year": 1707, "gvp_volcano_number": "282010", "volcano_type": "Stratovolcano"},
]

COLOR_MAPPING = {
    "Very High": "darkred",
    "High": "red",
    "Medium": "orange",
    "Low": "beige",
}


def mask_secret(value, visible=4):
    """Mask a secret for safe display, e.g. 'a1b2******z9'.

    Shows at most the first `visible` and last 2 characters; short values are
    fully masked. Never use the raw value in logs, error messages, or output.
    """
    if not value:
        return "(not set)"
    if len(value) <= visible + 2:
        return "*" * len(value)
    return f"{value[:visible]}{'*' * 6}{value[-2:]}"


# ---------------------------------------------------------------------------
# GVP roster
# ---------------------------------------------------------------------------

def load_volcano_roster():
    """Download (or load from cache) the GVP Holocene volcano CSV.

    Returns a pandas DataFrame, or None if the data cannot be obtained.
    """
    # Use cache if fresh enough
    if CACHE_FILE.exists():
        age = dt.datetime.now() - dt.datetime.fromtimestamp(CACHE_FILE.stat().st_mtime)
        if age.days < CACHE_TTL_DAYS:
            print(f"Using cached volcano roster: {CACHE_FILE} ({age.days}d old)")
            try:
                df = pd.read_csv(CACHE_FILE)
                if REQUIRED_COLUMNS.issubset(df.columns):
                    return df
                print("WARNING: cached CSV is missing required columns; re-downloading")
            except Exception as exc:
                print(f"WARNING: could not read cached CSV ({exc}); re-downloading")

    print(f"Downloading GVP Holocene volcano roster from {GVP_CSV_URL} ...")
    try:
        resp = requests.get(GVP_CSV_URL, timeout=60)
        resp.raise_for_status()
    except Exception as exc:
        print(f"ERROR: download failed: {exc}")
        return None

    try:
        df = pd.read_csv(io.StringIO(resp.text))
    except Exception as exc:
        print(f"ERROR: could not parse CSV: {exc}")
        return None

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        print(f"ERROR: CSV schema drift - missing columns: {sorted(missing)}")
        return None

    # Cache for next run
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(resp.text, encoding="utf-8")
        print(f"Cached roster to {CACHE_FILE}")
    except Exception as exc:
        print(f"WARNING: could not write cache ({exc})")

    return df


def filter_recently_active(df, years=RECENT_YEARS):
    """Keep volcanoes whose last eruption year is within `years` of today."""
    current_year = dt.date.today().year
    cutoff = current_year - years
    df = df.copy()
    df["last_eruption_year"] = pd.to_numeric(df["last_eruption_year"], errors="coerce")
    df = df.dropna(subset=["latitude", "longitude", "last_eruption_year"])
    recent = df[df["last_eruption_year"] >= cutoff]
    print(f"Filtered to {len(recent)} volcanoes that erupted since {cutoff}")
    return recent


# ---------------------------------------------------------------------------
# NASA FIRMS hotspots
# ---------------------------------------------------------------------------

def query_firms_hotspots(lat, lon, map_key, days, session):
    """Return the number of FIRMS thermal detections near (lat, lon).

    Returns None if the query failed (treated as 'unknown', not zero).
    """
    d = FIRMS_BBOX_DEG
    bbox = f"{lon - d},{lat - d},{lon + d},{lat + d}"  # west,south,east,north
    url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{map_key}/{FIRMS_SOURCES}/{bbox}/{days}"
    # Never let the raw key reach the console: requests exceptions and error
    # bodies can echo the full URL, so scrub it before printing anything.
    safe_url = url.replace(map_key, mask_secret(map_key))
    try:
        resp = session.get(url, timeout=30)
        if resp.status_code != 200:
            body = resp.text[:120].replace(map_key, mask_secret(map_key))
            print(f"  FIRMS query failed (HTTP {resp.status_code}) for {safe_url}: {body}")
            return None
        text = resp.text.strip()
        if not text or text.count("\n") == 0:
            return 0  # header only -> no detections
        df = pd.read_csv(io.StringIO(text))
        return len(df)
    except Exception as exc:
        # str(exc) can contain the full URL (including the key) - scrub it.
        print(f"  FIRMS query error: {str(exc).replace(map_key, mask_secret(map_key))}")
        return None


def fetch_hotspot_counts(volcanoes, map_key, days):
    """Query FIRMS for each volcano; returns dict keyed by GVP number."""
    counts = {}
    session = requests.Session()
    total = len(volcanoes)
    for i, v in enumerate(volcanoes, start=1):
        counts[v["gvp_volcano_number"]] = query_firms_hotspots(
            v["latitude"], v["longitude"], map_key, days, session
        )
        if i % 25 == 0 or i == total:
            print(f"  FIRMS progress: {i}/{total}")
        if i < total:
            time.sleep(FIRMS_REQUEST_DELAY)
    return counts


# ---------------------------------------------------------------------------
# Activity classification
# ---------------------------------------------------------------------------

def classify_activity(last_eruption_year, hotspot_count):
    """Derive an activity level from eruption recency and thermal detections.

    hotspot_count may be None (unknown) when FIRMS is unavailable.
    """
    current_year = dt.date.today().year
    age = current_year - int(last_eruption_year)
    if hotspot_count is None:
        # No thermal data: fall back to recency only
        if age <= 10:
            return "Very High"
        if age <= 50:
            return "High"
        return "Medium"
    if hotspot_count > 0 and age <= 10:
        return "Very High"
    if hotspot_count > 0 or age <= 10:
        return "High"
    if age <= 50:
        return "Medium"
    return "Low"


def build_volcano_records(roster_df, hotspot_counts):
    """Convert roster rows into the record dicts used by the map renderer."""
    records = []
    for _, row in roster_df.iterrows():
        gvp_num = str(row["gvp_volcano_number"])
        last_year = int(row["last_eruption_year"])
        hotspot_count = hotspot_counts.get(gvp_num) if hotspot_counts else None
        activity = classify_activity(last_year, hotspot_count)
        records.append({
            "name": str(row["volcano"]),
            "latitude": float(row["latitude"]),
            "longitude": float(row["longitude"]),
            "coordinates": [float(row["latitude"]), float(row["longitude"])],
            "region": str(row.get("country", "")) or str(row.get("region", "")),
            "last_eruption": str(last_year),
            "gvp_volcano_number": gvp_num,
            "volcano_type": str(row.get("volcano_type", "")),
            "activity_level": activity,
            "hotspot_count": hotspot_count,
        })
    return records


# ---------------------------------------------------------------------------
# Map rendering
# ---------------------------------------------------------------------------

LEGEND_HTML = """
<div style="position: fixed; bottom: 30px; left: 30px; z-index: 9999;
            background: white; padding: 10px 14px; border-radius: 6px;
            box-shadow: 0 1px 5px rgba(0,0,0,0.4); font-family: Arial; font-size: 12px;">
    <b>Volcano Activity</b><br>
    <span style="color: darkred;">&#9679;</span> Very High (recent eruption + thermal detections)<br>
    <span style="color: red;">&#9679;</span> High (recent eruption or thermal detections)<br>
    <span style="color: orange;">&#9679;</span> Medium (erupted in last 50 years)<br>
    <span style="color: #c8b48a;">&#9679;</span> Low
    <hr style="margin: 8px 0 4px 0; border: none; border-top: 1px solid #ddd;">
    <span style="font-size: 10px; color: #666;">
        Volcano data: Smithsonian GVP (CC BY 4.0)<br>
        Thermal data: NASA LANCE FIRMS<br>
        Basemap: Esri World Topo &mdash; &copy; Esri and its data providers
    </span>
</div>
"""


def create_volcano_map(volcano_data):
    """Creates an interactive map of volcanic activity."""
    # tiles=None: folium's default OSM tiles are blocked (HTTP 403) for
    # locally generated file:// HTML per OSM's tile usage policy, and
    # CARTO's keyless basemaps now return blank 1x1 placeholder tiles
    # (an API key is required). Esri World Topo serves real tiles to
    # file:// origins without a key; attribution is required and is
    # carried by the tile layer + legend.
    m = folium.Map(location=[20, 0], zoom_start=2, tiles=None)
    folium.TileLayer(
        tiles=("https://server.arcgisonline.com/ArcGIS/rest/services/"
               "World_Topo_Map/MapServer/tile/{z}/{y}/{x}"),
        attr=("Tiles &copy; Esri &mdash; Sources: Esri, HERE, Garmin, "
              "USGS, NPS, and others"),
        control=False,
        name="Esri World Topo",
        max_native_zoom=19,  # World Topo tops out at z19
        max_zoom=19,
    ).add_to(m)

    for volcano in volcano_data:
        marker_color = COLOR_MAPPING.get(volcano["activity_level"], "gray")

        if volcano.get("hotspot_count") is None:
            hotspot_text = "unknown (FIRMS unavailable)"
        elif volcano["hotspot_count"] > 0:
            hotspot_text = f"{volcano['hotspot_count']} detection(s) in last {FIRMS_DEFAULT_DAYS} days"
        else:
            hotspot_text = f"none in last {FIRMS_DEFAULT_DAYS} days"

        popup_text = f"""
        <div style="font-family: Arial; font-size: 12px;">
            <h3 style="margin: 0 0 5px 0; color: #333;">{volcano["name"]}</h3>
            <p style="margin: 2px 0;"><b>Region:</b> {volcano["region"]}</p>
            <p style="margin: 2px 0;"><b>Type:</b> {volcano["volcano_type"]}</p>
            <p style="margin: 2px 0;"><b>GVP Number:</b> {volcano["gvp_volcano_number"]}</p>
            <p style="margin: 2px 0;"><b>Activity:</b> {volcano["activity_level"]}</p>
            <p style="margin: 2px 0;"><b>Last Eruption:</b> {volcano["last_eruption"]}</p>
            <p style="margin: 2px 0;"><b>Thermal Hotspots:</b> {hotspot_text}</p>
        </div>
        """

        folium.Marker(
            location=volcano["coordinates"],
            popup=popup_text,
            tooltip=f'{volcano["name"]} ({volcano["activity_level"]})',
            icon=folium.Icon(color=marker_color, icon="info-sign"),
        ).add_to(m)

    m.get_root().html.add_child(folium.Element(LEGEND_HTML))
    return m


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Live volcano activity monitor")
    parser.add_argument("--limit", type=int, default=None,
                        help="only process the first N volcanoes (for testing)")
    parser.add_argument("--days", type=int, default=FIRMS_DEFAULT_DAYS,
                        help=f"FIRMS look-back window in days (default {FIRMS_DEFAULT_DAYS})")
    parser.add_argument("--no-hotspots", action="store_true",
                        help="skip the NASA FIRMS hotspot layer")
    args = parser.parse_args()

    print("Creating Live Volcanic Activity Map...")
    print(f"Showing volcanoes with eruptions in the last {RECENT_YEARS} years")
    print(GVP_ATTRIBUTION)
    print(FIRMS_ATTRIBUTION)

    # --- Roster ---
    df = load_volcano_roster()
    if df is not None:
        df = filter_recently_active(df)
        if args.limit:
            df = df.head(args.limit)
        roster_source = "live"
    else:
        print("WARNING: falling back to built-in static volcano list")
        df = pd.DataFrame(FALLBACK_VOLCANOES)
        roster_source = "fallback"

    # --- Hotspots ---
    map_key = os.environ.get("FIRMS_MAP_KEY", "").strip()
    hotspot_counts = None
    if args.no_hotspots:
        print("Hotspot layer disabled (--no-hotspots)")
    elif not map_key:
        print("WARNING: FIRMS_MAP_KEY environment variable not set - "
              "skipping thermal hotspot layer.")
        print("         Register a free key at "
              "https://firms.modaps.eosdis.nasa.gov/api/map_key/")
    else:
        print(f"Using FIRMS MAP_KEY: {mask_secret(map_key)}")
        print(f"Querying NASA FIRMS thermal detections (last {args.days} days) ...")
        hotspot_counts = fetch_hotspot_counts(
            df.to_dict("records"), map_key, args.days
        )
        found = sum(1 for c in hotspot_counts.values() if c)
        print(f"FIRMS: {found} volcano(s) with recent thermal detections")

    # --- Records + map ---
    volcanoes = build_volcano_records(df, hotspot_counts)
    print(f"Displaying {len(volcanoes)} volcanoes "
          f"(roster: {roster_source}, hotspots: {'on' if hotspot_counts else 'off'})")

    map_obj = create_volcano_map(volcanoes)
    output_file = BASE_DIR / "volcano_activity_map_live.html"
    map_obj.save(str(output_file))
    print(f"Map saved as {output_file}")

    try:
        import webbrowser
        webbrowser.open("file://" + str(output_file))
        print("Successfully displayed the live volcanic activity map!")
    except Exception as exc:
        print(f"Could not open browser: {exc}")
        print(f"You can open the file manually: {output_file}")


if __name__ == "__main__":
    main()