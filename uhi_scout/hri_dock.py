"""
hri_dock.py
-----------
Interactive dock panel for the UHI Scout plugin.
Contains weight sliders, compute button, results summary,
top-10 hotspot table, and export buttons.
"""

from __future__ import annotations
from typing import Optional, List, Dict

from qgis.PyQt.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QGroupBox, QComboBox, QPushButton, QSlider, QProgressBar,
    QTableWidget, QTableWidgetItem, QFileDialog, QScrollArea,
    QSizePolicy, QHeaderView, QMessageBox,
)
from qgis.PyQt.QtCore import Qt, QThread, pyqtSignal
from qgis.PyQt.QtGui import QFont, QColor
from qgis.core import QgsProject, QgsVectorLayer, QgsField

try:
    from qgis.PyQt.QtCore import QVariant
except ImportError:
    try:
        from PyQt6.QtCore import QVariant
    except ImportError:
        from PyQt5.QtCore import QVariant

from .hri_calculator import (
    compute_ipcc_indices, top_hotspots, classify_score,
    IPCCWeights, ComponentWeights, HazardWeights, ExposureWeights,
    VulnerabilityWeights, MitigationWeights,
    OUTPUT_FIELDS, REQUIRED_FIELDS,
    FIELD_HAZARD, FIELD_EXPOSURE, FIELD_VULNERABILITY,
    FIELD_MITIGATION, FIELD_HRI, FIELD_PRIORITY,
    SEVERITY_BREAKS, MITIGATION_BREAKS,
    COL_LST, COL_POPULATION,
)
from .layer_loader import load_layer, extract_feature_dicts
from .symbology import apply_symbology


# ─────────────────────────────────────────────────────────────
# Background worker thread for compute
# ─────────────────────────────────────────────────────────────

class HRIWorker(QThread):
    """Runs compute_ipcc_indices off the UI thread."""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, features: List[Dict], weights: IPCCWeights, parent=None):
        super().__init__(parent)
        self.features = features
        self.weights = weights

    def run(self):
        try:
            result = compute_ipcc_indices(self.features, self.weights)
            self.finished.emit(result)
        except Exception as exc:
            self.error.emit(str(exc))


# ─────────────────────────────────────────────────────────────
# Field display names
# ─────────────────────────────────────────────────────────────

_FIELD_LABELS = {
    FIELD_HAZARD:        "Hazard (H)",
    FIELD_EXPOSURE:      "Exposure (E)",
    FIELD_VULNERABILITY: "Vulnerability (V)",
    FIELD_MITIGATION:    "Mitigation (MPI)",
    FIELD_HRI:           "Heat Risk Index (HRI)",
    FIELD_PRIORITY:      "Intervention Priority (IPS)",
}


# ─────────────────────────────────────────────────────────────
# Main dock widget
# ─────────────────────────────────────────────────────────────

