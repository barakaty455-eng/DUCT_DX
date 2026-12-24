from room_designer import Room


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
