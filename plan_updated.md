# Bakkarwala UHI Scout — QGIS Plugin
## Full Development Plan & Technical Specification

**Purpose of this document:** This is a complete, self-contained build spec. A developer should be able to build the entire plugin from this file alone, without needing any other context. It contains the conceptual framework, the exact dataset schema, working code for modules already built and tested, detailed specifications for modules not yet built, the full day-by-day plan, and known pitfalls already discovered during development.

**Project:** Urban Heat Island risk mapping + ENVI-met domain export, for the Bakkarwala region, Delhi, India.

> **STATUS UPDATE:** `bakkarwala.gpkg` is already available — Day 0 (GEE height calculation + dataset conversion) is **COMPLETE**. Development starts at Day 1.

---

## 1. Project Overview

Bakkarwala UHI Scout is a QGIS plugin that does three things, in one tool, that currently require manual work across multiple disconnected tools:

1. **Computes an IPCC AR6-grounded Heat Risk Index** from a remote-sensing-derived dataset (1,278 grid cells, 35 columns, sourced from Google Earth Engine), with live interactive weight controls.
2. **Identifies and ranks intervention priority sites** — i.e. tells a planner exactly where to act first.
3. **Exports an ENVI-met-ready simulation domain** (shapefile with correct material classification) for the highest-priority area, removing the most tedious manual step in any microclimate simulation workflow.
4. **Generates a one-click PDF report** suitable for academic or planning submission.

The target user (for this build) is an intermediate Python/QGIS developer with roughly one week to deliver a working, demonstrable plugin.

---

## 2. Conceptual Framework — IPCC AR6 Risk Model

The plugin is built around the IPCC Sixth Assessment Report (AR6) climate risk framework:

```
Risk = f ( Hazard × Exposure × Vulnerability )
```

This is extended with a fourth component — **Mitigation Potential** — and a derived planning output, the **Intervention Priority Score**:

```
HRI = wH · H_index + wE · E_index + wV · V_index
IPS = normalise( HRI × (1 − MPI) )
```

| Component | Definition | Meaning when HIGH |
|---|---|---|
| **Hazard (H)** | The physical heat signal already present | Hot, built-up, dark-surfaced, high night-time radiance |
| **Exposure (E)** | Who/what is in the hazard's path | Dense population, heavy roads, large building mass |
| **Vulnerability (V)** | Inability to cope with the hazard | No green cover, no water, sealed surfaces, sky blocked |
| **Mitigation Potential (MPI)** | Existing cooling assets already present | Good green cover, water bodies, improving vegetation trend |
| **Heat Risk Index (HRI)** | Combined IPCC risk score | The core scientific output |
| **Intervention Priority Score (IPS)** | HRI scaled by remaining mitigation gap | The core planning output — where to act first |

All five raw-data groups are min-max normalised to [0, 1] per column before weighting, so units never distort the score. Inverted variables (albedo, SVF) are computed as `1 − normalised_value` because *low* values of these indicate *higher* risk.

---

## 3. Dataset Specification

**Source file:** `bakkarwala.gpkg` ✅ **ALREADY AVAILABLE — no conversion needed**
**Shape:** 1,278 rows × 35 columns
**Unit of analysis:** grid cell (`grid_cell_id`), not individual building

### 3.1 Full Column Reference

| Column | IPCC Role | Description | Observed Range |
|---|---|---|---|
| `ogc_fid`, `id`, `row_id`, `grid_cell_id` | Identifier | Unique keys for joins | — |
| `geometry` | Identifier | Grid cell polygon | — |
| `height` | ENVI-met input | **Floor-to-floor height constant** (architectural assumption, e.g. 3.0 m) — NOT total building height | constant |
| `var`, `source`, `region` | Metadata | Provenance fields | — |
| `LST` | **Hazard** | Land Surface Temperature (°C) | 27.71 – 28.59 |
| `NDBI` | **Hazard** | Normalised Difference Built-up Index | −0.025 – 0.045 |
| `albedo` | **Hazard** (inverted) | Surface reflectivity; low = more heat absorbed | 0.164 – 0.168 |
| `impervious_fraction` | **Vulnerability** | Fraction of cell that is sealed surface | 0.423 – 0.612 |
| `nighttime_light` | **Hazard** | VIIRS night radiance; proxy for urbanisation/waste heat | 28.55 – 33.04 |
| `green_cover_pct_100m` / `_250m` | **Mitigation** | % green cover within buffer | 5.75 – 16.10 |
| `delta_NDVI` | **Mitigation** | Change in vegetation index over time; positive = greening | −0.068 – 0.194 |
| `water_cover_pct_100m` / `_250m` | **Mitigation** | % water cover within buffer | 3.20 – 5.67 |
| `NDVI`, `NDVI_local` | **Mitigation** | Current vegetation density | 0.24 – 0.35 |
| `population_density` | **Exposure** | People per cell | 68.3 – 146.2 |
| `road_density` | **Exposure** | Road length per cell area | 0 – 0.252 |
| `roof_area` | ENVI-met input | Total roof footprint area per cell | — |
| `building_floors` | ENVI-met input | **Recalculated from GEE-derived height** — already in the .gpkg | — |
| `total_floor_area` | **Exposure** | Total built floor area per cell | — |
| `building_density` | **Exposure** | Building footprint ratio | constant (11.04) |
| `bldg_count_per_cell` | ENVI-met input | Number of buildings in cell | — |
| `SVF_proxy` | **Vulnerability** (inverted) | Sky View Factor proxy; low = heat trapped | 0.583 – 0.713 |
| `temp_C`, `solar_wm2`, `wind_ms`, `rh` | Site forcing | **Uniform meteorological forcing values** — same for every row, NOT spatial variables. Treat as a single config object, not per-cell attributes. | constant |
| `green_deficit` | **Vulnerability** | Gap between required and actual green cover | — |
| `water_deficit` | **Vulnerability** | Gap between required and actual water cover | — |

