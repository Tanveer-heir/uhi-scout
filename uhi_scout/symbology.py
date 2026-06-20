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
