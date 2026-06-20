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
    result = []
    for feat in layer.getFeatures():
        d = {field: feat[field] for field in fields}
        geom = feat.geometry()
        if not geom.isNull():
            centroid = geom.centroid().asPoint()
            d["__lat__"] = centroid.y()
            d["__lon__"] = centroid.x()
        else:
            d["__lat__"] = 0.0
            d["__lon__"] = 0.0
        result.append(d)
    return result
