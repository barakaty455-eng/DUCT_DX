import json
import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog

from duct_design.fan.qt_editor import _RecordDialog, _CONTRIBUTION_FIELDS
from duct_design.qt_page import DuctDesignTab


def test_saved_fan_boundary_roundtrips_and_edits_invalidate_results():
    app = QApplication.instance() or QApplication([])
    page = DuctDesignTab()
    boundary = {
        "fan_id": "FAN-1", "inlet_reference": "IN", "outlet_reference": "OUT",
        "inlet_velocity_fpm": 400, "outlet_velocity_fpm": None,
        "boundaries_defined": True, "air_density_kg_m3": 1.2, "air_density_unit": "kg/m3",
        "inventory": {
            "fan_id": "FAN-1", "arrangement": "DRAW_THROUGH", "inlet_reference": "IN",
            "outlet_reference": "OUT", "reviewed_component_types": ["FILTER"],
            "components": [{"component_id": "F1", "component_type": "FILTER",
                            "disposition": "INSTALLED", "boundary": "EXTERNAL"}],
        },
        "equipment_contributions": [{
            "component_id": "F1", "component_type": "FILTER", "pressure_loss": 40,
            "pressure_unit": "Pa", "airflow_cfm": 500, "data_source": "MANUFACTURER",
            "boundary": "EXTERNAL", "source_reference": "Filter sheet", "source_revision": "R1",
        }],
    }
    try:
        saved = page.to_project_data()
        saved["fan_boundary_json"] = json.dumps(boundary)
        assert page.restore_project_data(saved)
        assert json.loads(page.fan_boundary_input.toPlainText()) == boundary
        assert page.fan_boundary_input.reviewed["FILTER"].isChecked()
        page.fan_boundary_input.fields["fan_id"].setText("FAN-2")
        updated = json.loads(page.fan_boundary_input.toPlainText())
        assert updated["fan_id"] == "FAN-2"
        assert updated["inventory"]["fan_id"] == "FAN-1"
        assert updated["equipment_contributions"] == boundary["equipment_contributions"]
        assert page._engineering_result is None
        assert not page.export_engineering_button.isEnabled()
    finally:
        page.close()
        app.processEvents()


def test_pressure_evidence_editor_preserves_missing_values_and_provenance():
    app = QApplication.instance() or QApplication([])
    dialog = _RecordDialog(_CONTRIBUTION_FIELDS, {
        "component_id": "F1", "source_reference": "Sheet A", "source_revision": "R1",
    })
    try:
        dialog.controls["pressure_loss"].setText("42")
        dialog._accept_record()
        assert dialog.result() == QDialog.Accepted
        assert dialog.record["pressure_loss"] == 42
        assert dialog.record["airflow_cfm"] is None
        assert dialog.record["source_reference"] == "Sheet A"
        assert dialog.record["source_revision"] == "R1"
    finally:
        dialog.close()
        app.processEvents()
