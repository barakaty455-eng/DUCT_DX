"""Structured Fan Boundary editor with lossless JSON compatibility for saved projects."""
from __future__ import annotations

from copy import deepcopy
import json
import math

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .boundary import (
    EQUIPMENT_BOUNDARY_COMPONENT_TYPES, FanEquipmentArrangement, InventoryDisposition,
)
from .models import BoundaryClassification, PressureComponentType, PressureDataSource, PressureUnit


def _choices(enum):
    return tuple(item.value for item in enum)


_COMPONENT_FIELDS = (
    ("component_id", "Component ID", "required"),
    ("component_type", "Component type", _choices(PressureComponentType)),
    ("disposition", "Disposition", _choices(InventoryDisposition)),
    ("boundary", "Boundary", _choices(BoundaryClassification)),
)
_CONTRIBUTION_FIELDS = (
    ("component_id", "Component ID", "required"),
    ("component_type", "Component type", _choices(PressureComponentType)),
    ("pressure_loss", "Pressure loss", "number"),
    ("pressure_unit", "Pressure unit", _choices(PressureUnit)),
    ("airflow_cfm", "Airflow (CFM)", "number"),
    ("data_source", "Data source", _choices(PressureDataSource)),
    ("boundary", "Boundary", _choices(BoundaryClassification)),
    ("network_id", "Network ID", "text"),
    ("segment_id", "Segment ID", "text"),
    ("reference_velocity_fpm", "Reference velocity (fpm)", "number"),
    ("source_reference", "Source reference", "text"),
    ("source_revision", "Source revision", "text"),
)


def _read_number(text):
    if not text.strip():
        return None
    try:
        value = float(text)
    except ValueError:
        return text
    return value if math.isfinite(value) else text


class _RecordDialog(QDialog):
    def __init__(self, fields, record, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit pressure evidence")
        self.fields = fields
        self.controls = {}
        self.record = deepcopy(record)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        for key, label, kind in fields:
            if isinstance(kind, tuple):
                control = QComboBox()
                control.addItem("")
                control.addItems(kind)
                value = record.get(key)
                if value is not None and control.findText(str(value)) < 0:
                    control.addItem(str(value))
                control.setCurrentText(str(value) if value is not None else "")
            else:
                control = QLineEdit()
                value = record.get(key)
                control.setText(str(value) if value is not None else "")
            self.controls[key] = control
            form.addRow(label, control)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept_record)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _accept_record(self):
        record = deepcopy(self.record)
        for key, label, kind in self.fields:
            control = self.controls[key]
            text = (control.currentText() if isinstance(control, QComboBox)
                    else control.text()).strip()
            value = _read_number(text) if kind == "number" else text or None
            if kind == "required" and not text or kind == "number" and isinstance(value, str):
                QMessageBox.warning(self, "Invalid field", f"Enter a valid {label}.")
                return
            record[key] = value
        self.record = record
        self.accept()


class _RecordTable(QWidget):
    changed = Signal()

    def __init__(self, fields, columns, parent=None):
        super().__init__(parent)
        self.fields = fields
        self.columns = columns
        self.records = []
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, len(columns))
        labels = {key: label for key, label, _ in fields}
        self.table.setHorizontalHeaderLabels([labels[key] for key in columns])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setMaximumHeight(120)
        self.table.cellDoubleClicked.connect(lambda *_: self.edit())
        layout.addWidget(self.table)
        actions = QHBoxLayout()
        for title, callback in (("Add", self.add), ("Edit", self.edit), ("Remove", self.remove)):
            button = QPushButton(title)
            button.clicked.connect(callback)
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)

    def set_records(self, records):
        self.records = deepcopy(list(records or ()))
        self._render()

    def _render(self):
        self.table.setRowCount(len(self.records))
        for row, record in enumerate(self.records):
            for column, key in enumerate(self.columns):
                value = record.get(key)
                self.table.setItem(row, column, QTableWidgetItem(
                    "" if value is None else str(value)))

    def _edit_record(self, index):
        original = self.records[index] if index is not None else {}
        dialog = _RecordDialog(self.fields, original, self)
        if dialog.exec() != QDialog.Accepted:
            return
        if index is None:
            self.records.append(dialog.record)
        else:
            self.records[index] = dialog.record
        self._render()
        self.changed.emit()

    def add(self):
        self._edit_record(None)

    def edit(self):
        index = self.table.currentRow()
        if 0 <= index < len(self.records):
            self._edit_record(index)

    def remove(self):
        index = self.table.currentRow()
        if 0 <= index < len(self.records):
            del self.records[index]
            self._render()
            self.changed.emit()


