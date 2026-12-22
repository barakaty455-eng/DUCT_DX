"""Immutable view of saved P4 inputs for one CAD export operation.

This module does not store an alternate engineering state. It projects the
canonical P4 state already persisted by the project into typed, read-only
records so export code can trace fitting, options, and fan-boundary inputs
after a project has been reopened.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from collections.abc import Mapping
from typing import Any

from duct_design.engine import DuctDesignOptions
from duct_design.fitting.models import FittingInput
from duct_design.orchestrator import FanBoundaryInput, to_primitive
from integration.cad_p4_application import _saved_calculation_inputs


@dataclass(frozen=True)
class ProjectNetworkEngineeringInputs:
    """Saved calculation inputs and revisions for one canonical P4 network."""

    network_id: str
    system_id: str | None
    network_type: str | None
    dependency_status: str
    input_fingerprint: str | None
    result_fingerprint: str | None
    options: DuctDesignOptions | None
    fittings: tuple[FittingInput, ...]
    fan_boundary: FanBoundaryInput | None
    diagnostics: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.network_id, str) or not self.network_id.strip():
            raise ValueError("network_id must be non-empty text.")
        if self.system_id is not None and (
            not isinstance(self.system_id, str) or not self.system_id.strip()
        ):
            raise ValueError("system_id must be non-empty text or None.")
        if self.network_type is not None and (
            not isinstance(self.network_type, str) or not self.network_type.strip()
        ):
            raise ValueError("network_type must be non-empty text or None.")
        if not isinstance(self.dependency_status, str) or not self.dependency_status.strip():
            raise ValueError("dependency_status must be non-empty text.")
        if self.options is not None and not isinstance(self.options, DuctDesignOptions):
            raise TypeError("options must be DuctDesignOptions or None.")
        fittings = tuple(self.fittings)
        if any(not isinstance(item, FittingInput) for item in fittings):
            raise TypeError("fittings must contain typed FittingInput records.")
        if self.fan_boundary is not None and not isinstance(self.fan_boundary, FanBoundaryInput):
            raise TypeError("fan_boundary must be FanBoundaryInput or None.")
        diagnostics = tuple(self.diagnostics)
        if any(not isinstance(item, str) or not item.strip() for item in diagnostics):
            raise ValueError("diagnostics must contain non-empty text.")
        object.__setattr__(self, "fittings", fittings)
        object.__setattr__(self, "diagnostics", diagnostics)

    @property
    def calculation_inputs_current(self) -> bool:
        """Whether saved inputs belong to a current, fingerprinted P4 result.

        This describes persisted-input freshness only; it does not mean pressure,
        fitting applicability, or fan acceptance has been approved for a routed export.
        """
        return (
            self.dependency_status == "CURRENT"
            and bool(self.network_type)
            and bool(self.input_fingerprint)
            and bool(self.result_fingerprint)
            and self.options is not None
            and self.fan_boundary is not None
            and not self.diagnostics
        )


@dataclass(frozen=True)
class ProjectEngineeringContext:
    """Immutable, fingerprinted projection of the project's canonical P4 state."""

    project_key: str | None
    p4_state_fingerprint: str
    network_inputs: tuple[ProjectNetworkEngineeringInputs, ...]
    _canonical_p4_state_json: str

    def __post_init__(self) -> None:
        if self.project_key is not None and (
            not isinstance(self.project_key, str) or not self.project_key.strip()
        ):
            raise ValueError("project_key must be non-empty text or None.")
        if (
            not isinstance(self.p4_state_fingerprint, str)
            or len(self.p4_state_fingerprint) != 64
            or any(char not in "0123456789abcdef" for char in self.p4_state_fingerprint)
        ):
            raise ValueError("p4_state_fingerprint must be a lowercase SHA-256 digest.")
        networks = tuple(self.network_inputs)
        if any(not isinstance(item, ProjectNetworkEngineeringInputs) for item in networks):
            raise TypeError("network_inputs must contain ProjectNetworkEngineeringInputs.")
        if len({item.network_id for item in networks}) != len(networks):
            raise ValueError("Project engineering context contains duplicate P4 network IDs.")
        if not isinstance(self._canonical_p4_state_json, str):
            raise TypeError("Canonical P4 state snapshot must be serialized JSON text.")
        digest = hashlib.sha256(self._canonical_p4_state_json.encode("utf-8")).hexdigest()
        if digest != self.p4_state_fingerprint:
            raise ValueError("P4 state fingerprint does not match its immutable snapshot.")
        object.__setattr__(self, "network_inputs", networks)

    @classmethod
    def from_p4_state(
        cls,
        p4_state: Mapping[str, Any] | None,
        *,
        project_key: str | None = None,
    ) -> "ProjectEngineeringContext":
        """Capture persisted P4 inputs without inventing defaults or geometry."""
        if p4_state is None:
            p4_state = {}
        if not isinstance(p4_state, Mapping):
            raise TypeError("p4_state must be a mapping or None.")
        primitive = to_primitive(dict(p4_state))
        encoded = json.dumps(
            primitive, sort_keys=True, separators=(",", ":"), allow_nan=False,
        )
        fingerprint = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        raw_networks = p4_state.get("networks") or {}
        if not isinstance(raw_networks, Mapping):
            raise ValueError("Persisted P4 networks must be an object.")
        inputs: list[ProjectNetworkEngineeringInputs] = []
        for raw_id, entry in sorted(raw_networks.items(), key=lambda item: str(item[0])):
            network_id = str(raw_id).strip()
            if not network_id or not isinstance(entry, Mapping):
                raise ValueError("Persisted P4 network entries require stable identities and objects.")
            snapshot = entry.get("result_snapshot")
            snapshot = snapshot if isinstance(snapshot, Mapping) else {}
            network = entry.get("network")
            network = network if isinstance(network, Mapping) else {}
            status = str(snapshot.get("dependency_status") or "NOT_CHECKED")
            provenance = snapshot.get("provenance")
            provenance = provenance if isinstance(provenance, Mapping) else {}
            saved = provenance.get("calculation_inputs")
            diagnostics: list[str] = []
            options: DuctDesignOptions | None = None
            fittings: tuple[FittingInput, ...] = ()
            fan_boundary: FanBoundaryInput | None = None
            if not isinstance(saved, Mapping):
                diagnostics.append(
                    "Saved P4 calculation_inputs are unavailable; no defaults were substituted."
                )
            else:
                try:
                    options, fittings, fan_boundary = _saved_calculation_inputs(entry)
                    if len({item.fitting_id for item in fittings}) != len(fittings):
                        diagnostics.append(
                            "Saved P4 fitting identities are not unique within the network."
                        )
                except (TypeError, ValueError, RuntimeError, KeyError) as exc:
                    diagnostics.append(f"Saved P4 calculation inputs cannot be restored: {exc}")
            inputs.append(ProjectNetworkEngineeringInputs(
                network_id=network_id,
                system_id=(str(entry["system_id"]).strip() if entry.get("system_id") else None),
                network_type=(
                    str(network["network_type"]).strip()
                    if network.get("network_type") is not None else None
                ),
                dependency_status=status,
                input_fingerprint=(
                    str(snapshot["input_fingerprint"])
                    if snapshot.get("input_fingerprint") is not None else None
                ),
                result_fingerprint=(
                    str(snapshot["result_fingerprint"])
                    if snapshot.get("result_fingerprint") is not None else None
                ),
                options=options,
                fittings=fittings,
                fan_boundary=fan_boundary,
                diagnostics=tuple(diagnostics),
            ))
        return cls(
            project_key=project_key,
            p4_state_fingerprint=fingerprint,
            network_inputs=tuple(inputs),
            _canonical_p4_state_json=encoded,
        )

    def network(self, network_id: str) -> ProjectNetworkEngineeringInputs | None:
        """Return a saved P4 record by canonical network identity."""
        return next((item for item in self.network_inputs if item.network_id == network_id), None)

    def validate_network_snapshots(self, networks: tuple[Any, ...]) -> tuple[str, ...]:
        """Require export network snapshots to match the saved canonical P4 revisions."""
        diagnostics: list[str] = []
        snapshot_by_id = {str(item.network_id): item for item in networks}
        if len(snapshot_by_id) != len(networks):
            diagnostics.append("Export snapshot contains duplicate P4 network identities.")
        context_by_id = {item.network_id: item for item in self.network_inputs}
        for network_id in sorted(set(snapshot_by_id) | set(context_by_id)):
            snapshot = snapshot_by_id.get(network_id)
            saved = context_by_id.get(network_id)
            if snapshot is None:
                diagnostics.append(
                    f"Saved P4 network {network_id!r} is missing from the export snapshot."
                )
                continue
            if saved is None:
                diagnostics.append(
                    f"Export network {network_id!r} has no matching canonical P4 engineering record."
                )
                continue
            if saved.system_id != snapshot.system_id:
                diagnostics.append(
                    f"Export network {network_id!r} system identity does not match saved P4."
                )
            if saved.network_type != snapshot.network_type:
                diagnostics.append(
                    f"Export network {network_id!r} network type does not match saved P4."
                )
            if saved.dependency_status != snapshot.dependency_status:
                diagnostics.append(
                    f"Export network {network_id!r} dependency status does not match saved P4."
                )
            if saved.input_fingerprint != snapshot.input_fingerprint:
                diagnostics.append(
                    f"Export network {network_id!r} input fingerprint does not match saved P4."
                )
            if saved.result_fingerprint != snapshot.result_fingerprint:
                diagnostics.append(
                    f"Export network {network_id!r} result fingerprint does not match saved P4."
                )
        return tuple(diagnostics)


__all__ = ["ProjectEngineeringContext", "ProjectNetworkEngineeringInputs"]