### 3.2 Required Fields for Plugin to Run

```python
REQUIRED_FIELDS = [
    "LST", "NDBI", "albedo", "nighttime_light",
    "population_density", "road_density", "building_density", "total_floor_area",
    "green_deficit", "water_deficit", "impervious_fraction", "SVF_proxy",
    "green_cover_pct_100m", "water_cover_pct_100m", "delta_NDVI", "NDVI",
]
```

---

## 4. ✅ Day 0 — COMPLETE (bakkarwala.gpkg already exists)

`bakkarwala.gpkg` is already prepared with all 35 columns including GEE-derived `building_floors` and `height_total_m`. **Skip this section entirely and start at Day 1.**

For reference only — the original GEE script and pandas join code that produced this file are preserved in `docs/day0_reference/` in the repository.

> **Verify your file is ready:** Open `bakkarwala.gpkg` in plain QGIS (no plugin). Confirm:
> - Layer loads with no errors
> - 1,278 features visible
> - Attribute table shows all columns including `building_floors` (non-constant values) and `height_total_m`
> - CRS is EPSG:4326

---

## 5. Plugin Architecture

### 5.1 Folder Structure

```
bakkarwala_uhi_scout/
├── __init__.py                  # QGIS entry point (classFactory)
├── metadata.txt                 # Plugin manifest
├── bakkarwala_uhi_scout.py      # Main plugin class — menu/toolbar wiring
├── hri_calculator.py            # IPCC engine — pure Python, no QGIS dependency
├── symbology.py                 # Graduated renderers for all 6 output layers
├── layer_loader.py              # Loads GeoPackage into QGIS
├── hri_dock.py                  # Interactive dock panel (UI)
├── envimet_exporter.py          # ENVI-met material classification + shapefile export
├── report_generator.py          # PDF report generator
├── icons/
│   └── icon.png                 # Toolbar icon (any 24x24 or 32x32 PNG)
└── README.md
```

### 5.2 Data Flow

```
bakkarwala.gpkg  ← already on disk, no conversion needed
      │
      ▼
layer_loader.py  ──► QgsVectorLayer loaded into QGIS project
      │
      ▼
hri_dock.py  ──► user adjusts sliders ──► extract_feature_dicts()
      │
      ▼
hri_calculator.py  ──► compute_ipcc_indices() ──► {H, E, V, MPI, HRI, IPS} per feature
      │
      ▼
hri_dock.py  ──► writes 6 fields back to layer attribute table
      │
      ├──► symbology.py  ──► renders selected layer with colour ramp
      ├──► hri_dock.py   ──► updates summary stats + top-10 hotspot table
      │
      ▼ (on button click)
envimet_exporter.py  ──► classifies materials ──► exports .shp domain
report_generator.py  ──► captures maps + builds ──► exports .pdf
```

---

## 6. Module Specifications

### 6.1 `hri_calculator.py` — ✅ COMPLETE, tested, copy as-is

