# 🌡️ UHI Scout

**QGIS Plugin for IPCC AR6 Urban Heat Island Risk Mapping & ENVI-met Domain Export**

[![QGIS](https://img.shields.io/badge/QGIS-%3E%3D%203.16-green?logo=qgis)](https://qgis.org)
[![Python](https://img.shields.io/badge/Python-3.x-blue?logo=python)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Overview

UHI Scout is a QGIS plugin that brings IPCC AR6 climate risk assessment directly into the GIS workflow. It replaces hours of manual, multi-tool analysis with a single interactive panel — compute risk indices, visualise priority hotspots, export simulation domains, and generate publication-ready reports, all without leaving QGIS.

**Study area:** 1,278 grid cells covering the Bakkarwala region of Delhi, India, derived from Landsat, VIIRS, and Google Earth Engine data.

---

## Features

### 🔬 IPCC AR6 Risk Engine
- Computes **Hazard (H)**, **Exposure (E)**, **Vulnerability (V)**, and **Mitigation Potential (MPI)** sub-indices
- Derives a composite **Heat Risk Index (HRI)** and **Intervention Priority Score (IPS)**
- All variables min-max normalised to [0, 1] with inverted handling for albedo and SVF
- Formula: `HRI = wH·H + wE·E + wV·V` and `IPS = normalise(HRI × (1 − MPI))`

### 🎛️ Interactive Weight Sliders
- 3 top-level IPCC component weights (Hazard, Exposure, Vulnerability)
- 16 sub-indicator weights across 4 collapsible groups
- Weights auto-normalise — adjust any slider and hit Compute to see results instantly

### 🗺️ Six Switchable Risk Maps
| Layer | Colour Ramp | Purpose |
|---|---|---|
| Hazard (H) | Red sequential | Physical heat signal |
| Exposure (E) | Orange sequential | Population & infrastructure at risk |
| Vulnerability (V) | Purple sequential | Inability to cope |
| Mitigation (MPI) | Green-to-red diverging | Existing cooling assets |
| Heat Risk Index (HRI) | Red-green diverging | Combined scientific risk score |
| Intervention Priority (IPS) | Dark red sequential | **Where to act first** |

Switch between layers via dropdown — no recomputation needed, just re-rendering.

### 📊 Top-10 Hotspot Table
- Ranked by IPS (descending)
- Shows row ID, LST, population density, HRI, and IPS per cell
- **Click any row to zoom** the map canvas to that grid cell

### 📤 ENVI-met Domain Export
- Classifies grid cells into ENVI-met material IDs (water, grass, pavement, concrete, asphalt)
- Exports a shapefile with `height_m`, `floors`, `material_id`, and `IPS` attributes
- Automatically computes a buffered bounding box (~50 m margin) around the top-priority cluster
- Ready to import directly into ENVI-met for microclimate simulation

### 📄 One-Click PDF Report
- Title block with generation timestamp
- All 6 risk maps embedded as images (2-column layout)
- Top-10 hotspot table with colour-coded IPS cells
- Min/Mean/Max statistics for each index
- IPCC AR6 methodology citation paragraph
- ENVI-met simulation domain coordinates (if exported)

---

## Data Sources

| Input | Source |
|---|---|
| Land Surface Temperature (LST) | Landsat 8/9 |
| NDBI, NDVI, Albedo | Landsat 8/9 |
| Nighttime Light | VIIRS DNB |
| Building Floors & Height | Google Earth Engine (GEE) |
| Population Density | WorldPop |
| Green/Water Cover | ESA WorldCover |
| Sky View Factor Proxy | Derived from building geometry |

All data is pre-processed and bundled in `bakkarwala.gpkg` (1,278 features × 35 columns, EPSG:4326).

---

## Requirements

| Requirement | Notes |
|---|---|
| **QGIS** ≥ 3.16 | Desktop GIS host |
| **PyQt5/PyQt6** | Bundled with QGIS — no separate install |
| **bakkarwala.gpkg** | Included in releases |
| **No external Python libs** | No geopandas, no pyarrow, no pandas — everything runs on QGIS's bundled Python |

---

## Installation

### Method A — Install from ZIP (Recommended)

1. Download `uhi_scout_v2.0.0.zip` from the [Releases](../../releases) page
2. Open QGIS → **Plugins → Manage and Install Plugins**
3. Click the **Install from ZIP** tab (left sidebar)
4. Browse to the downloaded ZIP → click **Install Plugin**
5. Go to **Installed** tab → tick **UHI Scout** to enable

### Method B — Manual Copy

Copy the `uhi_scout/` folder to your QGIS plugins directory:

| OS | Path |
|---|---|
| **Windows** | `%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\` |
| **Linux** | `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/` |
| **macOS** | `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/` |

Then: **Plugins → Manage and Install Plugins → Installed → enable "UHI Scout"**

### Method C — Installer Script

```bash
python install.py
```

This auto-detects your OS and copies the plugin to the correct QGIS plugins path.

---

## Quick Start

1. **Open the dock:** Click the toolbar icon or **Plugins → UHI Scout**
2. **Load data:** Click **Load GeoPackage…** → select `bakkarwala.gpkg`
   - Status turns green: `✓ 1278 features loaded, all required fields present`
3. **Compute:** Click **▶ Compute** (runs in background thread, ~1-2 seconds)
4. **Explore:**
   - Switch map layers via the **Active Map Layer** dropdown
   - Review summary statistics (Min / Mean / Max + severity badge)
   - Click hotspot table rows to zoom to priority grid cells
5. **Export:**
   - 📤 **Export ENVI-met Domain** → saves classified shapefile
   - 📄 **Save PDF Report** → generates publication-ready PDF

---

## Plugin Architecture

```
uhi_scout/
├── __init__.py               ← QGIS entry point (classFactory)
├── metadata.txt              ← Plugin manifest
├── uhi_scout.py              ← Main class — menu/toolbar wiring
├── hri_calculator.py         ← IPCC engine (pure Python, no QGIS deps)
├── symbology.py              ← Graduated renderers for 6 output layers
├── layer_loader.py           ← GeoPackage → QgsVectorLayer
├── hri_dock.py               ← Interactive dock panel (full UI)
├── envimet_exporter.py       ← Material classification + .shp export
├── report_generator.py       ← PDF report via QPrinter
├── icons/
│   └── icon.png              ← 32×32 toolbar icon
└── README.md                 ← This file
```

### Data Flow

```
bakkarwala.gpkg
      │
      ▼
layer_loader.py ──► QgsVectorLayer in QGIS project
      │
      ▼
hri_dock.py ──► user adjusts sliders ──► extract features
      │
      ▼
hri_calculator.py ──► compute_ipcc_indices() ──► {H, E, V, MPI, HRI, IPS}
      │
      ▼
hri_dock.py ──► writes 6 fields back to layer attributes
      │
      ├──► symbology.py ──► renders selected layer with colour ramp
      ├──► hri_dock.py  ──► updates summary stats + hotspot table
      │
      ▼ (on button click)
envimet_exporter.py ──► classifies materials ──► exports .shp
report_generator.py ──► captures maps ──► exports .pdf
```

---

## ENVI-met Material Classification

Materials are assigned by priority (first match wins):

| Priority | Condition | ENVI-met ID | Material |
|---|---|---|---|
| 1 | `water_cover_pct_100m > 4.0` | `WA` | Water body |
| 2 | `green_cover_pct_100m > 10.0` | `XX` | Medium grass/shrub |
| 3 | `impervious_fraction > 0.60` | `0300ST` | Dense sealed pavement |
| 4 | `albedo > 0.167` | `0100ST` | Light concrete roof |
| 5 | `albedo ≤ 0.167 AND NDBI > 0.03` | `0200ST` | Dark asphalt pavement |
| 6 | Default | `0100ST` | Light concrete roof |

---

## IPCC AR6 Methodology

This plugin implements the IPCC Sixth Assessment Report climate risk framework:

```
Risk = f(Hazard, Exposure, Vulnerability)
```

Extended with:

```
HRI = wH · H_index + wE · E_index + wV · V_index
IPS = normalise( HRI × (1 − MPI) )
```

| Component | Meaning when HIGH |
|---|---|
| **Hazard (H)** | Hot, built-up, dark-surfaced, high nighttime radiance |
| **Exposure (E)** | Dense population, heavy roads, large building mass |
| **Vulnerability (V)** | No green cover, no water, sealed surfaces, sky blocked |
| **Mitigation (MPI)** | Good green cover, water bodies, improving vegetation trend |
| **HRI** | Core scientific risk output |
| **IPS** | Core planning output — **where to act first** |

All variables are min-max normalised to [0, 1]. Inverted variables (albedo, SVF) use `1 − normalised_value`.

---

## Development

### Running Tests

```bash
python test_plugin.py
```

Runs 78 standalone tests (no QGIS required) covering structure, syntax, imports, calculator logic, classification rules, and icon validity.

### Plugin Reloader (recommended during development)

1. Install **Plugin Reloader** from the QGIS Plugin Manager
2. Right-click the reload button → Configure → select **UHI Scout**
3. After code changes, click 🔄 to reload without restarting QGIS

### Syntax Check

```bash
python -m py_compile uhi_scout/hri_calculator.py
```

---

## Known Constraints

- **No geopandas/pyarrow/pandas** — QGIS's bundled Python does not include these. The plugin uses only standard library + PyQt5/PyQt6 + PyQGIS.
- **building_density** is constant (11.04) across all cells in the current dataset.
- **Meteorological fields** (temp_C, solar_wm2, wind_ms, rh) are uniform forcing values, not spatial variables.
- **height** column is floor-to-floor constant (architectural assumption), NOT total building height. Use `height_total_m` for actual building height.

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

## Citation

If you use this plugin in academic work, please cite:

```
UHI Scout (2026). QGIS Plugin for IPCC AR6 Urban Heat Island
Risk Mapping and ENVI-met Domain Export. Version 2.0.0.
https://github.com/Tanveer-heir/uhi-scout
```

---

## Acknowledgements

- **IPCC AR6** — Conceptual risk framework
- **Google Earth Engine** — Building height derivation
- **ENVI-met** — Microclimate simulation target format
- **QGIS** — Open-source GIS platform
