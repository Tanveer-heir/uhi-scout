import os
from qgis.PyQt.QtWidgets import QAction
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtCore import Qt
from .hri_dock import HRIDockWidget   # NOTE: matches hri_dock.py, not hvi_dock.py


class UHIScout:
    PLUGIN_NAME = "UHI Scout"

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
            self.iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
            self.dock.visibilityChanged.connect(self._on_dock_visibility)
        self.dock.show()

    def _close_dock(self):
        if self.dock is not None:
            self.dock.hide()

    def _on_dock_visibility(self, visible):
        if self.action is not None:
            self.action.setChecked(visible)
