"""Tests for the shared PHASE 13.5 design system (``ui_theme``).

The application must expose one consistent engineering identity: a single
generated style sheet, a standard button factory, and an explanation for every
disabled control.  These tests pin that contract without touching any
engineering calculation.
"""
from __future__ import annotations

import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

import ui_theme  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


# ---------------------------------------------------------------------------
# design tokens + generated style sheet
# ---------------------------------------------------------------------------


def test_palette_and_typography_tokens_exist():
    for name in ("BG", "SURFACE", "BORDER", "TEXT", "BRAND", "SUCCESS",
                 "WARNING", "DANGER", "DISABLED_BG", "DISABLED_FG", "FOCUS"):
        assert getattr(ui_theme, name).startswith("#"), name
    assert ui_theme.SP_XS < ui_theme.SP_SM < ui_theme.SP_MD < ui_theme.SP_LG < ui_theme.SP_XL
    assert ui_theme.R_SM < ui_theme.R_MD < ui_theme.R_LG
    assert ui_theme.BTN_H_SM < ui_theme.BTN_H < ui_theme.BTN_H_LG


def test_stylesheet_contains_the_scaffold_selectors():
    qss = ui_theme.STYLESHEET
    for selector in (
        "QFrame#pageHeader", "QFrame#actionBar", "QFrame#emptyState",
        "QLabel#emptyTitle", "QLabel#emptyHint", 'QFrame#pill[level="ok"]',
        'QFrame#pill[level="stale"]', 'QFrame#pill[level="error"]',
        "QProgressBar", "QPushButton#step", "QFrame#sidebar",
    ):
        assert selector in qss, selector


def test_stylesheet_styles_every_button_variant():
    qss = ui_theme.STYLESHEET
    for variant, obj in ui_theme.VARIANTS.items():
        assert f"QPushButton#{obj}" in qss, variant
        assert f"QPushButton#{obj}:disabled" in qss, variant


def test_legacy_button_objectnames_keep_their_shared_look():
    """Pages still use ``#secondary`` / ``#success`` / ``#danger`` / ``#warning``."""
    qss = ui_theme.STYLESHEET
    for legacy in ("secondary", "success", "danger", "warning"):
        assert f"QPushButton#{legacy}" in qss
        assert f"QPushButton#{legacy}:disabled" in qss
    # ``danger`` must reuse the destructive palette rather than a one-off colour.
    assert ui_theme.VARIANTS["destructive"] == "btnDestructive"


# ---------------------------------------------------------------------------
# button factory / variant mapping
# ---------------------------------------------------------------------------


def test_variant_object_name_maps_variants_and_legacy_names():
    assert ui_theme.variant_object_name("primary") == "btnPrimary"
    assert ui_theme.variant_object_name("secondary") == "btnSecondary"
    assert ui_theme.variant_object_name("danger") == "btnDestructive"
    assert ui_theme.variant_object_name(None) == "btnPrimary"
    # unknown names pass through so custom objectNames keep working
    assert ui_theme.variant_object_name("confirmCadMappingButton") == "confirmCadMappingButton"


def test_make_button_sets_variant_and_wires_slot(qapp):
    calls = []
    button = ui_theme.make_button("Run", "success", slot=lambda: calls.append(1),
                                  tip="do the thing")
    assert isinstance(button, QPushButton)
    assert button.objectName() == "btnSuccess"
    assert button.toolTip() == "do the thing"
    assert button.minimumHeight() == ui_theme.BTN_H
    button.click()
    assert calls == [1]


def test_apply_variant_repaints_existing_button(qapp):
    button = QPushButton("x")
    ui_theme.apply_variant(button, "danger")
    assert button.objectName() == "btnDestructive"
    ui_theme.apply_variant(button, "secondary")
    assert button.objectName() == "btnSecondary"


# ---------------------------------------------------------------------------
# disabled-state explanations
# ---------------------------------------------------------------------------


def test_disabled_reason_sets_tooltip_and_accessible_description(qapp):
    button = QPushButton("Accept")
    ui_theme.set_disabled_reason(button, "Import a DXF first.")
    assert "Import a DXF first." in button.toolTip()
    assert button.accessibleDescription() == "Import a DXF first."
    ui_theme.clear_disabled_reason(button)
    assert button.toolTip() == ""
    assert button.accessibleDescription() == ""


