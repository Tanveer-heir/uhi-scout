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
        row["__lat__"] = features[i].get("__lat__", 0.0)
        row["__lon__"] = features[i].get("__lon__", 0.0)
        
        # Rule-based recommendations
        recs = []
        if _safe_float(features[i].get(COL_GREEN_100)) < 15.0:
            recs.append("🌲 Green Infra")
        if _safe_float(features[i].get(COL_WATER_100)) < 5.0:
            recs.append("💧 Blue Infra")
        if _safe_float(features[i].get(COL_ALBEDO)) < 0.16:
            recs.append("☀️ Cool Roofs")
        if not recs:
            recs.append("🏢 General Shading")
            
        row["recommendation"] = " | ".join(recs)
        
        result.append(row)
    return result
