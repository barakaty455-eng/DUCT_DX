import math

import pytest

from room_designer import OutdoorUnitPlacement, Room, Wall


def _canonical_room():
    room = Room(
        name="G01",
        canonical_room_id="room-g01",
        geometry_revision=4,
        height=3.0,
        walls=[
            Wall(4.0, 0.0),
            Wall(3.0, 90.0),
            Wall(4.0, 180.0),
            Wall(3.0, 270.0),
        ],
    )
    room.outdoor_units.append(
        OutdoorUnitPlacement(
            x_m=18.5,
            y_m=-7.25,
            rotation_deg=90.0,
            component_id="odu-component-01",
            system_id="G01",
            project_room_id="room-g01",
        )
    )
    return room


def test_outdoor_unit_round_trip_preserves_identity_and_system_relationship():
    room = _canonical_room()

    restored = Room.from_dict(room.to_dict())

    assert len(restored.outdoor_units) == 1
    outdoor = restored.outdoor_units[0]
    assert outdoor.component_id == "odu-component-01"
    assert outdoor.system_id == "G01"
    assert outdoor.project_room_id == restored.canonical_room_id
    assert (outdoor.x_m, outdoor.y_m) == (18.5, -7.25)
    assert outdoor.rotation_deg == 90.0


def test_outdoor_unit_may_be_outside_room_polygon():
    room = _canonical_room()
    outdoor = room.outdoor_units[0]

    assert not room.geometry.contains_point((outdoor.x_m, outdoor.y_m))
    assert room.to_dict()["outdoor_units"][0]["coordinate_space"] == "site"


def test_outdoor_unit_cannot_be_restored_against_another_canonical_room():
    room = _canonical_room()
    payload = room.to_dict()
    payload["outdoor_units"][0]["project_room_id"] = "different-room"

    with pytest.raises(ValueError, match="project_room_id does not match"):
        Room.from_dict(payload)


@pytest.mark.parametrize("coordinate", [math.nan, math.inf, -math.inf])
def test_outdoor_unit_rejects_non_finite_site_coordinates(coordinate):
    with pytest.raises(ValueError, match="must be finite"):
        OutdoorUnitPlacement(
            x_m=coordinate,
            y_m=0.0,
            system_id="G01",
            project_room_id="room-g01",
            component_id="odu-invalid",
        )


def test_outdoor_unit_requires_explicit_system_and_room_relationships():
    with pytest.raises(ValueError, match="system_id must be non-empty"):
        OutdoorUnitPlacement(
            x_m=10.0, y_m=10.0, system_id="",
            project_room_id="room-g01", component_id="odu-01",
        )
    with pytest.raises(ValueError, match="project_room_id must be non-empty"):
        OutdoorUnitPlacement(
            x_m=10.0, y_m=10.0, system_id="G01",
            project_room_id="", component_id="odu-01",
        )