class FanBoundaryEditor(QWidget):
    """Edit explicit evidence; the existing engine validates the serialized inputs."""

    textChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loading = False
        self._source = "{}"
        self._raw = {}
        self._inventory_data = {}
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.fields = {}
        for key, label in (
            ("fan_id", "Fan ID"), ("inlet_reference", "Inlet reference plane"),
            ("outlet_reference", "Outlet reference plane"),
            ("inlet_velocity_fpm", "Inlet velocity (fpm)"),
            ("outlet_velocity_fpm", "Outlet velocity (fpm)"),
            ("air_density_kg_m3", "Air density (kg/m³)"),
            ("air_density_unit", "Density unit"),
        ):
            edit = QLineEdit()
            edit.textChanged.connect(self._changed)
            self.fields[key] = edit
            form.addRow(label, edit)
        self.boundaries_defined = QCheckBox("Reference boundaries explicitly defined")
        self.boundaries_defined.toggled.connect(self._changed)
        form.addRow(self.boundaries_defined)
        layout.addLayout(form)
        self.inventory_enabled = QCheckBox("Provide equipment boundary inventory")
        self.inventory_enabled.toggled.connect(self._inventory_toggled)
        layout.addWidget(self.inventory_enabled)
        self.inventory_group = QGroupBox("Equipment inventory")
        inventory_layout = QVBoxLayout(self.inventory_group)
        inventory_form = QFormLayout()
        self.inventory_fields = {}
        for key, label in (
            ("fan_id", "Inventory fan ID"), ("inlet_reference", "Inventory inlet plane"),
            ("outlet_reference", "Inventory outlet plane"),
            ("arrangement_description", "Custom arrangement description"),
        ):
            edit = QLineEdit()
            edit.textChanged.connect(self._changed)
            self.inventory_fields[key] = edit
            inventory_form.addRow(label, edit)
        self.arrangement = QComboBox()
        self.arrangement.addItem("")
        self.arrangement.addItems(_choices(FanEquipmentArrangement))
        self.arrangement.currentTextChanged.connect(self._changed)
        inventory_form.addRow("Arrangement", self.arrangement)
        inventory_layout.addLayout(inventory_form)
        inventory_layout.addWidget(QLabel("Explicitly reviewed component classes"))
        review_grid = QGridLayout()
        self.reviewed = {}
        for index, kind in enumerate(EQUIPMENT_BOUNDARY_COMPONENT_TYPES):
            checkbox = QCheckBox(kind.value)
            checkbox.toggled.connect(self._changed)
            self.reviewed[kind.value] = checkbox
            review_grid.addWidget(checkbox, index // 4, index % 4)
        inventory_layout.addLayout(review_grid)
        self.components = _RecordTable(
            _COMPONENT_FIELDS, ("component_id", "component_type", "disposition", "boundary"))
        self.components.changed.connect(self._changed)
        inventory_layout.addWidget(self.components)
        layout.addWidget(self.inventory_group)
        layout.addWidget(QLabel("Source-backed equipment pressure contributions"))
        self.contributions = _RecordTable(
            _CONTRIBUTION_FIELDS, ("component_id", "component_type", "pressure_loss", "pressure_unit"))
        self.contributions.changed.connect(self._changed)
        layout.addWidget(self.contributions)
        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        self.inventory_group.setVisible(False)

    def _inventory_toggled(self, enabled):
        self.inventory_group.setVisible(enabled)
        self._changed()

    def setPlainText(self, source):
        """Load the existing project representation without changing its values."""
        self._source = source
        self._loading = True
        try:
            raw = json.loads(source)
            if not isinstance(raw, dict):
                raise ValueError("Fan Boundary must be a JSON object.")
            self._raw = deepcopy(raw)
            self._inventory_data = deepcopy(raw.get("inventory") or {})
            if not isinstance(self._inventory_data, dict):
                raise ValueError("Fan Boundary inventory must be an object.")
            for key, edit in self.fields.items():
                value = raw.get(key)
                edit.setText("" if value is None else str(value))
            self.boundaries_defined.setChecked(raw.get("boundaries_defined") is True)
            self.inventory_enabled.setChecked(raw.get("inventory") is not None)
            self.inventory_group.setVisible(self.inventory_enabled.isChecked())
            for key, edit in self.inventory_fields.items():
                value = self._inventory_data.get(key)
                edit.setText("" if value is None else str(value))
            arrangement = self._inventory_data.get("arrangement") or ""
            if self.arrangement.findText(arrangement) < 0:
                self.arrangement.addItem(arrangement)
            self.arrangement.setCurrentText(arrangement)
            reviewed = self._inventory_data.get("reviewed_component_types") or ()
            for kind, checkbox in self.reviewed.items():
                checkbox.setChecked(kind in reviewed)
            self.components.set_records(self._inventory_data.get("components"))
            self.contributions.set_records(raw.get("equipment_contributions"))
            self.error_label.clear()
        except (ValueError, TypeError, AttributeError) as exc:
            self.error_label.setText(f"Saved Fan Boundary could not be loaded: {exc}")
        finally:
            self._loading = False
        self.textChanged.emit()

    def toPlainText(self):
        return self._source

    def _changed(self, *_args):
        if self._loading:
            return
        raw = deepcopy(self._raw)
        for key, edit in self.fields.items():
            text = edit.text().strip()
            raw[key] = (_read_number(text) if key.endswith("_fpm") or key == "air_density_kg_m3"
                        else text or None)
        raw["boundaries_defined"] = self.boundaries_defined.isChecked()
        if self.inventory_enabled.isChecked():
            inventory = deepcopy(self._inventory_data)
            for key, edit in self.inventory_fields.items():
                inventory[key] = edit.text().strip() or None
            inventory["arrangement"] = self.arrangement.currentText() or None
            unknown_reviewed = [
                kind for kind in self._inventory_data.get("reviewed_component_types", ())
                if kind not in self.reviewed
            ]
            inventory["reviewed_component_types"] = [
                kind for kind, checkbox in self.reviewed.items() if checkbox.isChecked()
            ] + unknown_reviewed
            inventory["components"] = deepcopy(self.components.records)
            raw["inventory"] = inventory
        else:
            raw["inventory"] = None
        raw["equipment_contributions"] = deepcopy(self.contributions.records)
        self._raw = raw
        self._source = json.dumps(raw, indent=2, ensure_ascii=False, allow_nan=False)
        self.error_label.clear()
        self.textChanged.emit()
