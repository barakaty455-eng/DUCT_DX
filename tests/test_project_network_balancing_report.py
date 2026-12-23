import csv
import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from duct_design.project_network_workspace import ProjectNetworkWorkspace
from duct_design.reporting import export_project_network_report, project_network_balancing_table


def _entry():
    return {
        "system_id": "SYS-1",
        "network": {
            "network_id": "SUP-1", "network_type": "SUPPLY", "source_node_id": "N0",
            "nodes": [], "segments": [], "terminals": [],
        },
        "result_snapshot": {
            "network_id": "SUP-1", "dependency_status": "CURRENT",
            "input_fingerprint": "input-1", "result_fingerprint": "result-1",
            "network_result": {"calculation_status": "COMPLETE", "validation": {"is_valid": True}},
            "pressure_balancing": {
                "status": "COMPLETE",
                "terminal_requirements": [
                    {"terminal_id": "T1", "segment_ids": ["S1"], "current_path_loss_inwg": 0.3,
                     "required_additional_loss_inwg": 0.0, "equalized_path_loss_inwg": 0.3,
                     "is_critical": True},
                    {"terminal_id": "T2", "segment_ids": ["S2"], "current_path_loss_inwg": 0.2,
                     "required_additional_loss_inwg": 0.1, "equalized_path_loss_inwg": 0.3,
                     "is_critical": False},
                ],
            },
        },
    }


def test_current_network_balancing_is_displayed_and_exported(tmp_path):
    app = QApplication.instance() or QApplication([])
    widget = ProjectNetworkWorkspace()
    entry = _entry()
    try:
        widget.set_project_state({"networks": {"SUP-1": entry}})
        assert widget.balancing_table.rowCount() == 2
        assert widget.balancing_table.item(1, 3).text() == "0.1"
        assert widget.export_report_button.isEnabled()
        path = export_project_network_report(entry, tmp_path / "report.csv")
        with path.open(newline="", encoding="utf-8-sig") as stream:
            rows = list(csv.reader(stream))
        assert "input=input-1" in rows[1][6]
        terminal = next(row for row in rows if row[:2] == ["Balancing requirement", "T2"])
        assert terminal[5] == "0.1"
        assert "current=0.2" in terminal[6]
        entry["result_snapshot"]["dependency_status"] = "STALE"
        widget.set_project_state({"networks": {"SUP-1": entry}})
        assert not widget.export_report_button.isEnabled()
        assert widget.balancing_table.rowCount() == 0
        with pytest.raises(ValueError, match="Recalculate"):
            project_network_balancing_table(entry)
    finally:
        widget.close()
        app.processEvents()