```python
"""
hri_calculator.py
---------------
Heat Risk Index using the IPCC AR6 risk framework:

    Risk = f(Hazard, Exposure, Vulnerability)

Extended here with:

    Mitigation Potential Index (MPI)  — existing cooling assets
    Intervention Priority Score (IPS) = HRI × (1 − MPI)
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# ─────────────────────────────────────────────────────────────
# Column name constants  (match your dataset fields exactly)
# ─────────────────────────────────────────────────────────────

COL_LST             = "LST"
COL_NDBI            = "NDBI"
COL_ALBEDO          = "albedo"
COL_NIGHTLIGHT      = "nighttime_light"

COL_POPULATION      = "population_density"
COL_ROAD_DENSITY    = "road_density"
COL_BLDG_DENSITY    = "building_density"
COL_FLOOR_AREA      = "total_floor_area"

COL_GREEN_DEF       = "green_deficit"
COL_WATER_DEF       = "water_deficit"
COL_IMPERVIOUS      = "impervious_fraction"
COL_SVF             = "SVF_proxy"

COL_GREEN_100       = "green_cover_pct_100m"
COL_WATER_100       = "water_cover_pct_100m"
COL_DELTA_NDVI      = "delta_NDVI"
COL_NDVI            = "NDVI"

FIELD_HAZARD        = "H_index"
FIELD_EXPOSURE      = "E_index"
FIELD_VULNERABILITY = "V_index"
FIELD_MITIGATION    = "MPI"
FIELD_HRI           = "HRI"
FIELD_PRIORITY      = "IPS"

OUTPUT_FIELDS = [
    FIELD_HAZARD, FIELD_EXPOSURE, FIELD_VULNERABILITY,
    FIELD_MITIGATION, FIELD_HRI, FIELD_PRIORITY,
]

REQUIRED_FIELDS = [
    COL_LST, COL_NDBI, COL_ALBEDO, COL_NIGHTLIGHT,
    COL_POPULATION, COL_ROAD_DENSITY, COL_BLDG_DENSITY,
    COL_GREEN_DEF, COL_WATER_DEF, COL_IMPERVIOUS, COL_SVF,
    COL_GREEN_100, COL_WATER_100, COL_DELTA_NDVI, COL_NDVI,
]


@dataclass
class HazardWeights:
    lst:        float = 0.40
    ndbi:       float = 0.30
    albedo:     float = 0.15
    nightlight: float = 0.15

@dataclass
class ExposureWeights:
    population:   float = 0.45
    road:          float = 0.25
    bldg_density:  float = 0.20
    floor_area:    float = 0.10

@dataclass
class VulnerabilityWeights:
    green_def:   float = 0.30
    water_def:   float = 0.25
    impervious:  float = 0.25
    svf:         float = 0.20

@dataclass
class MitigationWeights:
    green_cover: float = 0.35
    water_cover: float = 0.25
    delta_ndvi:  float = 0.25
    ndvi:        float = 0.15

@dataclass
class ComponentWeights:
    hazard:        float = 0.35
    exposure:      float = 0.30
    vulnerability: float = 0.35

    def normalised(self) -> "ComponentWeights":
        total = self.hazard + self.exposure + self.vulnerability
        if total == 0:
            total = 1.0
        return ComponentWeights(
            hazard        = self.hazard        / total,
            exposure      = self.exposure      / total,
            vulnerability = self.vulnerability / total,
        )

@dataclass
class IPCCWeights:
    components:    ComponentWeights     = field(default_factory=ComponentWeights)
    hazard:        HazardWeights        = field(default_factory=HazardWeights)
    exposure:      ExposureWeights      = field(default_factory=ExposureWeights)
    vulnerability: VulnerabilityWeights = field(default_factory=VulnerabilityWeights)
    mitigation:    MitigationWeights    = field(default_factory=MitigationWeights)


def _safe_float(v) -> float:
    try:
        return float(v) if v is not None else 0.0
    except (TypeError, ValueError):
        return 0.0

def _minmax(values: List[float]) -> List[float]:
    mn, mx = min(values), max(values)
    r = mx - mn
    if r == 0:
        return [0.5] * len(values)
    return [(v - mn) / r for v in values]

def _weighted_index(components: List[List[float]], weights: List[float]) -> List[float]:
    total_w = sum(weights) or 1.0
    w = [wi / total_w for wi in weights]
    n = len(components[0])
    return [
        sum(components[c][i] * w[c] for c in range(len(components)))
        for i in range(n)
    ]

def _col(features: List[Dict], key: str) -> List[float]:
    return [_safe_float(f.get(key)) for f in features]


def compute_ipcc_indices(
    features: List[Dict],
    weights: Optional[IPCCWeights] = None,
) -> Dict[str, List[float]]:
    if weights is None:
        weights = IPCCWeights()

    n = len(features)
    if n == 0:
        return {k: [] for k in OUTPUT_FIELDS}

    h = weights.hazard
    H = _weighted_index(
        [
            _minmax(_col(features, COL_LST)),
            _minmax(_col(features, COL_NDBI)),
            [1 - v for v in _minmax(_col(features, COL_ALBEDO))],
            _minmax(_col(features, COL_NIGHTLIGHT)),
        ],
        [h.lst, h.ndbi, h.albedo, h.nightlight],
    )

    e = weights.exposure
    E = _weighted_index(
        [
            _minmax(_col(features, COL_POPULATION)),
            _minmax(_col(features, COL_ROAD_DENSITY)),
            _minmax(_col(features, COL_BLDG_DENSITY)),
            _minmax(_col(features, COL_FLOOR_AREA)),
        ],
        [e.population, e.road, e.bldg_density, e.floor_area],
    )

    v = weights.vulnerability
    V = _weighted_index(
        [
            _minmax(_col(features, COL_GREEN_DEF)),
            _minmax(_col(features, COL_WATER_DEF)),
            _minmax(_col(features, COL_IMPERVIOUS)),
            [1 - x for x in _minmax(_col(features, COL_SVF))],
        ],
        [v.green_def, v.water_def, v.impervious, v.svf],
    )

    m = weights.mitigation
    MPI = _weighted_index(
        [
            _minmax(_col(features, COL_GREEN_100)),
            _minmax(_col(features, COL_WATER_100)),
            _minmax(_col(features, COL_DELTA_NDVI)),
            _minmax(_col(features, COL_NDVI)),
        ],
        [m.green_cover, m.water_cover, m.delta_ndvi, m.ndvi],
    )

    cw = weights.components.normalised()
    HRI = [
        cw.hazard * h_i + cw.exposure * e_i + cw.vulnerability * v_i
        for h_i, e_i, v_i in zip(H, E, V)
    ]

    IPS = [hri * (1.0 - mpi) for hri, mpi in zip(HRI, MPI)]
    IPS = _minmax(IPS)

    return {
        FIELD_HAZARD:        H,
        FIELD_EXPOSURE:      E,
        FIELD_VULNERABILITY: V,
        FIELD_MITIGATION:    MPI,
        FIELD_HRI:           HRI,
        FIELD_PRIORITY:      IPS,
    }


SEVERITY_BREAKS = [
    (0.80, "Critical",  "#d73027"),
    (0.60, "High",      "#fc8d59"),
    (0.40, "Moderate",  "#fee090"),
    (0.20, "Low",       "#91cf60"),
    (0.00, "Minimal",   "#1a9850"),
]

MITIGATION_BREAKS = [
    (0.80, "Excellent",   "#1a9850"),
    (0.60, "Good",        "#91cf60"),
    (0.40, "Moderate",    "#fee090"),
    (0.20, "Limited",     "#fc8d59"),
    (0.00, "Critical gap","#d73027"),
]

def classify_score(score: float, breaks=None) -> Tuple[str, str]:
    if breaks is None:
        breaks = SEVERITY_BREAKS
    for threshold, label, colour in breaks:
        if score >= threshold:
            return label, colour
    return breaks[-1][1], breaks[-1][2]

def top_hotspots(
    features: List[Dict],
    indices: Dict[str, List[float]],
    score_field: str = FIELD_PRIORITY,
    n: int = 10,
) -> List[Dict]:
    scores = indices[score_field]
    paired = sorted(zip(scores, range(len(features))), reverse=True)
    result = []
    for score, i in paired[:n]:
        row = {k: round(indices[k][i], 4) for k in OUTPUT_FIELDS}
        row["row_id"] = features[i].get("row_id", i)
        row[COL_LST]   = round(_safe_float(features[i].get(COL_LST)), 3)
        row[COL_POPULATION] = round(_safe_float(features[i].get(COL_POPULATION)), 1)
        result.append(row)
    return result
```

