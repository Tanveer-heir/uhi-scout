"""
report_generator.py
-------------------
Generates a PDF report with six IPCC risk maps, top-10 hotspot table,
dataset statistics, IPCC methodology note, and ENVI-met domain info.
Uses native PyQt5/PyQGIS — no external dependencies.
"""

from __future__ import annotations
from typing import List, Dict, Optional
import os
import base64
import tempfile
import datetime

from qgis.PyQt.QtCore import QSizeF, QMarginsF, Qt
from qgis.PyQt.QtGui import QPageLayout, QPageSize, QTextDocument, QFont
from qgis.PyQt.QtPrintSupport import QPrinter
from qgis.core import QgsVectorLayer, QgsRectangle
from qgis.utils import iface

from .hri_calculator import (
    OUTPUT_FIELDS, FIELD_HAZARD, FIELD_EXPOSURE, FIELD_VULNERABILITY,
    FIELD_MITIGATION, FIELD_HRI, FIELD_PRIORITY,
    COL_LST, COL_POPULATION,
)
from .symbology import apply_symbology


# ─────────────────────────────────────────────────────────────
# Field display labels for the report
# ─────────────────────────────────────────────────────────────

_FIELD_LABELS = {
    FIELD_HAZARD:        "Hazard (H)",
    FIELD_EXPOSURE:      "Exposure (E)",
    FIELD_VULNERABILITY: "Vulnerability (V)",
    FIELD_MITIGATION:    "Mitigation Potential (MPI)",
    FIELD_HRI:           "Heat Risk Index (HRI)",
    FIELD_PRIORITY:      "Intervention Priority Score (IPS)",
}



def _compute_field_stats(layer: QgsVectorLayer, field_name: str) -> Dict[str, float]:
    """Compute min, mean, max for a numeric field across all features."""
    values = []
    for feat in layer.getFeatures():
        val = feat[field_name]
        try:
            v = float(val) if val is not None else None
        except (TypeError, ValueError):
            v = None
        if v is not None:
            values.append(v)

    if not values:
        return {"min": 0.0, "mean": 0.0, "max": 0.0}

    return {
        "min": min(values),
        "mean": sum(values) / len(values),
        "max": max(values),
    }


