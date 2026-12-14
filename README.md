# 🌋 Volcano Activity Monitor

> A production-grade, live-data volcano monitoring tool that renders an interactive
> global map combining the **Smithsonian Global Volcanism Program (GVP)** Holocene
> volcano database with **NASA FIRMS** near-real-time satellite thermal detections.

![Python](https://img.shields.io/badge/python-3.13-blue)
![Data](https://img.shields.io/badge/data-GVP%20Holocene%20%2B%20NASA%20FIRMS-orange)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Table of Contents

- [Architecture](#architecture)
- [Data Sources](#data-sources)
- [Installation](#installation)
- [NASA FIRMS MAP_KEY Configuration](#nasa-firms-map_key-configuration)
- [Usage](#usage)
- [Activity Classification Algorithm](#activity-classification-algorithm)
- [Configuration Reference](#configuration-reference)
- [Caching & Rate Limiting](#caching--rate-limiting)
- [Error Handling & Degradation](#error-handling--degradation)
- [Output](#output)
- [Project Structure](#project-structure)
- [Technologies](#technologies)
- [Attribution & Licensing](#attribution--licensing)

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     volcano_monitor_live.py                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────────────┐      ┌────────────────────────────┐   │
│  │  load_volcano_roster │      │  query_firms_hotspots      │   │
│  │  (GVP CSV, cached)   │      │  (NASA FIRMS area API)     │   │
│  └──────────┬───────────┘      └─────────────┬──────────────┘   │
│             │                                │                  │
│             ▼                                ▼                  │
│  ┌──────────────────────┐      ┌────────────────────────────┐   │
│  │ filter_recently_     │      │  fetch_hotspot_counts      │   │
│  │ active (≤50 yrs)     │      │  (rate-limited, ~1 req/s)  │   │
│  └──────────┬───────────┘      └─────────────┬──────────────┘   │
│             │                                │                  │
│             └────────────┬───────────────────┘                  │
│                          ▼                                      │
│             ┌────────────────────────────┐                      │
│             │  classify_activity         │                      │
│             │  (recency × thermal)       │                      │
│             └────────────┬───────────────┘                      │
│                          ▼                                      │
│             ┌────────────────────────────┐                      │
│             │  create_volcano_map        │                      │
│             │  (Folium → HTML)           │                      │
│             └────────────────────────────┘                      │
│                          ▼                                      │
│           volcano_activity_map_live.html                        │
└─────────────────────────────────────────────────────────────────┘
```

**Pipeline stages:**

| Stage | Function | Input | Output |
|---|---|---|---|
| 1. Roster | `load_volcano_roster()` | GVP CSV URL / local cache | `pandas.DataFrame` (1,214 rows) |
| 2. Filter | `filter_recently_active()` | Full roster | ~298 volcanoes (erupted ≤ 50 yrs) |
| 3. Thermal | `fetch_hotspot_counts()` | Volcano coords + MAP_KEY | `{gvp_number: detection_count}` |
| 4. Classify | `classify_activity()` | Last-eruption year + hotspots | `Very High / High / Medium / Low` |
| 5. Render | `create_volcano_map()` | Classified records | Interactive Folium HTML map |

## Data Sources

### 1. Smithsonian Global Volcanism Program (GVP)

- **Dataset:** Holocene volcano roster (Volcano of the World, v5.2) — 1,214 volcanoes
- **Endpoint:** `https://raw.githubusercontent.com/liveatlasearth/volcanoes-near-cities/main/data/volcanoes_near_cities.csv`
- **Format:** CSV; required columns: `gvp_volcano_number`, `volcano`, `latitude`, `longitude`, `last_eruption_year`
- **License:** CC BY 4.0 (attribution required — printed at runtime and embedded in README)
- **Schema validation:** the script checks for required columns on every load and
  refuses to proceed on schema drift rather than silently producing a broken map.

### 2. NASA FIRMS (Fire Information for Resource Management System)

- **Product:** VIIRS 375 m Near-Real-Time thermal detections
- **Sources:** `VIIRS_SNPP_NRT`, `VIIRS_NOAA20_NRT`, `VIIRS_NOAA21_NRT`
- **Endpoint:** `https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{sources}/{bbox}/{days}`
- **Query geometry:** 0.5° half-box around each volcano centroid (`west,south,east,north`)
- **Look-back window:** 7 days (configurable via `--days`)
- **Authentication:** free MAP_KEY (see below); requests are rate-limited to ~1/sec
  per NASA's API terms.

### 3. Basemap Tiles (Esri World Topo)

- **Provider:** Esri — public raster basemap, no API key required
  (`server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/...`)
- **Why not OpenStreetMap tiles:** OSM's volunteer tile servers return
  **HTTP 403** for pages opened from local `file://` HTML, per their
  [tile usage policy](https://operations.osmfoundation.org/policies/tiles/),
  which leaves the map blank when the generated file is opened in a browser.
- **Why not CARTO:** CARTO's formerly keyless basemaps
  (`basemaps.cartocdn.com/light_all/...`) now return **blank 1×1 placeholder
  tiles** unless a (free) API key is appended as `?key=...` — see
  <https://carto.com/basemaps/>. Esri World Topo remains keyless and serves
  `file://` origins directly.
- **Attribution (required):** Tiles © Esri — Sources: Esri, HERE, Garmin,
  USGS, NPS, and others — carried by the tile layer and repeated in the
  on-map legend.
- **Usage note:** keyless Esri tiles are intended for light/personal use;
  for heavier workloads obtain an Esri developer account or switch to a
  keyed tile provider.

---

## Installation

```bash
# 1. Clone
git clone https://github.com/<your-org>/VolcanoLikely.git
cd VolcanoLikely

# 2. Install dependencies
pip install -r requirements.txt
```

**Dependencies** (`requirements.txt`):

| Package | Version | Purpose |
|---|---|---|
| `folium` | ≥ 0.12.1 | Interactive Leaflet-based HTML map rendering |
| `requests` | ≥ 2.28.0 | HTTP client for GVP + FIRMS APIs |
| `pandas` | ≥ 1.3.0 | Roster parsing, filtering, and CSV handling |

Tested on **Python 3.13** (Windows). No other runtime dependencies.

---

## NASA FIRMS MAP_KEY Configuration

The thermal hotspot layer requires a free NASA FIRMS map key.

1. **Register:** <https://firms.modaps.eosdis.nasa.gov/api/map_key/>
   (instant issuance; key is delivered by email)
2. **Export as an environment variable** — never hard-code or commit the key:

   ```powershell
   # Windows (PowerShell) — current session
   $env:FIRMS_MAP_KEY = "your_key_here"
   ```

   ```bat
   rem Windows (cmd) — current session
   set FIRMS_MAP_KEY=your_key_here
   ```

   ```bash
   # Linux / macOS
   export FIRMS_MAP_KEY="your_key_here"
   ```

3. **Persist (optional):**

   ```powershell
   [Environment]::SetEnvironmentVariable("FIRMS_MAP_KEY", "your_key_here", "User")
   ```

> **Without a key the script still runs.** It skips the FIRMS layer entirely and
> classifies activity from eruption recency alone; popups show
> *"unknown (FIRMS unavailable)"* for hotspot counts.

### Secrets & Key Handling

- The key is read **only** from the `FIRMS_MAP_KEY` environment variable — it is
  never hard-coded, written to disk, or embedded in the output HTML.
- All console output is **masked** via an internal `mask_secret()` helper: at
  most the first 4 and last 2 characters are shown (e.g. `a1b2******z9`);
  short values are fully masked.
- Error messages scrub the key from request URLs and response bodies before
  printing, so a failed request can never leak it into logs or tracebacks.
- `.gitignore` excludes `.env`, cached data, and generated maps so nothing
  secret or bulky is ever committed.

---

## Usage

```bash
python volcano_monitor_live.py                 # full run: ~298 volcanoes, ~5 min with FIRMS
python volcano_monitor_live.py --limit 20      # quick smoke test (first 20 volcanoes)
python volcano_monitor_live.py --days 3        # 3-day FIRMS look-back window
python volcano_monitor_live.py --no-hotspots   # skip FIRMS; recency-only classification
```

| Flag | Type | Default | Description |
|---|---|---|---|
| `--limit N` | int | all | Process only the first *N* roster rows (testing) |
| `--days N` | int | `7` | FIRMS thermal look-back window in days |
| `--no-hotspots` | flag | off | Disable the FIRMS layer entirely |

**Runtime behavior:**

1. Loads the GVP roster (cache hit → instant; miss → download + cache)
2. Filters to volcanoes with `last_eruption_year ≥ current_year − 50`
3. Queries FIRMS per volcano with progress output every 25 requests
4. Classifies each volcano and renders the map
5. Saves `volcano_activity_map_live.html` and opens it in the default browser

---

## Activity Classification Algorithm

Activity level is a deterministic function of **eruption recency** and **live thermal
detections**:

| Condition | Level | Marker color |
|---|---|---|
| hotspots > 0 **and** erupted ≤ 10 yrs ago | **Very High** | 🟥 `darkred` |
| hotspots > 0 **or** erupted ≤ 10 yrs ago | **High** | 🟥 `red` |
| erupted ≤ 50 yrs ago | **Medium** | 🟧 `orange` |
| otherwise | **Low** | 🟫 `beige` |

**Missing-data semantics:** a FIRMS query failure yields `None` (*unknown*), which is
deliberately **not** conflated with `0` (*no detections*). When hotspots are unknown,
classification falls back to recency only (≤10 yrs → Very High, ≤50 yrs → High, else
Medium).

---

## Configuration Reference

All tunables are module-level constants in `volcano_monitor_live.py`:

| Constant | Default | Description |
|---|---|---|
| `GVP_CSV_URL` | Live Atlas mirror | Holocene roster download URL |
| `CACHE_FILE` | `data/holocene_volcanoes.csv` | Local roster cache path |
| `CACHE_TTL_DAYS` | `7` | Cache freshness window |
| `RECENT_YEARS` | `50` | Roster filter: show volcanoes that erupted within N years |
| `FIRMS_DEFAULT_DAYS` | `7` | Default thermal look-back window |
| `FIRMS_SOURCES` | `VIIRS_SNPP_NRT,VIIRS_NOAA20_NRT,VIIRS_NOAA21_NRT` | FIRMS satellite sources |
| `FIRMS_BBOX_DEG` | `0.5` | Half-size (degrees) of the search box per volcano |
| `FIRMS_REQUEST_DELAY` | `1.1 s` | Inter-request delay (NASA rate limit ≈ 1 req/s) |
| `COLOR_MAPPING` | — | Activity level → Folium marker color |

Environment variables:

| Variable | Required | Description |
|---|---|---|
| `FIRMS_MAP_KEY` | for hotspot layer | NASA FIRMS API key |

---

## Caching & Rate Limiting

- **Roster cache:** the GVP CSV is written to `data/holocene_volcanoes.csv` on first
  download and reused for 7 days. Delete the file to force a refresh.
- **FIRMS rate limiting:** a fixed 1.1 s delay between requests keeps the client under
  NASA's ~1 request/second guideline. A full ~298-volcano run therefore takes
  **≈ 5.5 minutes**. Use `--limit` for fast iteration.
- **Session reuse:** all FIRMS calls share a single `requests.Session` for connection
  pooling.

---

## Error Handling & Degradation

The script is designed to degrade gracefully rather than fail:

| Failure | Behavior |
|---|---|
| GVP download fails | Falls back to a built-in 7-volcano static list; map still renders |
| Cached CSV corrupt / missing columns | Re-downloads automatically |
| Schema drift (missing required columns) | Aborts with a clear error listing the missing columns |
| FIRMS key not set | Skips hotspot layer; recency-only classification |
| Individual FIRMS query fails | That volcano's hotspot count = *unknown* (not zero); run continues |
| Browser cannot be opened | Prints the file path for manual opening |

---

## Output

- **`volcano_activity_map_live.html`** — self-contained interactive map:
  - ~298 color-coded volcano markers (Esri World Topo basemap)
  - Per-volcano popups: name, region, type, GVP number, activity level,
    last eruption year, and FIRMS hotspot count
  - Hover tooltips and a fixed on-map legend
  - Opens automatically in the default browser after generation

---

## Project Structure

```
VolcanoLikely/
├── volcano_monitor_live.py        # ★ Live monitor (GVP + FIRMS) — recommended
├── volcano_monitor.py             # Static demo (hardcoded list, simulated data)
├── volcano_monitor_enhanced.py    # Enhanced static demo variant
├── data/
│   └── holocene_volcanoes.csv     # GVP roster cache (auto-generated, 7-day TTL)
├── volcano_activity_map_live.html # Generated output
├── requirements.txt               # Runtime dependencies
└── README.md
```

---

## Technologies

- **Python 3.13**
- **Folium** — Leaflet.js map generation with marker popups/tooltips
- **pandas** — CSV ingestion, numeric coercion, and filtering
- **requests** — HTTP with session pooling and timeouts

---

## Attribution & Licensing

- **Code:** MIT License — see repository.
- **Volcano data:** Smithsonian Global Volcanism Program (VOTW v5.2),
  distributed via [liveatlasearth/volcanoes-near-cities](https://github.com/liveatlasearth/volcanoes-near-cities) — **CC BY 4.0**.
- **Thermal detections:** NASA FIRMS (Fire Information for Resource Management
  System), near-real-time VIIRS products — data courtesy of NASA LANCE FIRMS.
  See <https://firms.modaps.eosdis.nasa.gov/> for terms of use.
- **Basemap:** Esri World Topo tiles — Tiles © Esri, Sources: Esri, HERE,
  Garmin, USGS, NPS, and others. See
  <https://www.esri.com/en-us/legal/terms/full-master-agreement> for terms.

> The runtime prints both attributions on every execution, and the map legend
> embeds them, to satisfy the CC BY 4.0 license terms of the volcano dataset.