### 6.2 `symbology.py` — ✅ COMPLETE, tested, copy as-is

```python
"""
symbology.py
------------
Graduated renderers for all six IPCC output fields.
"""

from qgis.core import (
    QgsGraduatedSymbolRenderer, QgsRendererRange, QgsSymbol, QgsVectorLayer,
)
from qgis.PyQt.QtGui import QColor

from .hri_calculator import (
    FIELD_HAZARD, FIELD_EXPOSURE, FIELD_VULNERABILITY,
    FIELD_MITIGATION, FIELD_HRI, FIELD_PRIORITY,
)

_RAMPS = {
    FIELD_HAZARD: [
        (1.01, "#67000d", "Very High Hazard"),
        (0.80, "#cb181d", "High Hazard"),
        (0.60, "#fb6a4a", "Moderate Hazard"),
        (0.40, "#fcbba1", "Low Hazard"),
        (0.20, "#fff5f0", "Minimal Hazard"),
    ],
    FIELD_EXPOSURE: [
        (1.01, "#7f2704", "Very High Exposure"),
        (0.80, "#d94801", "High Exposure"),
        (0.60, "#fd8d3c", "Moderate Exposure"),
        (0.40, "#fdbe85", "Low Exposure"),
        (0.20, "#fff5eb", "Minimal Exposure"),
    ],
    FIELD_VULNERABILITY: [
        (1.01, "#3f007d", "Very High Vulnerability"),
        (0.80, "#6a51a3", "High Vulnerability"),
        (0.60, "#9e9ac8", "Moderate Vulnerability"),
        (0.40, "#cbc9e2", "Low Vulnerability"),
        (0.20, "#f2f0f7", "Minimal Vulnerability"),
    ],
    FIELD_MITIGATION: [
        (1.01, "#1a9850", "Excellent Mitigation"),
        (0.80, "#91cf60", "Good Mitigation"),
        (0.60, "#fee08b", "Moderate Mitigation"),
        (0.40, "#fc8d59", "Limited Mitigation"),
        (0.20, "#d73027", "Critical Gap"),
    ],
    FIELD_HRI: [
        (1.01, "#d73027", "Critical Risk"),
        (0.80, "#fc8d59", "High Risk"),
        (0.60, "#fee090", "Moderate Risk"),
        (0.40, "#91cf60", "Low Risk"),
        (0.20, "#1a9850", "Minimal Risk"),
    ],
    FIELD_PRIORITY: [
        (1.01, "#7f0000", "Priority 1 — Act Now"),
        (0.80, "#d73027", "Priority 2 — Urgent"),
        (0.60, "#fc8d59", "Priority 3 — Plan"),
        (0.40, "#fee090", "Priority 4 — Monitor"),
        (0.20, "#1a9850", "Priority 5 — Maintain"),
    ],
}

_BOUNDARIES = [0.0, 0.20, 0.40, 0.60, 0.80, 1.01]


def apply_symbology(layer: QgsVectorLayer, field: str) -> None:
    if not layer or not layer.isValid():
        return
    ramp = _RAMPS.get(field, _RAMPS[FIELD_HRI])

    ranges = []
    for i in range(len(_BOUNDARIES) - 1):
        lo = _BOUNDARIES[i]
        hi = _BOUNDARIES[i + 1]
        _, colour, label = ramp[-(i + 1)]

        sym = QgsSymbol.defaultSymbol(layer.geometryType())
        sym.setColor(QColor(colour))
        sym.setOpacity(0.85)
        ranges.append(QgsRendererRange(lo, hi, sym, label))

    renderer = QgsGraduatedSymbolRenderer(field, ranges)
    layer.setRenderer(renderer)
    layer.triggerRepaint()
```

