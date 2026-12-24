import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from room_designer import Room, RoomDesignerDialog, Wall


def test_room_roundtrip_persists_measured_adpi_and_stale_state():
    measurements = [{
        "sample_id": "P01",
        "x_m": 2.0,
        "y_m": 1.0,
        "z_m": 1.1,
        "air_temperature_c": 24.1,
        "air_velocity_m_s": 0.18,
        "control_temperature_c": 24.0,
        "occupied_zone": True,
    }]
    result = {
        "status": "meets_threshold",
        "adpi_percent": 100.0,
        "comfortable_points": 1,
        "valid_occupied_zone_points": 1,
        "threshold_percent": 80.0,
    }
    room = Room(
        air_distribution_measurements=measurements,
        air_distribution_measurement_result=result,
        air_distribution_measurements_stale=True,
    )

    restored = Room.from_dict(room.to_dict())

    assert restored.air_distribution_measurements == measurements
    assert restored.air_distribution_measurement_result == result
    assert restored.air_distribution_measurements_stale is True


def test_legacy_room_without_measurements_migrates_to_empty_assessment():
    restored = Room.from_dict({"name": "Legacy room", "height": 3.0})

    assert restored.air_distribution_measurements == []
    assert restored.air_distribution_measurement_result == {}
    assert restored.air_distribution_measurements_stale is False


@pytest.fixture
def designer(monkeypatch):
    import room_designer

    monkeypatch.setattr(room_designer, "HAS_3D", False)
    app = QApplication.instance() or QApplication([])
    room = Room(
        name="Test room",
        canonical_room_id="ROOM-ADPI",
        system_id="SYS-ADPI",
        geometry_revision=1,
        walls=[Wall(5, 0), Wall(4, 90), Wall(5, 180), Wall(4, 270)],
    )
    dialog = RoomDesignerDialog(
        room_data=room.to_dict(),
        project_room_id="ROOM-ADPI",
        system_id="SYS-ADPI",
    )
    dialog.show()
    app.processEvents()
    yield dialog
    dialog.close()
    app.processEvents()


def test_room_designer_shows_separate_air_distribution_assessment_states(designer):
    assert designer.lbl_air_distribution.isVisible()
    assert designer.btn_import_air_measurements.isVisible()
    assert designer.tbl_adpi_points.isVisible() is False
    text = designer.lbl_air_distribution.text()
    assert "Throw Screening:" in text
    assert "Geometric Coverage: NOT CALCULATED" in text
    assert "ADPI: NOT CALCULATED" in text
    assert "Jet Interaction: NOT VERIFIED" in text


def test_csv_measurements_calculate_and_display_adpi_then_invalidate(
    designer, monkeypatch, tmp_path,
):
    import room_designer

    csv_path = tmp_path / "occupied_zone.csv"
    csv_path.write_text(
        "sample_id,x_m,y_m,z_m,air_temperature_c,air_velocity_m_s,"
        "control_temperature_c,occupied_zone\n"
        "P01,2.0,2.0,1.1,24.0,0.15,24.0,true\n"
        "P02,3.0,2.0,1.1,24.2,0.18,24.0,true\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *args: (str(csv_path), ""))
    monkeypatch.setattr(QMessageBox, "information", lambda *args: QMessageBox.Ok)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: QMessageBox.Ok)

    designer.import_occupied_zone_measurements()

    assert designer.room.air_distribution_measurement_result["adpi_percent"] == 100.0
    assert designer.tbl_adpi_points.rowCount() == 2
    assert "ADPI: 100.0%" in designer.lbl_air_distribution.text()
    restored = Room.from_dict(designer.room.to_dict())
    assert restored.air_distribution_measurements == designer.room.air_distribution_measurements

    designer.height_spin.setValue(3.0)
    assert designer.room.air_distribution_measurements_stale is True
    assert "ADPI: STALE" in designer.lbl_air_distribution.text()


def test_measurement_import_rejects_points_outside_room(designer, monkeypatch, tmp_path):
    csv_path = tmp_path / "outside_room.csv"
    csv_path.write_text(
        "sample_id,x_m,y_m,z_m,air_temperature_c,air_velocity_m_s,"
        "control_temperature_c,occupied_zone\n"
        "P01,20.0,20.0,1.1,24.0,0.15,24.0,true\n",
        encoding="utf-8",
    )
    warnings = []
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", lambda *args: (str(csv_path), ""))
    monkeypatch.setattr(
        QMessageBox, "warning", lambda _self, _title, message: warnings.append(message))

    designer.import_occupied_zone_measurements()

    assert warnings and "outside the current room boundary" in warnings[0]
    assert designer.room.air_distribution_measurement_result == {}