def generate_report(
    layer: QgsVectorLayer,
    hotspots: List[Dict],
    output_path: str,
    envimet_bbox: QgsRectangle = None,
) -> str:
    """
    Generate a PDF report with maps, statistics, and hotspot data.
    Returns the path to the generated PDF.
    """
    if not layer or not layer.isValid():
        raise ValueError("Invalid layer provided")

    tmp_dir = tempfile.mkdtemp(prefix="uhi_report_")

    # ─── Build HTML ───
    html_parts = []

    # 1. Title block
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    html_parts.append(f"""
    <div style="text-align: center; margin-bottom: 20px;">
        <h1 style="color: #d32f2f; margin-bottom: 4px;">🌡️ UHI Scout Report</h1>
        <h3 style="color: #555;">IPCC AR6 Urban Heat Risk Assessment</h3>
        <p><b>Region:</b> {layer.name()} &nbsp;|&nbsp; <b>Generated:</b> {now}</p>
        <hr style="border: 1px solid #ccc;">
    </div>
    """)



    # 3. Top-10 hotspot table
    html_parts.append('<h2 style="color: #1565c0;">Top-10 Priority Hotspots</h2>')
    html_parts.append("""
    <table border="1" cellpadding="6" cellspacing="0"
           style="border-collapse: collapse; width: 100%; font-size: 10pt;">
    <tr style="background-color: #d32f2f; color: white;">
        <th>Row ID</th>
        <th>Lat/Lon</th>
        <th>LST (°C)</th>
        <th>Pop. Density</th>
        <th>HRI</th>
        <th>IPS</th>
        <th>Suggested Intervention</th>
    </tr>
    """)
    for hs in hotspots:
        row_id = hs.get("row_id", "—")
        lat = hs.get("__lat__", 0.0)
        lon = hs.get("__lon__", 0.0)
        lst = hs.get(COL_LST, 0)
        pop = hs.get(COL_POPULATION, 0)
        hri = hs.get(FIELD_HRI, 0)
        ips = hs.get(FIELD_PRIORITY, 0)
        rec = hs.get("recommendation", "—")

        # Colour-code IPS
        if ips >= 0.8:
            bg = "#ffcdd2"
        elif ips >= 0.6:
            bg = "#ffe0b2"
        elif ips >= 0.4:
            bg = "#fff9c4"
        else:
            bg = "#c8e6c9"

        html_parts.append(f"""
        <tr style="background-color: {bg}; text-align: center;">
            <td>{row_id}</td>
            <td style="font-size: 8.5pt;">{lat:.5f},<br>{lon:.5f}</td>
            <td>{lst:.3f}</td>
            <td>{pop:.1f}</td>
            <td>{hri:.4f}</td>
            <td>{ips:.4f}</td>
            <td style="font-size: 8.5pt;">{rec}</td>
        </tr>
        """)
    html_parts.append("</table>")

    # 4. Dataset statistics
    html_parts.append('<h2 style="color: #1565c0;">Dataset Statistics</h2>')
    html_parts.append(f"<p><b>Total features:</b> {layer.featureCount()}</p>")
    html_parts.append("""
    <table border="1" cellpadding="6" cellspacing="0"
           style="border-collapse: collapse; width: 100%; font-size: 10pt;">
    <tr style="background-color: #1565c0; color: white;">
        <th>Index</th><th>Min</th><th>Mean</th><th>Max</th>
    </tr>
    """)
    for field in OUTPUT_FIELDS:
        label = _FIELD_LABELS.get(field, field)
        stats = _compute_field_stats(layer, field)
        html_parts.append(f"""
        <tr>
            <td><b>{label}</b></td>
            <td>{stats['min']:.4f}</td>
            <td>{stats['mean']:.4f}</td>
            <td>{stats['max']:.4f}</td>
        </tr>
        """)
    html_parts.append("</table>")

    # 5. IPCC methodology note
    html_parts.append("""
    <h2 style="color: #1565c0;">Methodology</h2>
    <p style="text-align: justify; font-size: 10pt;">
    This analysis is grounded in the <b>IPCC Sixth Assessment Report (AR6)</b> climate risk
    framework, which defines risk as a function of <em>Hazard</em>, <em>Exposure</em>, and
    <em>Vulnerability</em>. The plugin extends this framework with a <b>Mitigation Potential
    Index (MPI)</b> representing existing cooling assets (vegetation, water bodies, greening
    trends), and derives an <b>Intervention Priority Score (IPS)</b> that identifies where
    the combination of high risk and low existing mitigation creates the greatest need for
    planning action.</p>
    <p style="text-align: justify; font-size: 10pt;">
    All input variables are min-max normalised to [0, 1] before weighting. Inverted variables
    (albedo, SVF proxy) are computed as 1 − normalised value, since low values indicate higher
    risk. The composite indices are calculated as:</p>
    <p style="font-family: monospace; margin-left: 20px;">
    HRI = w<sub>H</sub> · H + w<sub>E</sub> · E + w<sub>V</sub> · V<br>
    IPS = normalise( HRI × (1 − MPI) )
    </p>
    <p style="text-align: justify; font-size: 10pt;">
    Data sources include Landsat-derived Land Surface Temperature (LST), NDBI, NDVI, albedo,
    VIIRS nighttime light, and Google Earth Engine-derived building heights. The study area
    covers 1,278 grid cells in the Bakkarwala region of Delhi, India.</p>
    """)

    # 6. Intervention Guidelines note
    html_parts.append("""
    <h2 style="color: #1565c0;">Intervention Guidelines</h2>
    <p style="text-align: justify; font-size: 10pt;">
    The <b>Suggested Intervention</b> column in the Top-10 Hotspots table uses automated rule-based thresholds to prescribe mitigation strategies for specific vulnerabilities:
    <ul style="font-size: 10pt;">
        <li style="margin-bottom: 6px;"><b>🌲 Green Infra:</b> Recommended for locations with severe vegetation deficit (Local green cover &lt; 15%). These areas urgently need urban forestry, pocket parks, or vertical greening.</li>
        <li style="margin-bottom: 6px;"><b>💧 Blue Infra:</b> Recommended for locations with critical water deficit (Local water cover &lt; 5%). These areas benefit from permeable pavements, bioswales, or water retention ponds.</li>
        <li style="margin-bottom: 6px;"><b>☀️ Cool Roofs:</b> Recommended for surfaces that absorb excessive heat (Albedo &lt; 0.16). High-albedo materials, reflective paints, or cool pavements should be applied to reduce thermal load.</li>
        <li style="margin-bottom: 6px;"><b>🏢 General Shading:</b> Recommended as a baseline mitigation strategy (e.g. artificial shades, pavilions) if none of the specific extreme thresholds above are triggered.</li>
    </ul>
    </p>
    """)

    # 7. ENVI-met domain (if provided)
    if envimet_bbox is not None:
        html_parts.append("""
        <h2 style="color: #1565c0;">Recommended ENVI-met Simulation Domain</h2>
        """)
        html_parts.append(f"""
        <table border="1" cellpadding="6" cellspacing="0"
               style="border-collapse: collapse; font-size: 10pt;">
        <tr><td><b>Min X (Lon)</b></td><td>{envimet_bbox.xMinimum():.6f}</td></tr>
        <tr><td><b>Min Y (Lat)</b></td><td>{envimet_bbox.yMinimum():.6f}</td></tr>
        <tr><td><b>Max X (Lon)</b></td><td>{envimet_bbox.xMaximum():.6f}</td></tr>
        <tr><td><b>Max Y (Lat)</b></td><td>{envimet_bbox.yMaximum():.6f}</td></tr>
        </table>
        <p style="font-size: 9pt; color: #777;">
        Bounding box includes a ~50 m buffer around the top-priority cluster.
        </p>
        """)

    # Footer
    html_parts.append("""
    <hr style="border: 1px solid #ccc; margin-top: 20px;">
    <p style="text-align: center; color: #999; font-size: 9pt;">
    Generated by UHI Scout — QGIS Plugin v2.0.0
    </p>
    """)

    full_html = "\n".join(html_parts)

    # ─── Render to PDF via QPrinter ───
    doc = QTextDocument()
    doc.setDefaultFont(QFont("Arial", 10))
    doc.setHtml(full_html)

    printer = QPrinter(QPrinter.PrinterMode.ScreenResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(output_path)

    page_layout = QPageLayout(
        QPageSize(QPageSize.PageSizeId.A4),
        QPageLayout.Orientation.Portrait,
        QMarginsF(15, 15, 15, 15),
    )
    printer.setPageLayout(page_layout)

    if hasattr(QPrinter, "Unit"):
        # PyQt6
        rect_size = printer.pageRect(QPrinter.Unit.DevicePixel).size()
    else:
        # PyQt5
        rect_size = printer.pageRect().size()

    doc.setPageSize(QSizeF(rect_size))
    if hasattr(doc, "print_"):
        doc.print_(printer)
    else:
        doc.print(printer)

    return output_path
