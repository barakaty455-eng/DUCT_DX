"""Regression tests for CADViewer adapter callback lifecycle."""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from integration.cadviewer_adapter import CadViewerAdapter  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_render_completion_is_ignored_after_adapter_close(qapp, monkeypatch):
    monkeypatch.setattr(Path, "read_bytes", lambda _path: b"stable-dxf-source")
    adapter = CadViewerAdapter()
    drawing = SimpleNamespace(unit_scale=1.0)
    render_callbacks = []
    completed = []

    import duct_design.cad.io as cad_io
    parsed_document = SimpleNamespace(header={})
    monkeypatch.setattr(adapter, "_read_dxf_document", lambda _path: parsed_document)
    monkeypatch.setattr(
        cad_io, "import_dxf",
        lambda path, *, target_units, document, source_units_override=None: SimpleNamespace(path=str(path)),
    )
    monkeypatch.setattr(
        adapter._cad_module, "open_drawing",
        lambda _path, *, document=None: drawing,
    )
    monkeypatch.setattr(adapter._cad_module, "build_snap_data", lambda _drawing: object())
    monkeypatch.setattr(
        adapter._cad_module, "prepare_render_data",
        lambda _drawing, _snap: {"prepared": True},
    )
    monkeypatch.setattr(
        adapter.viewer, "_run_bg",
        lambda _message, load, apply, _on_error: apply(load()),
    )
    monkeypatch.setattr(
        adapter.viewer, "_apply_drawing",
        lambda *_args, **kwargs: render_callbacks.append(kwargs["on_rendered"]),
    )

    adapter.import_dxf_async("staged.dxf", "m", completed.append)
    assert len(render_callbacks) == 1
    assert adapter.cad_import.path == "staged.dxf"
    assert adapter.close() is True

    render_callbacks[0]()

    assert completed == []


def test_older_render_completion_is_ignored_after_newer_import(qapp, monkeypatch):
    monkeypatch.setattr(Path, "read_bytes", lambda _path: b"stable-dxf-source")
    adapter = CadViewerAdapter()
    drawing = SimpleNamespace(unit_scale=1.0)
    render_callbacks = []
    completed = []

    import ezdxf
    import duct_design.cad.io as cad_io
    parsed_document = SimpleNamespace(header={})
    monkeypatch.setattr(ezdxf, "readfile", lambda _path: parsed_document)
    monkeypatch.setattr(
        cad_io, "import_dxf",
        lambda path, *, target_units, document, source_units_override=None: (
            SimpleNamespace(path=str(path))),
    )
    monkeypatch.setattr(
        adapter._cad_module, "open_drawing",
        lambda _path, *, document=None: drawing,
    )
    monkeypatch.setattr(adapter._cad_module, "build_snap_data", lambda _drawing: object())
    monkeypatch.setattr(
        adapter._cad_module, "prepare_render_data",
        lambda _drawing, _snap: {"prepared": True},
    )
    monkeypatch.setattr(
        adapter.viewer, "_run_bg",
        lambda _message, load, apply, _on_error: apply(load()),
    )
    monkeypatch.setattr(
        adapter.viewer, "_apply_drawing",
        lambda *_args, **kwargs: render_callbacks.append(kwargs["on_rendered"]),
    )

    adapter.import_dxf_async("first.dxf", "m", lambda units: completed.append(("first", units)))
    adapter.import_dxf_async("second.dxf", "m", lambda units: completed.append(("second", units)))

    render_callbacks[0]()
    assert completed == []

    render_callbacks[1]()
    assert completed == [("second", "m")]
    assert adapter.cad_import.path == "second.dxf"
    assert adapter.close() is True


def test_async_import_parses_dxf_once_and_shares_document(qapp, monkeypatch):
    monkeypatch.setattr(Path, "read_bytes", lambda _path: b"stable-dxf-source")
    adapter = CadViewerAdapter()
    drawing = SimpleNamespace(unit_scale=1.0)
    document = SimpleNamespace(header={})
    parsed = []
    viewer_documents = []
    engineering_documents = []

    import duct_design.cad.io as cad_io

    monkeypatch.setattr(
        adapter, "_read_dxf_document",
        lambda path: parsed.append(path) or document,
    )
    monkeypatch.setattr(
        adapter._cad_module, "open_drawing",
        lambda path, *, document=None: viewer_documents.append(document) or drawing,
    )
    monkeypatch.setattr(
        cad_io, "import_dxf",
        lambda path, *, target_units, document=None, source_units_override=None: (
            engineering_documents.append(document)
            or SimpleNamespace(path=str(path), target_units=target_units)
        ),
    )
    monkeypatch.setattr(adapter._cad_module, "build_snap_data", lambda _drawing: object())
    monkeypatch.setattr(
        adapter._cad_module, "prepare_render_data",
        lambda _drawing, _snap: {"prepared": True},
    )
    monkeypatch.setattr(adapter, "_apply_units", lambda *_args: None)
    monkeypatch.setattr(
        adapter.viewer, "_run_bg",
        lambda _message, load, apply, _on_error: apply(load()),
    )
    monkeypatch.setattr(
        adapter.viewer, "_apply_drawing",
        lambda *_args, **kwargs: kwargs["on_rendered"](),
    )

    completed = []
    adapter.import_dxf_async("single-source.dxf", "m", completed.append)

    assert parsed == ["single-source.dxf"]
    assert viewer_documents == [document]
    assert engineering_documents == [document]
    assert adapter.cad_import.path == "single-source.dxf"
    import hashlib
    assert adapter.source_sha256 == hashlib.sha256(b"stable-dxf-source").hexdigest()
    assert completed == ["m"]
    assert adapter.close() is True