### 6.3 `layer_loader.py` — ✅ COMPLETE, GeoPackage-only (no geopandas dependency)

```python
"""
layer_loader.py
---------------
Loads bakkarwala.gpkg into QGIS directly — no conversion needed.
The GeoPackage is already prepared and ready to use.
"""

from __future__ import annotations
import os
from typing import Optional
from qgis.core import QgsVectorLayer, QgsProject


def load_layer(path: str, layer_name: str = "Bakkarwala Dataset") -> Optional[QgsVectorLayer]:
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".gpkg", ".shp", ".geojson"):
        raise ValueError(
            f"Unsupported format: {ext}. Please provide bakkarwala.gpkg directly."
        )
    layer = QgsVectorLayer(path, layer_name, "ogr")
    if not layer.isValid():
        return None
    QgsProject.instance().addMapLayer(layer)
    return layer


def get_or_load_layer(path: str, layer_name: str = "Bakkarwala Dataset") -> Optional[QgsVectorLayer]:
    for lyr in QgsProject.instance().mapLayersByName(layer_name):
        if lyr.isValid():
            return lyr
    return load_layer(path, layer_name)


def extract_feature_dicts(layer: QgsVectorLayer) -> list[dict]:
    fields = [f.name() for f in layer.fields()]
    return [
        {field: feat[field] for field in fields}
        for feat in layer.getFeatures()
    ]
```

### 6.4 `bakkarwala_uhi_scout.py` — ✅ COMPLETE, copy as-is

```python
import os
from qgis.PyQt.QtWidgets import QAction
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtCore import Qt
from .hri_dock import HRIDockWidget   # NOTE: matches hri_dock.py, not hvi_dock.py


class BakkarwalaUHIScout:
    PLUGIN_NAME = "Bakkarwala UHI Scout"

    def __init__(self, iface):
        self.iface = iface
        self.dock = None
        self.action = None

    def initGui(self):
        icon_path = os.path.join(os.path.dirname(__file__), "icons", "icon.png")
        icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()

        self.action = QAction(icon, self.PLUGIN_NAME, self.iface.mainWindow())
        self.action.setCheckable(True)
        self.action.triggered.connect(self._toggle_dock)

        self.iface.addPluginToMenu(self.PLUGIN_NAME, self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        self.iface.removePluginMenu(self.PLUGIN_NAME, self.action)
        self.iface.removeToolBarIcon(self.action)
        if self.dock is not None:
            self.iface.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None

    def _toggle_dock(self, checked):
        if checked:
            self._open_dock()
        else:
            self._close_dock()

    def _open_dock(self):
        if self.dock is None:
            self.dock = HRIDockWidget(self.iface)
            self.iface.addDockWidget(Qt.RightDockWidgetArea, self.dock)
            self.dock.visibilityChanged.connect(self._on_dock_visibility)
        self.dock.show()

    def _close_dock(self):
        if self.dock is not None:
            self.dock.hide()

    def _on_dock_visibility(self, visible):
        if self.action is not None:
            self.action.setChecked(visible)
```

```python
# __init__.py
def classFactory(iface):
    from .bakkarwala_uhi_scout import BakkarwalaUHIScout
    return BakkarwalaUHIScout(iface)
```

### 6.5 `metadata.txt` — ✅ COMPLETE, copy as-is