class HRIDockWidget(QDockWidget):
    """Full interactive dock for UHI Scout."""

    def __init__(self, iface, parent=None):
        super().__init__("UHI Scout", parent)
        self.iface = iface
        self.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)

        # State
        self._layer: Optional[QgsVectorLayer] = None
        self._features: List[Dict] = []
        self._indices: Optional[Dict[str, List[float]]] = None
        self._feature_ids: List[int] = []
        self._worker: Optional[HRIWorker] = None

        # Build UI
        self._build_ui()

    # ═══════════════════════════════════════════════════════════
    # UI Construction
    # ═══════════════════════════════════════════════════════════

    def _build_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        self._main_layout = QVBoxLayout(container)
        self._main_layout.setSpacing(6)

        # 1. Title banner
        self._add_title_banner()

        # 2. Dataset group
        self._add_dataset_group()

        # 3. IPCC Component Weights
        self._add_component_weight_group()

        # 4–7. Sub-weight groups (collapsible)
        self._add_hazard_subweight_group()
        self._add_exposure_subweight_group()
        self._add_vulnerability_subweight_group()
        self._add_mitigation_subweight_group()

        # 8. Compute button
        self._btn_compute = QPushButton("▶ Compute")
        self._btn_compute.setStyleSheet(
            "QPushButton { background-color: #2e7d32; color: white; "
            "font-weight: bold; padding: 8px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #388e3c; }"
            "QPushButton:disabled { background-color: #9e9e9e; }"
        )
        self._btn_compute.clicked.connect(self._on_compute)
        self._main_layout.addWidget(self._btn_compute)

        # 9. Progress bar
        self._progress = QProgressBar()
        self._progress.setRange(0, 0)  # indeterminate
        self._progress.setVisible(False)
        self._progress.setTextVisible(False)
        self._main_layout.addWidget(self._progress)

        # 10. Active Map Layer combo
        self._add_map_layer_combo()

        # 11. Results Summary
        self._add_results_summary()

        # 12. Top-10 Hotspots table
        self._add_hotspot_table()

        # 13. Export ENVI-met button
        self._btn_envimet = QPushButton("📤 Export ENVI-met Domain")
        self._btn_envimet.setEnabled(False)
        self._btn_envimet.clicked.connect(self._on_export_envimet)
        self._main_layout.addWidget(self._btn_envimet)

        # 14. PDF Report button
        self._btn_pdf = QPushButton("📄 Save PDF Report")
        self._btn_pdf.setEnabled(False)
        self._btn_pdf.clicked.connect(self._on_export_pdf)
        self._main_layout.addWidget(self._btn_pdf)

        # Spacer
        self._main_layout.addStretch()

        scroll.setWidget(container)
        self.setWidget(scroll)

    # ───── 1. Title banner ─────

    def _add_title_banner(self):
        title = QLabel("🌡️ UHI Scout")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._main_layout.addWidget(title)

        tagline = QLabel("IPCC AR6 Urban Heat Risk Mapping & ENVI-met Exporter")
        tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tagline.setStyleSheet("color: #666; font-style: italic; margin-bottom: 4px;")
        self._main_layout.addWidget(tagline)

    # ───── 2. Dataset group ─────

    def _add_dataset_group(self):
        grp = QGroupBox("Dataset")
        layout = QVBoxLayout()

        # Layer combo — already loaded layers
        self._cmb_layers = QComboBox()
        self._cmb_layers.setToolTip("Select an already-loaded vector layer")
        self._refresh_layer_combo()
        layout.addWidget(self._cmb_layers)

        # Load button
        btn_load = QPushButton("Load GeoPackage…")
        btn_load.clicked.connect(self._on_load_gpkg)
        layout.addWidget(btn_load)

        # Validation status
        self._lbl_status = QLabel("No dataset loaded")
        self._lbl_status.setWordWrap(True)
        layout.addWidget(self._lbl_status)

        grp.setLayout(layout)
        self._main_layout.addWidget(grp)

        # Connect layer combo change
        self._cmb_layers.currentIndexChanged.connect(self._on_layer_selected)

    def _refresh_layer_combo(self):
        self._cmb_layers.blockSignals(True)
        self._cmb_layers.clear()
        self._cmb_layers.addItem("— select layer —", None)
        for layer_id, layer in QgsProject.instance().mapLayers().items():
            if isinstance(layer, QgsVectorLayer) and layer.isValid():
                self._cmb_layers.addItem(layer.name(), layer_id)
        self._cmb_layers.blockSignals(False)

    # ───── 3. IPCC Component Weights ─────

    def _add_component_weight_group(self):
        grp = QGroupBox("IPCC Component Weights")
        layout = QVBoxLayout()

        self._sld_hazard_w, _ = self._make_slider_row(layout, "Hazard", 35)
        self._sld_exposure_w, _ = self._make_slider_row(layout, "Exposure", 30)
        self._sld_vulnerability_w, _ = self._make_slider_row(layout, "Vulnerability", 35)

        grp.setLayout(layout)
        self._main_layout.addWidget(grp)

    # ───── 4. Hazard Sub-Weights ─────

    def _add_hazard_subweight_group(self):
        grp = QGroupBox("Hazard Sub-Weights")
        grp.setCheckable(True)
        grp.setChecked(False)
        layout = QVBoxLayout()

        self._sld_lst, _ = self._make_slider_row(layout, "LST", 40)
        self._sld_ndbi, _ = self._make_slider_row(layout, "NDBI", 30)
        self._sld_albedo, _ = self._make_slider_row(layout, "Albedo", 15)
        self._sld_nightlight, _ = self._make_slider_row(layout, "Nighttime Light", 15)

        grp.setLayout(layout)
        self._main_layout.addWidget(grp)

    # ───── 5. Exposure Sub-Weights ─────

    def _add_exposure_subweight_group(self):
        grp = QGroupBox("Exposure Sub-Weights")
        grp.setCheckable(True)
        grp.setChecked(False)
        layout = QVBoxLayout()

        self._sld_population, _ = self._make_slider_row(layout, "Population", 45)
        self._sld_road, _ = self._make_slider_row(layout, "Road Density", 25)
        self._sld_bldg_density, _ = self._make_slider_row(layout, "Building Density", 20)
        self._sld_floor_area, _ = self._make_slider_row(layout, "Floor Area", 10)

        grp.setLayout(layout)
        self._main_layout.addWidget(grp)

    # ───── 6. Vulnerability Sub-Weights ─────

    def _add_vulnerability_subweight_group(self):
        grp = QGroupBox("Vulnerability Sub-Weights")
        grp.setCheckable(True)
        grp.setChecked(False)
        layout = QVBoxLayout()

        self._sld_green_def, _ = self._make_slider_row(layout, "Green Deficit", 30)
        self._sld_water_def, _ = self._make_slider_row(layout, "Water Deficit", 25)
        self._sld_impervious, _ = self._make_slider_row(layout, "Impervious", 25)
        self._sld_svf, _ = self._make_slider_row(layout, "SVF", 20)

        grp.setLayout(layout)
        self._main_layout.addWidget(grp)

    # ───── 7. Mitigation Weights ─────

    def _add_mitigation_subweight_group(self):
        grp = QGroupBox("Mitigation Weights")
        grp.setCheckable(True)
        grp.setChecked(False)
        layout = QVBoxLayout()

        self._sld_green_cover, _ = self._make_slider_row(layout, "Green Cover", 35)
        self._sld_water_cover, _ = self._make_slider_row(layout, "Water Cover", 25)
        self._sld_delta_ndvi, _ = self._make_slider_row(layout, "Delta-NDVI", 25)
        self._sld_ndvi, _ = self._make_slider_row(layout, "NDVI", 15)

        grp.setLayout(layout)
        self._main_layout.addWidget(grp)

    # ───── 10. Active Map Layer combo ─────

    def _add_map_layer_combo(self):
        grp = QGroupBox("Active Map Layer")
        layout = QVBoxLayout()

        self._cmb_field = QComboBox()
        for fld in OUTPUT_FIELDS:
            self._cmb_field.addItem(_FIELD_LABELS.get(fld, fld), fld)
        # Default to IPS (index 5)
        self._cmb_field.setCurrentIndex(len(OUTPUT_FIELDS) - 1)
        self._cmb_field.currentIndexChanged.connect(self._on_field_changed)
        layout.addWidget(self._cmb_field)

        grp.setLayout(layout)
        self._main_layout.addWidget(grp)

    # ───── 11. Results Summary ─────

    def _add_results_summary(self):
        grp = QGroupBox("Results Summary")
        layout = QVBoxLayout()

        self._lbl_min = QLabel("Min: —")
        self._lbl_mean = QLabel("Mean: —")
        self._lbl_max = QLabel("Max: —")
        self._lbl_severity = QLabel("Severity: —")
        self._lbl_severity.setStyleSheet("font-weight: bold; padding: 4px;")

        layout.addWidget(self._lbl_min)
        layout.addWidget(self._lbl_mean)
        layout.addWidget(self._lbl_max)
        layout.addWidget(self._lbl_severity)

        grp.setLayout(layout)
        self._results_group = grp
        self._main_layout.addWidget(grp)

    # ───── 12. Top-10 Hotspots table ─────

    def _add_hotspot_table(self):
        grp = QGroupBox("Top-10 Hotspots")
        layout = QVBoxLayout()

        self._table = QTableWidget()
        self._table.setColumnCount(5)
        self._table.setHorizontalHeaderLabels(["row_id", "LST", "Pop. Density", "HRI", "IPS"])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.cellClicked.connect(self._on_hotspot_clicked)
        layout.addWidget(self._table)

        grp.setLayout(layout)
        self._main_layout.addWidget(grp)

    # ═══════════════════════════════════════════════════════════
    # Slider helper
    # ═══════════════════════════════════════════════════════════

    def _make_slider_row(self, parent_layout, label_text: str, default: int):
        """Create a labelled slider row. Slider range 0–100, displays normalised weight."""
        row = QHBoxLayout()
        lbl_name = QLabel(label_text)
        lbl_name.setMinimumWidth(110)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(default)
        slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        slider.setTickInterval(10)

        lbl_val = QLabel(f"{default / 100:.2f}")
        lbl_val.setMinimumWidth(35)
        lbl_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        slider.valueChanged.connect(lambda v, lb=lbl_val: lb.setText(f"{v / 100:.2f}"))

        row.addWidget(lbl_name)
        row.addWidget(slider)
        row.addWidget(lbl_val)
        parent_layout.addLayout(row)

        return slider, lbl_val

    # ═══════════════════════════════════════════════════════════
    # Event handlers
    # ═══════════════════════════════════════════════════════════

    def _on_load_gpkg(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open GeoPackage", "", "GeoPackage (*.gpkg)"
        )
        if not path:
            return
        layer = load_layer(path)
        if layer is None:
            self._lbl_status.setText("❌ Failed to load layer")
            self._lbl_status.setStyleSheet("color: red;")
            return

        self._refresh_layer_combo()
        # Select the newly loaded layer
        for i in range(self._cmb_layers.count()):
            if self._cmb_layers.itemData(i) == layer.id():
                self._cmb_layers.setCurrentIndex(i)
                break

    def _on_layer_selected(self, index):
        layer_id = self._cmb_layers.itemData(index)
        if layer_id is None:
            self._layer = None
            self._features = []
            self._feature_ids = []
            self._lbl_status.setText("No dataset loaded")
            self._lbl_status.setStyleSheet("")
            return

        layer = QgsProject.instance().mapLayer(layer_id)
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            self._lbl_status.setText("❌ Invalid layer")
            self._lbl_status.setStyleSheet("color: red;")
            return

        self._layer = layer
        self._validate_layer()

    def _validate_layer(self):
        if self._layer is None:
            return

        field_names = [f.name() for f in self._layer.fields()]
        missing = [f for f in REQUIRED_FIELDS if f not in field_names]

        if missing:
            self._lbl_status.setText(
                f"❌ Missing fields: {', '.join(missing)}"
            )
            self._lbl_status.setStyleSheet("color: red;")
            self._features = []
            self._feature_ids = []
            return

        count = self._layer.featureCount()
        self._lbl_status.setText(
            f"✓ {count} features loaded, all required fields present"
        )
        self._lbl_status.setStyleSheet("color: green; font-weight: bold;")

        # Extract features and store feature IDs for zoom
        self._features = extract_feature_dicts(self._layer)
        self._feature_ids = [feat.id() for feat in self._layer.getFeatures()]

    def _build_weights(self) -> IPCCWeights:
        return IPCCWeights(
            components=ComponentWeights(
                hazard=self._sld_hazard_w.value() / 100.0,
                exposure=self._sld_exposure_w.value() / 100.0,
                vulnerability=self._sld_vulnerability_w.value() / 100.0,
            ),
            hazard=HazardWeights(
                lst=self._sld_lst.value() / 100.0,
                ndbi=self._sld_ndbi.value() / 100.0,
                albedo=self._sld_albedo.value() / 100.0,
                nightlight=self._sld_nightlight.value() / 100.0,
            ),
            exposure=ExposureWeights(
                population=self._sld_population.value() / 100.0,
                road=self._sld_road.value() / 100.0,
                bldg_density=self._sld_bldg_density.value() / 100.0,
                floor_area=self._sld_floor_area.value() / 100.0,
            ),
            vulnerability=VulnerabilityWeights(
                green_def=self._sld_green_def.value() / 100.0,
                water_def=self._sld_water_def.value() / 100.0,
                impervious=self._sld_impervious.value() / 100.0,
                svf=self._sld_svf.value() / 100.0,
            ),
            mitigation=MitigationWeights(
                green_cover=self._sld_green_cover.value() / 100.0,
                water_cover=self._sld_water_cover.value() / 100.0,
                delta_ndvi=self._sld_delta_ndvi.value() / 100.0,
                ndvi=self._sld_ndvi.value() / 100.0,
            ),
        )

    def _on_compute(self):
        if not self._features:
            QMessageBox.warning(self, "No Data", "Please load a dataset first.")
            return

        weights = self._build_weights()

        self._btn_compute.setEnabled(False)
        self._progress.setVisible(True)

        self._worker = HRIWorker(self._features, weights, self)
        self._worker.finished.connect(self._on_compute_finished)
        self._worker.error.connect(self._on_compute_error)
        self._worker.start()

    def _on_compute_finished(self, indices: Dict[str, List[float]]):
        self._progress.setVisible(False)
        self._btn_compute.setEnabled(True)
        self._indices = indices
        self._worker = None

        # Write results back to layer attributes
        self._write_indices_to_layer(indices)

        # Apply symbology for currently selected field
        self._on_field_changed(self._cmb_field.currentIndex())

        # Update summary
        self._update_summary()

        # Update hotspot table
        self._update_hotspot_table()

        # Enable export buttons
        self._btn_envimet.setEnabled(True)
        self._btn_pdf.setEnabled(True)

    def _on_compute_error(self, msg: str):
        self._progress.setVisible(False)
        self._btn_compute.setEnabled(True)
        self._worker = None
        QMessageBox.critical(self, "Compute Error", msg)

    def _write_indices_to_layer(self, indices: Dict[str, List[float]]):
        if self._layer is None:
            return

        layer = self._layer
        provider = layer.dataProvider()
        existing = [f.name() for f in layer.fields()]

        # Add missing output fields
        new_fields = []
        for fld_name in OUTPUT_FIELDS:
            if fld_name not in existing:
                new_fields.append(QgsField(fld_name, QVariant.Double))
        if new_fields:
            provider.addAttributes(new_fields)
            layer.updateFields()

        # Get field indices
        field_idx = {fld: layer.fields().indexFromName(fld) for fld in OUTPUT_FIELDS}

        layer.startEditing()
        for i, feat in enumerate(layer.getFeatures()):
            for fld_name in OUTPUT_FIELDS:
                idx = field_idx[fld_name]
                if idx >= 0 and i < len(indices[fld_name]):
                    layer.changeAttributeValue(feat.id(), idx, float(indices[fld_name][i]))
        layer.commitChanges()

    def _on_field_changed(self, index):
        field = self._cmb_field.itemData(index)
        if field and self._layer and self._indices:
            apply_symbology(self._layer, field)
            self._update_summary()

    def _update_summary(self):
        if self._indices is None:
            return

        field = self._cmb_field.currentData()
        if not field or field not in self._indices:
            return

        values = self._indices[field]
        if not values:
            return

        mn = min(values)
        mx = max(values)
        mean = sum(values) / len(values)

        self._lbl_min.setText(f"Min: {mn:.4f}")
        self._lbl_mean.setText(f"Mean: {mean:.4f}")
        self._lbl_max.setText(f"Max: {mx:.4f}")

        # Severity badge
        breaks = MITIGATION_BREAKS if field == FIELD_MITIGATION else SEVERITY_BREAKS
        label, colour = classify_score(mean, breaks)
        self._lbl_severity.setText(f"Severity: {label}")
        self._lbl_severity.setStyleSheet(
            f"font-weight: bold; padding: 4px; color: white; "
            f"background-color: {colour}; border-radius: 3px;"
        )

    def _update_hotspot_table(self):
        if self._indices is None or not self._features:
            return

        hotspots = top_hotspots(self._features, self._indices)
        self._hotspot_data = hotspots

        self._table.setRowCount(len(hotspots))
        for r, hs in enumerate(hotspots):
            self._table.setItem(r, 0, QTableWidgetItem(str(hs.get("row_id", ""))))
            self._table.setItem(r, 1, QTableWidgetItem(f"{hs.get(COL_LST, 0):.3f}"))
            self._table.setItem(r, 2, QTableWidgetItem(f"{hs.get(COL_POPULATION, 0):.1f}"))
            self._table.setItem(r, 3, QTableWidgetItem(f"{hs.get(FIELD_HRI, 0):.4f}"))
            self._table.setItem(r, 4, QTableWidgetItem(f"{hs.get(FIELD_PRIORITY, 0):.4f}"))

            # Colour-code the IPS cell
            ips_val = hs.get(FIELD_PRIORITY, 0)
            _, colour = classify_score(ips_val)
            self._table.item(r, 4).setBackground(QColor(colour))

    def _on_hotspot_clicked(self, row, col):
        if not hasattr(self, '_hotspot_data') or row >= len(self._hotspot_data):
            return

        hs = self._hotspot_data[row]
        row_id = hs.get("row_id")
        if row_id is None or self._layer is None:
            return

        # Find feature ID matching this row_id
        target_fid = None
        for feat in self._layer.getFeatures():
            if feat["row_id"] == row_id:
                target_fid = feat.id()
                break

        if target_fid is not None:
            self.iface.mapCanvas().zoomToFeatureIds(self._layer, [target_fid])

    def _on_export_envimet(self):
        if self._layer is None or self._indices is None:
            QMessageBox.warning(self, "No Data", "Run compute first.")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Save ENVI-met Domain Shapefile", "", "Shapefile (*.shp)"
        )
        if not path:
            return

        from .envimet_exporter import export_envimet_domain
        try:
            result = export_envimet_domain(self._layer, path)
            bbox = result.get("bounding_box")
            counts = result.get("material_counts", {})
            msg = (
                f"✅ ENVI-met domain exported!\n\n"
                f"Shapefile: {result['shapefile_path']}\n"
                f"Materials: {counts}\n"
            )
            if bbox:
                msg += (
                    f"Bounding box: "
                    f"{bbox.xMinimum():.6f}, {bbox.yMinimum():.6f} → "
                    f"{bbox.xMaximum():.6f}, {bbox.yMaximum():.6f}"
                )
            QMessageBox.information(self, "Export Complete", msg)
        except Exception as exc:
            QMessageBox.critical(self, "Export Error", str(exc))

    def _on_export_pdf(self):
        if self._layer is None or self._indices is None:
            QMessageBox.warning(self, "No Data", "Run compute first.")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Save PDF Report", "", "PDF Files (*.pdf)"
        )
        if not path:
            return

        from .report_generator import generate_report
        hotspots = top_hotspots(self._features, self._indices)
        try:
            result_path = generate_report(self._layer, hotspots, path)
            QMessageBox.information(
                self, "Report Saved", f"✅ PDF report saved to:\n{result_path}"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Report Error", str(exc))
