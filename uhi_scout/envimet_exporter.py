"""
envimet_exporter.py
-------------------
ENVI-met material classification and shapefile domain export.
Classifies grid cells by surface material based on remote sensing attributes,
then exports the top-priority area as an ENVI-met-ready shapefile.
"""

from __future__ import annotations
from typing import Dict, Optional
import os

from qgis.core import (
    QgsVectorLayer, QgsVectorFileWriter, QgsField, QgsFeature,
    QgsGeometry, QgsFields, QgsWkbTypes, QgsCoordinateReferenceSystem,
    QgsCoordinateTransformContext,
)

try:
    from qgis.PyQt.QtCore import QVariant
except ImportError:
    try:
        from PyQt6.QtCore import QVariant
    except ImportError:
        from PyQt5.QtCore import QVariant

from .hri_calculator import FIELD_PRIORITY, _safe_float


# ─────────────────────────────────────────────────────────────
# Material classification rules (first match wins)
# ─────────────────────────────────────────────────────────────

def _classify_material(feat) -> str:
    """Apply ENVI-met material classification rules in priority order."""
    water_100 = _safe_float(feat["water_cover_pct_100m"])
    green_100 = _safe_float(feat["green_cover_pct_100m"])
    impervious = _safe_float(feat["impervious_fraction"])
    albedo = _safe_float(feat["albedo"])
    ndbi = _safe_float(feat["NDBI"])

    # Priority 1: Water body
    if water_100 > 4.0:
        return "WA"

    # Priority 2: Significant vegetation
    if green_100 > 10.0:
        return "XX"

    # Priority 3: Dense sealed pavement
    if impervious > 0.60:
        return "0300ST"

    # Priority 4: High reflectivity — light concrete
    if albedo > 0.167:
        return "0100ST"

    # Priority 5: Low reflectivity + built signal — dark asphalt
    if albedo <= 0.167 and ndbi > 0.03:
        return "0200ST"

    # Priority 6: Default — light concrete
    return "0100ST"


# Buffer distance in degrees (~50m at Delhi latitude ~28.7°N)
# 1 degree latitude ≈ 111,320 m  → 50m ≈ 0.000449°
_BUFFER_DEG = 0.000449


def export_envimet_domain(
    layer: QgsVectorLayer,
    output_path: str,
    top_n_priority: int = 20,
) -> dict:
    """
    Export the top-priority area as an ENVI-met-ready shapefile.

    Returns:
        {
            "shapefile_path": str,
            "bounding_box": QgsRectangle,
            "material_counts": dict,
        }
    """
    if not layer or not layer.isValid():
        raise ValueError("Invalid layer provided")

    # Collect all features with IPS values
    features_with_ips = []
    for feat in layer.getFeatures():
        ips_val = _safe_float(feat[FIELD_PRIORITY]) if FIELD_PRIORITY in [f.name() for f in layer.fields()] else 0.0
        features_with_ips.append((ips_val, feat))

    # Sort by IPS descending, take top N
    features_with_ips.sort(key=lambda x: x[0], reverse=True)
    top_features = features_with_ips[:top_n_priority]

    if not top_features:
        raise ValueError("No features found with IPS values. Run compute first.")

    # Compute bounding box of top features with buffer
    geometries = [f.geometry() for _, f in top_features]
    combined = QgsGeometry.unaryUnion(geometries)
    bbox = combined.boundingBox()
    bbox.grow(_BUFFER_DEG)  # ~50m buffer

    # Build output fields
    out_fields = QgsFields()
    out_fields.append(QgsField("height_m", QVariant.Double))
    out_fields.append(QgsField("floors", QVariant.Int))
    out_fields.append(QgsField("material_id", QVariant.String))
    out_fields.append(QgsField("IPS", QVariant.Double))

    # Create shapefile writer
    crs = layer.crs()
    transform_context = QgsCoordinateTransformContext()

    save_options = QgsVectorFileWriter.SaveVectorOptions()
    save_options.driverName = "ESRI Shapefile"
    save_options.fileEncoding = "UTF-8"

    writer = QgsVectorFileWriter.create(
        output_path,
        out_fields,
        QgsWkbTypes.Type.Polygon,
        crs,
        transform_context,
        save_options,
    )

    if writer.hasError() != QgsVectorFileWriter.WriterError.NoError:
        raise RuntimeError(f"Failed to create shapefile: {writer.errorMessage()}")

    material_counts: Dict[str, int] = {}

    # Write features that fall within the bounding box domain
    for feat in layer.getFeatures():
        geom = feat.geometry()
        if geom.isNull() or not bbox.intersects(geom.boundingBox()):
            continue

        material_id = _classify_material(feat)
        material_counts[material_id] = material_counts.get(material_id, 0) + 1

        out_feat = QgsFeature(out_fields)
        out_feat.setGeometry(geom)

        # Extract height from the dataset
        height_total = _safe_float(feat["height_total_m"]) if "height_total_m" in [f.name() for f in layer.fields()] else 0.0
        floors = 0
        if "building_floors" in [f.name() for f in layer.fields()]:
            floors_val = feat["building_floors"]
            try:
                floors = int(floors_val) if floors_val is not None else 0
            except (TypeError, ValueError):
                floors = 0

        ips_val = _safe_float(feat[FIELD_PRIORITY]) if FIELD_PRIORITY in [f.name() for f in layer.fields()] else 0.0

        out_feat.setAttributes([
            float(height_total),
            floors,
            material_id,
            float(ips_val),
        ])
        writer.addFeature(out_feat)

    del writer  # Flush and close

    return {
        "shapefile_path": output_path,
        "bounding_box": bbox,
        "material_counts": material_counts,
    }
