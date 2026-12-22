"""Tests for sharing one parsed DXF document across CAD workflows."""

import pytest

ezdxf = pytest.importorskip("ezdxf")

from duct_design.cad.io import import_dxf
from CADViewer_Enhanced_Final.readers.dxf_reader import DxfReader


def test_engineering_import_uses_shared_document_and_explicit_unit_override(tmp_path):
    path = tmp_path / "unitless-plan.dxf"
    source = ezdxf.new()
    source.header["$INSUNITS"] = 0
    source.modelspace().add_line((0, 0), (1000, 0))
    source.saveas(path)

    parsed_document = ezdxf.readfile(path)
    cad = import_dxf(
        path,
        target_units="meters",
        document=parsed_document,
        source_units_override="mm",
    )

    assert cad.units == "unitless"
    assert cad.target_units == "meters"
    assert cad.scale_to_target == pytest.approx(0.001)
    assert cad.entities[0].geometry == ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))


def test_cadviewer_reader_can_consume_same_document_without_reopening(tmp_path, monkeypatch):
    path = tmp_path / "shared-plan.dxf"
    source = ezdxf.new()
    source.header["$INSUNITS"] = 6
    source.modelspace().add_line((0, 0), (2, 0))
    source.saveas(path)
    parsed_document = ezdxf.readfile(path)

    def unexpected_read(*_args, **_kwargs):
        raise AssertionError("DXF reader reopened a document already supplied by the caller")

    monkeypatch.setattr(ezdxf, "readfile", unexpected_read)
    drawing = DxfReader().read(path, document=parsed_document)

    assert drawing.unit_scale == pytest.approx(1.0)
    assert len(drawing.polylines) == 1
    assert drawing.polylines[0].points[0] == pytest.approx((0.0, 0.0))
    assert drawing.polylines[0].points[-1] == pytest.approx((2.0, 0.0))


def test_invalid_explicit_source_unit_override_is_rejected(tmp_path):
    path = tmp_path / "unitless-plan.dxf"
    source = ezdxf.new()
    source.header["$INSUNITS"] = 0
    source.modelspace().add_line((0, 0), (1000, 0))
    source.saveas(path)
    parsed_document = ezdxf.readfile(path)

    with pytest.raises(ValueError, match="Unsupported source unit override"):
        import_dxf(
            path,
            target_units="meters",
            document=parsed_document,
            source_units_override="unknown",
        )


def test_unitless_dxf_does_not_masquerade_as_millimeters(tmp_path):
    path = tmp_path / "unitless-plan.dxf"
    source = ezdxf.new()
    source.header["$INSUNITS"] = 0
    source.modelspace().add_line((0, 0), (1000, 0))
    source.saveas(path)

    drawing = DxfReader().read(path)

    assert drawing.unit_metadata_present is False