```ini
[general]
name=Bakkarwala UHI Scout
qgisMinimumVersion=3.16
description=IPCC AR6 Urban Heat Risk mapping and ENVI-met domain exporter for the Bakkarwala region, Delhi
version=2.0.0
author=Your Name
email=your@email.com
about=Computes Hazard, Exposure, Vulnerability and Mitigation sub-indices using the IPCC AR6
    risk framework, renders six switchable risk maps with interactive weight sliders, ranks
    intervention priority sites, and exports ENVI-met-ready domain shapefiles.
tracker=https://github.com/yourname/bakkarwala-uhi-scout/issues
repository=https://github.com/yourname/bakkarwala-uhi-scout
tags=urban heat island, IPCC, ENVI-met, microclimate, remote sensing, Delhi, Bakkarwala
homepage=https://github.com/yourname/bakkarwala-uhi-scout
category=Plugins
icon=icons/icon.png
experimental=False
deprecated=False
```

---

### 6.6 `hri_dock.py` — ⚠️ TO BUILD — Full UI Specification

This is the most important file to get right — **build it complete in one pass, do not leave it partially wired.**

**Class:** `HRIDockWidget(QDockWidget)`

**Required widgets, top to bottom:**

| # | Widget | Behaviour |
|---|---|---|
| 1 | Title banner (`QLabel`) | Static, plugin name + tagline |
| 2 | `QGroupBox` "Dataset" | `QComboBox` (already-loaded layers) + `QPushButton` "Load GeoPackage…" (`QFileDialog`, `.gpkg` only) + `QLabel` validation status |
| 3 | `QGroupBox` "IPCC Component Weights" | 3× `QSlider` (Hazard, Exposure, Vulnerability) — `valueChanged` triggers live recompute |
| 4 | `QGroupBox` "Hazard Sub-Weights" (collapsible) | 4× `QSlider`: LST, NDBI, Albedo, Nighttime Light |
| 5 | `QGroupBox` "Exposure Sub-Weights" (collapsible) | 4× `QSlider`: Population, Road, Building Density, Floor Area |
| 6 | `QGroupBox` "Vulnerability Sub-Weights" (collapsible) | 4× `QSlider`: Green Deficit, Water Deficit, Impervious, SVF |
| 7 | `QGroupBox` "Mitigation Weights" (collapsible) | 4× `QSlider`: Green Cover, Water Cover, Delta-NDVI, NDVI |
| 8 | `QPushButton` "▶ Compute" | Runs `HRIWorker` (QThread) → `compute_ipcc_indices()` |
| 9 | `QProgressBar` (indeterminate) | Visible only while worker runs |
| 10 | `QComboBox` "Active Map Layer" | Options: Hazard / Exposure / Vulnerability / Mitigation / HRI / IPS → calls `apply_symbology(layer, field)` — **no recompute needed, just re-render** |
| 11 | `QGroupBox` "Results Summary" | Min / Mean / Max labels + severity badge for the **currently selected** field in #10 |
| 12 | `QTableWidget` "Top-10 Hotspots" | Sorted by `IPS` descending. Columns: `row_id`, `LST`, `population_density`, `HRI`, `IPS`. Row click → `iface.mapCanvas().zoomToFeatureIds([id])` |
| 13 | `QPushButton` "📤 Export ENVI-met Domain" | Calls `envimet_exporter.export_domain()` (Section 6.7) — disabled until first compute |
| 14 | `QPushButton` "📄 Save PDF Report" | Calls `report_generator.generate_report()` (Section 6.8) — disabled until first compute |

**Key implementation rules:**

