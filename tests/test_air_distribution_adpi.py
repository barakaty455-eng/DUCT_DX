import pytest

from air_distribution.adpi import OccupiedZoneMeasurement, calculate_adpi


def point(sample_id, tx=24.0, tc=24.0, velocity=0.15, *, occupied=True):
    return OccupiedZoneMeasurement(
        sample_id, 1.0, 1.0, 1.1, tx, velocity, tc, occupied
    )


def test_adpi_uses_measured_points_and_strict_limits():
    result = calculate_adpi((point("A"), point("B", tx=24.2), point("C", velocity=0.36)))
    assert result.valid_occupied_zone_points == 3
    assert result.comfortable_points == 2
    assert result.adpi_percent == pytest.approx(200 / 3)
    assert result.status == "below_threshold"


def test_adpi_80_percent_threshold_is_explicit():
    result = calculate_adpi(tuple(point(str(i)) for i in range(4)) + (point("bad", velocity=0.36),))
    assert result.adpi_percent == pytest.approx(80.0)
    assert result.status == "meets_threshold"


def test_non_occupied_points_are_excluded():
    result = calculate_adpi((point("A"), point("outside", velocity=0.9, occupied=False)))
    assert result.valid_occupied_zone_points == 1
    assert result.adpi_percent == 100.0


@pytest.mark.parametrize("velocity", [-0.01, float("nan"), float("inf")])
def test_invalid_velocity_is_rejected(velocity):
    with pytest.raises(ValueError):
        calculate_adpi((point("A", velocity=velocity),))


def test_duplicate_sample_ids_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        calculate_adpi((point("A"), point("A")))


def test_empty_occupied_zone_is_rejected():
    with pytest.raises(ValueError, match="no occupied-zone"):
        calculate_adpi((point("outside", occupied=False),))


def test_exact_effective_draft_temperature_boundaries_are_not_comfortable():
    # At V=0.15, ted equals tx-tc. The limits are strict.
    result = calculate_adpi((point("low", tx=22.5), point("high", tx=25.0)))
    assert result.comfortable_points == 0