def test_explain_enabled_state_reports_first_blocking_reason(qapp):
    button = QPushButton("Accept")
    conditions = {"imported": False, "selected": False, "idle": True}
    messages = {"imported": "Import a DXF first.", "selected": "Select a room."}
    reason = ui_theme.explain_enabled_state(
        button, conditions, messages, ["imported", "selected", "idle"])
    assert reason == "Import a DXF first."
    assert not button.isEnabled()
    assert "Import a DXF first." in button.toolTip()

    conditions["imported"] = True
    reason = ui_theme.explain_enabled_state(
        button, conditions, messages, ["imported", "selected", "idle"])
    assert reason == "Select a room."

    conditions["selected"] = True
    reason = ui_theme.explain_enabled_state(
        button, conditions, messages, ["imported", "selected", "idle"])
    assert reason == ""
    assert button.isEnabled()
    assert button.toolTip() == ""


def test_first_blocking_reason_falls_back_to_any_failing_gate():
    assert ui_theme.first_blocking_reason(
        {"a": True, "b": False}, {}, ["a"]) == "b is not satisfied."


def test_reason_button_tracks_enable_transitions(qapp):
    button = ui_theme.ReasonButton("Remove Selected", reason="Select one or more rows.")
    assert button.isEnabled()
    assert button.property("unavailableReason") == ""

    button.setEnabled(False)
    assert button.property("unavailableReason") == "Select one or more rows."
    assert button.accessibleDescription() == "Select one or more rows."
    assert "Select one or more rows." in button.toolTip()

    button.setEnabled(True)
    assert button.property("unavailableReason") == ""
    assert button.accessibleDescription() == ""
    assert button.toolTip() == ""

    button.setEnabled(False)
    assert button.property("unavailableReason") == "Select one or more rows."


def test_reason_button_restores_enabled_tooltip(qapp):
    button = ui_theme.ReasonButton(
        "Export Cart", reason="The selection cart is empty.",
        enabled_tooltip="Choose a format.")
    button.setEnabled(False)
    assert button.toolTip().startswith("Unavailable —")
    button.setEnabled(True)
    assert button.toolTip() == "Choose a format."


def test_reason_button_keeps_gate_specific_reason_for_current_state(qapp):
    button = ui_theme.ReasonButton("Apply fitting losses", reason="Generic reason.")
    button.setEnabled(False)
    ui_theme.set_disabled_reason(button, "Resolve a complete fitting set first.")
    assert button.toolTip() == "Unavailable — Resolve a complete fitting set first."

    button.setEnabled(True)
    button.setEnabled(False)
    assert button.toolTip() == "Unavailable — Generic reason."


# ---------------------------------------------------------------------------
# status pill
# ---------------------------------------------------------------------------


def test_status_pill_normalises_levels(qapp):
    pill = ui_theme.make_status_pill("CURRENT", "success")
    assert pill.objectName() == "pill"
    assert pill.property("level") == "ok"
    assert pill.text() == "CURRENT"
    pill.set_status("STALE", "warning")
    assert pill.property("level") == "stale"
    assert pill.text() == "STALE"
    pill.set_status("BLOCKED", "error")
    assert pill.property("level") == "error"


# ---------------------------------------------------------------------------
# integration: the running shell consumes the shared system
# ---------------------------------------------------------------------------


def test_shell_theme_is_the_shared_stylesheet():
    import ui_shell

    assert ui_shell.THEME == ui_theme.STYLESHEET
    # legacy colour constants are re-exported from the shared tokens
    assert ui_shell.C_PRIMARY == ui_theme.BRAND
    assert ui_shell.C_MUTED == ui_theme.MUTED


def test_cad_accept_button_explains_why_it_is_disabled(qapp):
    from integration.cad_workspace_dialog import CADWorkspaceDialog

    dialog = CADWorkspaceDialog()
    try:
        assert not dialog.accept_button.isEnabled()
        assert dialog.accept_button.toolTip().startswith("Unavailable —")
        assert "Import a DXF" in dialog.accept_button.toolTip()
    finally:
        dialog.adapter.close()
        dialog.deleteLater()
        qapp.processEvents()
