"""Choose a catalog fitting and document the section and actual geometry."""
from dataclasses import fields

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit,
    QMessageBox, QScrollArea, QVBoxLayout, QWidget,
)

from .catalog import DuctCatalogRepository
from .catalog_fitting import CatalogFittingSelection, catalog_records
from .fitting.models import FittingGeometry


class CatalogFittingDialog(QDialog):
    def __init__(self, parent=None, selection=None, repository=None):
        super().__init__(parent)
        self.setWindowTitle("Catalog fitting geometry")
        self.resize(540, 620)
        self.selection = None
        self.records = {
            row["fitting_id"]: row for row in
            catalog_records(repository or DuctCatalogRepository())
        }
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            "Enter actual fitting geometry. The selected section must match the sized duct. "
            "Catalog coefficients are provisional."
        ))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        form = QFormLayout(body)
        scroll.setWidget(body)
        layout.addWidget(scroll)
        self.catalog = QComboBox()
        self.catalog.addItem("Select fitting ID", "")
        for identity, record in self.records.items():
            if record["validity"] == "PROVISIONAL":
                self.catalog.addItem(f"{identity} · {record['fitting_type_raw']}", identity)
        form.addRow("Catalog fitting", self.catalog)
        self.details = QLabel()
        self.details.setWordWrap(True)
        form.addRow("Source", self.details)
        self.section = QComboBox()
        self.section.addItem("Select represented section", "")
        for side in ("INLET", "OUTLET"):
            self.section.addItem(side, side)
        form.addRow("Sized duct represents", self.section)
        self.edits = {}
        for field in fields(FittingGeometry):
            if field.name in ("flow_direction", "turning_vane_count"):
                continue
            edit = QLineEdit()
            self.edits[field.name] = edit
            form.addRow(field.name.replace("_", " ").title(), edit)
        self.catalog.currentIndexChanged.connect(self._update_details)
        if selection is not None:
            self.catalog.setCurrentIndex(self.catalog.findData(selection.fitting_id))
            self.section.setCurrentIndex(self.section.findData(selection.reference_section))
            for name, edit in self.edits.items():
                value = getattr(selection.geometry, name)
                if value is not None:
                    edit.setText(str(value))
        self._update_details()
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _update_details(self):
        record = self.records.get(self.catalog.currentData())
        self.details.setText(
            f"{record['subtype']} · {record['reference_velocity_raw']} · "
            f"{record['notes']} · {record['source_workbook']} row {record['source_row']}"
            if record else "No catalog fitting selected."
        )

    def _accept(self):
        identity, section = self.catalog.currentData(), self.section.currentData()
        if not identity or not section:
            QMessageBox.warning(self, "Selection incomplete", "Select a fitting and the represented section.")
            return
        try:
            values = {name: float(edit.text()) for name, edit in self.edits.items() if edit.text().strip()}
            from .fitting.engine import _validate_geometry
            geometry = FittingGeometry(**values)
            _validate_geometry(geometry)
            self.selection = CatalogFittingSelection(identity, section, geometry)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid geometry", str(exc))
            return
        self.accept()