- Use a background `QThread` (`HRIWorker`) for `compute_ipcc_indices()` so the UI never freezes — even on 1,278 rows this matters for responsiveness.
- All sliders auto-normalise: display the *normalised* value next to each slider, not the raw 0–100 slider position.
- Writing results back to the layer: add the 6 `OUTPUT_FIELDS` via `QgsField` if they don't exist, then `layer.startEditing()` → `changeAttributeValue()` per feature → `layer.commitChanges()`.
- The `QComboBox` for map layer (#10) should default to `IPS` on first load — that's the most actionable layer for a planner.
- **Test this file by itself**: install the plugin, open the dock, confirm zero import errors, before moving to Day 3.

---

### 6.7 `envimet_exporter.py` — ⚠️ TO BUILD — Material Classification Spec

**Function signature:**

```python
def export_envimet_domain(
    layer: QgsVectorLayer,
    output_path: str,
    top_n_priority: int = 20,
) -> dict:
    """
    Returns:
        {
            "shapefile_path": str,
            "bounding_box": QgsRectangle,
            "material_counts": dict,  # e.g. {"0100ST": 312, "0200ST": 540, ...}
        }
    """
```

**Material classification rules** (apply in this priority order, first match wins):

| Priority | Condition | ENVI-met ID | Material | Rationale |
|---|---|---|---|---|
| 1 | `water_cover_pct_100m > 4.0` | `WA` | Water body | Evaporative cooling surface |
| 2 | `green_cover_pct_100m > 10.0` | `XX` | Medium grass/shrub | Significant vegetation fraction |
| 3 | `impervious_fraction > 0.60` | `0300ST` | Dense sealed pavement | Heavily sealed surface |
| 4 | `albedo > 0.167` | `0100ST` | Light concrete roof | High reflectivity |
| 5 | `albedo <= 0.167 AND NDBI > 0.03` | `0200ST` | Dark asphalt pavement | Low reflectivity + built signal |
| 6 (default) | none of the above | `0100ST` | Light concrete roof | Safe default |

**Building geometry attributes to include in the exported shapefile:**

- `height_m` ← from `height_total_m` (GEE-derived, already in .gpkg)
- `floors` ← from `building_floors` (already in .gpkg)
- `material_id` ← from classification table above
- `IPS` ← carried over, so the simulation domain retains its priority context

**Bounding box logic:** take the top `top_n_priority` features ranked by `IPS`, compute their combined extent (`QgsGeometry.unaryUnion().boundingBox()`), then buffer by ~50m to give ENVI-met simulation margin. Return this as the recommended simulation domain.

**Export mechanism:** `QgsVectorFileWriter.writeAsVectorFormat()` (or `QgsVectorFileWriter.create()` for QGIS 3.20+), driver `"ESRI Shapefile"`.

---

### 6.8 `report_generator.py` — ⚠️ TO BUILD — PDF Report Spec

**Function signature:**

```python
def generate_report(
    layer: QgsVectorLayer,
    hotspots: list[dict],
    output_path: str,
    envimet_bbox: QgsRectangle = None,
) -> str:
    """Returns the path to the generated PDF."""
```

**Report contents, in order:**

1. **Title block** — plugin name, region, generation date
2. **Six map images** — for each field in `OUTPUT_FIELDS`, call `apply_symbology(layer, field)`, render the map canvas (`iface.mapCanvas().saveAsImage()` to a temp PNG), embed in report, 2-column grid layout
3. **Top-10 hotspot table** — same data as the dock table
4. **Dataset statistics** — row count, min/mean/max for each of the 6 indices
5. **IPCC methodology note** — one paragraph citing the AR6 framework (for academic citation — reuse the explanation in Section 2 of this document)
6. **Recommended ENVI-met domain** — bounding box coordinates, if `envimet_bbox` provided

**Implementation approach:** Build an HTML string with embedded `<img>` tags (base64-encode the saved PNGs), load into a `QTextDocument`, print via `QPrinter` set to PDF output format. This avoids extra dependencies (no `reportlab` or `weasyprint` needed — everything is native PyQt5/PyQGIS).

---

## 7. Day-by-Day Build Plan

| Day | Task | Files Touched | Acceptance Criteria |
|---|---|---|---|
| **0** | ~~GEE height calc + dataset prep~~ | ~~(external)~~ | ✅ **DONE** — `bakkarwala.gpkg` is ready |
| **1** | IPCC engine | `hri_calculator.py` | `python3 -c "from hri_calculator import compute_ipcc_indices"` runs standalone, no QGIS needed; test with synthetic rows produces sane 0–1 scores |
| **2** | Plugin skeleton + dock UI | `metadata.txt`, `__init__.py`, `bakkarwala_uhi_scout.py`, `layer_loader.py`, `hri_dock.py` | Plugin installs in real QGIS, dock opens, **zero import errors** — verify by checking the QGIS Python console log after toggling the plugin on |
| **3** | Wire engine → UI → symbology | `hri_dock.py`, `symbology.py` | Load `bakkarwala.gpkg`, drag sliders, map and hotspot table update live, no crashes, tested on full 1,278 rows |
| **4** | ENVI-met exporter | `envimet_exporter.py` | Exported `.shp` opens in QGIS, `material_id` values match classification table, bounding box covers top-priority cluster |
| **5** | PDF report | `report_generator.py` | Generated PDF opens correctly, all 6 maps legible, table data matches dock |
| **6** | Integration testing | all files | Zero-weight slider edge case handled; missing-field edge case shows clear error; re-run `py_compile` on every file as final gate |
| **7** | Polish + packaging | `README.md`, icon, final ZIP | Fresh install on a clean QGIS profile works end-to-end with no manual fixes |

---

## 8. Dependencies & Installation

| Requirement | Notes |
|---|---|
| QGIS ≥ 3.16 | Desktop GIS host |
| PyQt5 | Bundled with QGIS — no separate install needed |
| `bakkarwala.gpkg` | ✅ Already available — place it anywhere accessible on disk |
| **No geopandas/pyarrow inside QGIS** | Dataset is already a GeoPackage — no conversion step needed inside the plugin |

---

## 9. 🔌 How to Install the Plugin in QGIS (Easy Method)

There are two ways to install. **Method A (ZIP install)** is the easiest.

---

### Method A — Install from ZIP (Recommended, No Terminal Needed)

**Step 1: Zip the plugin folder**

Make sure your folder is named exactly `bakkarwala_uhi_scout` (underscores, no spaces). Zip it:

```
bakkarwala_uhi_scout/
├── __init__.py
├── metadata.txt
├── bakkarwala_uhi_scout.py
├── hri_calculator.py
├── symbology.py
├── layer_loader.py
├── hri_dock.py
├── envimet_exporter.py
├── report_generator.py
└── icons/icon.png
```

> The ZIP must contain the folder *inside* it, not just the files at the root. So the structure inside the ZIP is `bakkarwala_uhi_scout/__init__.py`, etc.

**Step 2: Open QGIS → Plugins → Manage and Install Plugins**

**Step 3: Click "Install from ZIP"** (tab on the left sidebar)

**Step 4: Browse to your ZIP file → click "Install Plugin"**

**Step 5: Go to the "Installed" tab → tick "Bakkarwala UHI Scout" to enable it**

**Step 6: A toolbar icon and a Plugins menu entry appear** — click either to open the dock panel.

---

### Method B — Manual Copy (For Active Development)

Copy the `bakkarwala_uhi_scout/` folder directly to the QGIS plugins directory for your OS:

| OS | Path |
|---|---|
| **Windows** | `C:\Users\<YourName>\AppData\Roaming\QGIS\QGIS3\profiles\default\python\plugins\` |
| **Linux** | `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/` |
| **macOS** | `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/` |

Then in QGIS: **Plugins → Manage and Install Plugins → Installed → enable "Bakkarwala UHI Scout"**

> **Tip for active development:** Use Method B and use QGIS's built-in Plugin Reloader (install it from the Plugin Manager). After editing any `.py` file, press the reload button instead of restarting QGIS — saves ~30 seconds per iteration.

---

### Enabling Plugin Reloader (Strongly Recommended During Development)

1. **Plugins → Manage and Install Plugins → search "Plugin Reloader" → Install**
2. A reload button (🔄) appears in the toolbar
3. First time: right-click the reload button → Configure → select "Bakkarwala UHI Scout"
4. After any code change: click 🔄 to reload — no QGIS restart needed

---

### Loading `bakkarwala.gpkg` via the Plugin

Once the dock is open:

1. In the **Dataset** group box at the top of the dock, click **"Load GeoPackage…"**
2. Navigate to wherever `bakkarwala.gpkg` is saved on your disk
3. The validation label turns green: `✓ 1278 features loaded, all required fields present`
4. Click **▶ Compute** to run the IPCC index calculation
5. The map updates, the hotspot table populates, and the Export/PDF buttons enable

---

### Verifying the Install — Quick Sanity Check

Open the QGIS Python Console (`Plugins → Python Console`) immediately after enabling the plugin. You should see **no red error lines** relating to `bakkarwala_uhi_scout`. If you see `ImportError` or `ModuleNotFoundError`, check:

- The folder name is exactly `bakkarwala_uhi_scout` (no spaces, no capital letters)
- `__init__.py` exists and contains `classFactory`
- `metadata.txt` exists with a `[general]` section and valid `name=` and `qgisMinimumVersion=` entries

---

## 10. Known Pitfalls (already discovered — avoid repeating)

- **Do not split the codebase into v1/v2 folders mid-build.** A previous attempt left `bakkarwala_uhi_scout.py` importing `from .hvi_dock import HVIDockWidget` while only `hri_calculator.py` (the new IPCC engine) existed in the same folder — the plugin failed to load entirely. Build the dock panel (`hri_dock.py`) in the *same pass* as any change to the calculator module's public interface.
- **Do not rely on geopandas inside QGIS's bundled Python.** It is not included by default. This is now a non-issue since `bakkarwala.gpkg` is already prepared.
- **`metadata.txt` references `icons/icon.png`** — QGIS will still load without it (blank toolbar icon), but include a real PNG before final submission for polish.
- **Run `python3 -m py_compile *.py` after every day** — this catches syntax errors immediately, though note it does *not* catch cross-module import errors (e.g. the v1/v2 mismatch above) — for that, actually open the plugin in QGIS and check the Python console log.
- **ZIP install pitfall:** if the ZIP installs but nothing appears under Installed, the folder inside the ZIP is probably named wrong (e.g. `bakkarwala_uhi_scout-main/` from a GitHub download). Rename it to `bakkarwala_uhi_scout` before zipping.
- **AppData is hidden on Windows** — in File Explorer, enable "Show hidden items" (View → Hidden items) to navigate to `AppData\Roaming\QGIS\...`.

---

## 11. Final Deliverables Checklist

- [x] `bakkarwala.gpkg` with corrected `building_floors` from GEE ✅ **ALREADY DONE**
- [ ] Fully working plugin folder, installs cleanly, zero import errors
- [ ] All 6 IPCC layers switchable and correctly styled
- [ ] Top-10 hotspot table with working zoom-to-feature
- [ ] ENVI-met domain shapefile exports correctly with material classification
- [ ] PDF report generates with all 6 maps + table + methodology note
- [ ] README with install instructions
- [ ] Final ZIP tested on a clean QGIS profile (use Method A from Section 9)
