"""Explicit supply-diffuser placement → canonical P4 terminal mapping.

Room Designer / CAD Room Studio produces canonical supply air-terminal
placements with stable placement IDs. A P4 supply network exposes canonical
``DuctTerminal`` records. This module owns the *explicit, user-approved*
association between those two identities.

Design constraints:

* The canonical ``ROOM_TERMINAL`` relationship is the single source of truth.
  No parallel mapping registry or duplicate identity is introduced.
* Proximity is never used to infer a mapping. The user selects the placement
  and the terminal; the existing relationship contract persists the decision.
* Placement IDs, canonical room IDs, airflow allocation, supply/return
  classification, and the indoor-unit relationship are preserved unchanged.
* Deleted placements are reconciled so a stale mapping cannot survive a layout
  change.

This module is Qt-independent and performs no rendering.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from integration.duct_network_integration import (
    DuctNetworkIntegrationError,
    map_terminal_to_network,
)
from integration.project_relationships import (
    AirTerminalKind,
    RelationshipStatus,
    RelationshipType,
)

__all__ = [
    "DiffuserPlacementRecord",
    "DiffuserTerminalMappingError",
    "PlacementMappingState",
    "map_supply_placement_to_terminal",
    "placement_mapping_states",
    "placements_from_p4_state",
    "placements_from_room_data",
    "reconcile_placement_mappings",
]


class DiffuserTerminalMappingError(ValueError):
    """A supply diffuser placement cannot be explicitly mapped to a P4 terminal."""


@dataclass(frozen=True)
class DiffuserPlacementRecord:
    """A canonical supply air-terminal placement exposed to the mapping UI."""

    system_id: str
    project_room_id: str
    placement_id: str
    tag: str = ""
    geometry_revision: int | None = None
    stale: bool = False
    stale_reason: str | None = None

    @property
    def label(self) -> str:
        return f"{self.tag or self.placement_id} · {self.project_room_id}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "system_id": self.system_id,
            "project_room_id": self.project_room_id,
            "placement_id": self.placement_id,
            "tag": self.tag,
            "geometry_revision": self.geometry_revision,
            "stale": self.stale,
            "stale_reason": self.stale_reason,
        }


@dataclass(frozen=True)
class PlacementMappingState:
    """Review state of one canonical supply placement against the relationship registry."""

    placement: DiffuserPlacementRecord
    status: str
    terminal_id: str | None = None
    network_id: str | None = None
    reason: str | None = None


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def placements_from_room_data(
    system_id: str,
    project_room_id: str,
    diffusers: Iterable[Mapping[str, Any]],
) -> tuple[DiffuserPlacementRecord, ...]:
    """Build canonical placement records from a Studio/reconciled room layout.

    ``diffusers`` is the persisted ``cad_room_data["diffusers"]`` collection: each
    entry carries a stable ``id`` and a human ``tag``.
    """
    records: list[DiffuserPlacementRecord] = []
    seen: set[str] = set()
    for index, raw in enumerate(diffusers or ()):
        if not isinstance(raw, Mapping):
            raise DiffuserTerminalMappingError(
                f"Supply diffuser placement #{index} is not an object."
            )
        placement_id = str(raw.get("id") or "").strip()
        if not placement_id:
            raise DiffuserTerminalMappingError(
                f"Supply diffuser placement #{index} has no stable placement id."
            )
        if placement_id in seen:
            raise DiffuserTerminalMappingError(
                f"Duplicate supply diffuser placement id {placement_id!r}."
            )
        seen.add(placement_id)
        records.append(
            DiffuserPlacementRecord(
                system_id=str(system_id or ""),
                project_room_id=str(project_room_id or ""),
                placement_id=placement_id,
                tag=str(raw.get("tag") or ""),
                geometry_revision=_as_int(raw.get("geometry_revision")),
                stale=bool(raw.get("stale")),
                stale_reason=(
                    str(raw.get("stale_reason")) if raw.get("stale_reason") else None
                ),
            )
        )
    return tuple(records)


def placements_from_p4_state(
    p4_state: Mapping[str, Any] | None,
    *,
    system_id: str,
) -> tuple[DiffuserPlacementRecord, ...]:
    """Derive placement records from saved P4 diffuser results (IDs only)."""
    state = p4_state if isinstance(p4_state, Mapping) else {}
    records: list[DiffuserPlacementRecord] = []
    results = state.get("diffuser_results")
    if not isinstance(results, Mapping):
        return ()
    for room_id, raw in sorted(results.items(), key=lambda pair: str(pair[0])):
        if not isinstance(raw, Mapping):
            continue
        if system_id and str(raw.get("system_id") or "") != str(system_id):
            continue
        for placement_id in raw.get("placement_ids") or ():
            pid = str(placement_id or "").strip()
            if not pid:
                continue
            records.append(
                DiffuserPlacementRecord(
                    system_id=str(raw.get("system_id") or system_id or ""),
                    project_room_id=str(room_id),
                    placement_id=pid,
                )
            )
    return tuple(records)


def _rows(relationships: Any) -> tuple[Any, ...]:
    rows = getattr(relationships, "relationships", relationships)
    return tuple(rows or ())


def _attr(rel: Any, name: str, default: Any = None) -> Any:
    if isinstance(rel, Mapping):
        return rel.get(name, default)
    return getattr(rel, name, default)


def _kind_is_diffuser(value: Any) -> bool:
    if isinstance(value, AirTerminalKind):
        return value is AirTerminalKind.DIFFUSER
    return str(value or "").lower() in {"diffuser", "airterminalkind.diffuser"}


def placement_mapping_states(
    relationships: Any,
    placements: Sequence[DiffuserPlacementRecord],
) -> tuple[PlacementMappingState, ...]:
    """Resolve each placement's mapping state against the relationship registry."""
    terminal_networks: dict[str, str] = {}
    room_terminals: dict[tuple[str, str], Any] = {}
    for rel in _rows(relationships):
        rel_type = _attr(rel, "relationship_type")
        rel_type_value = getattr(rel_type, "value", rel_type)
        if rel_type_value == RelationshipType.TERMINAL_NETWORK.value:
            terminal_id = str(_attr(rel, "terminal_id") or "")
            network_id = str(_attr(rel, "network_id") or "")
            if terminal_id and network_id:
                terminal_networks[terminal_id] = network_id
        elif rel_type_value == RelationshipType.ROOM_TERMINAL.value:
            if not _kind_is_diffuser(_attr(rel, "air_terminal_kind")):
                continue
            air_id = str(_attr(rel, "air_terminal_id") or "")
            room_id = str(_attr(rel, "room_id") or "")
            if air_id and room_id:
                room_terminals[(room_id, air_id)] = rel

    states: list[PlacementMappingState] = []
    for placement in placements:
        rel = room_terminals.get((placement.project_room_id, placement.placement_id))
        if rel is None:
            states.append(
                PlacementMappingState(
                    placement=placement,
                    status="UNMAPPED",
                    reason="No canonical terminal mapping exists for this supply diffuser.",
                )
            )
            continue
        status = str(getattr(_attr(rel, "status", "resolved"), "value", _attr(rel, "status", "resolved")))
        terminal_id = str(_attr(rel, "terminal_id") or "")
        network_id = terminal_networks.get(terminal_id) or None
        if status != RelationshipStatus.RESOLVED.value or not terminal_id:
            states.append(
                PlacementMappingState(
                    placement=placement,
                    status="BLOCKED",
                    terminal_id=terminal_id or None,
                    network_id=network_id,
                    reason="The saved terminal mapping is not resolved and must be reviewed.",
                )
            )
            continue
        if placement.stale:
            states.append(
                PlacementMappingState(
                    placement=placement,
                    status="STALE",
                    terminal_id=terminal_id,
                    network_id=network_id,
                    reason=(
                        placement.stale_reason
                        or "The supply diffuser placement is stale; revalidate it against the "
                        "current geometry revision."
                    ),
                )
            )
            continue
        states.append(
            PlacementMappingState(
                placement=placement,
                status="MAPPED",
                terminal_id=terminal_id,
                network_id=network_id,
            )
        )
    return tuple(states)


def map_supply_placement_to_terminal(
    ctx: Any,
    *,
    system_id: str,
    project_room_id: str,
    placement_id: str,
    network: Any,
    terminal_id: str,
    geometry_signature: str | None = None,
    replace_existing: bool = False,
    actor: str = "user",
    reason: str = "User explicitly mapped a supply diffuser to a canonical SUPPLY terminal.",
) -> Any:
    """Create the explicit ROOM_TERMINAL/TERMINAL_NETWORK association for one placement.

    Only a ``SUPPLY`` network accepts a supply diffuser placement. Every identity
    (placement, room, terminal, system) is validated before the relationship
    contract is written; failure leaves the registry untouched.
    """
    system = str(system_id or "").strip()
    if not system:
        raise DiffuserTerminalMappingError(
            "Select a confirmed project system before mapping a supply diffuser."
        )
    room = str(project_room_id or "").strip()
    if not room:
        raise DiffuserTerminalMappingError("The supply diffuser placement has no canonical room.")
    pid = str(placement_id or "").strip()
    if not pid:
        raise DiffuserTerminalMappingError("The supply diffuser placement has no stable id.")
    tid = str(terminal_id or "").strip()
    if not tid:
        raise DiffuserTerminalMappingError("Select a canonical SUPPLY terminal to map.")

    from duct_design.network import NetworkType

    network_type = getattr(network, "network_type", None)
    type_value = getattr(network_type, "value", network_type)
    if str(type_value or "").upper() != NetworkType.SUPPLY.value.upper():
        raise DiffuserTerminalMappingError(
            "Supply diffusers can only be mapped to a SUPPLY network terminal."
        )
    terminal = next(
        (item for item in getattr(network, "terminals", ()) if item.terminal_id == tid),
        None,
    )
    if terminal is None:
        raise DiffuserTerminalMappingError(
            f"Supply terminal {tid!r} does not exist in network {getattr(network, 'network_id', '')!r}."
        )
    if terminal.room_id is not None and str(terminal.room_id) != room:
        raise DiffuserTerminalMappingError(
            f"Supply terminal {tid!r} belongs to room {terminal.room_id!r}, not {room!r}."
        )

    # Reject a terminal that is already bound to a different air terminal; the
    # relationship contract also enforces this, but a clear message is required.
    for rel in _rows(getattr(ctx, "project_relationships", None)):
        if (
            getattr(_attr(rel, "relationship_type"), "value", _attr(rel, "relationship_type"))
            == RelationshipType.ROOM_TERMINAL.value
            and str(_attr(rel, "terminal_id") or "") == tid
            and str(_attr(rel, "air_terminal_id") or "") != pid
        ):
            raise DiffuserTerminalMappingError(
                f"Supply terminal {tid!r} is already mapped to another air terminal; "
                "unmap it before reassigning."
            )

    try:
        return map_terminal_to_network(
            ctx,
            air_terminal_id=pid,
            air_terminal_kind=AirTerminalKind.DIFFUSER,
            project_room_id=room,
            system_id=system,
            terminal_id=tid,
            network=network,
            geometry_signature=geometry_signature,
            replace_existing=replace_existing,
            actor=actor,
            reason=reason,
        )
    except DuctNetworkIntegrationError as exc:
        raise DiffuserTerminalMappingError(str(exc)) from exc


def reconcile_placement_mappings(
    ctx: Any,
    p4_state: dict[str, Any] | None,
    *,
    current_placements_by_room: Mapping[str, Iterable[str]],
    actor: str = "user",
) -> dict[str, Any]:
    """Remove mappings whose canonical supply placement no longer exists.

    Only manual, non-CAD ``ROOM_TERMINAL`` relationships of kind ``DIFFUSER`` are
    considered. A room that is absent from ``current_placements_by_room`` (no
    known layout) is left untouched, so CAD-derived mappings are never silently
    dropped. Returns removed relationship IDs and the affected network IDs.
    """
    relationships = getattr(ctx, "project_relationships", None)
    candidate = relationships
    removed: list[str] = []
    affected_networks: set[str] = set()
    for rel in _rows(relationships):
        rel_type = getattr(_attr(rel, "relationship_type"), "value", _attr(rel, "relationship_type"))
        if rel_type != RelationshipType.ROOM_TERMINAL.value:
            continue
        if not _kind_is_diffuser(_attr(rel, "air_terminal_kind")):
            continue
        if _attr(rel, "cad_handle"):
            continue
        room = str(_attr(rel, "room_id") or "")
        if room not in current_placements_by_room:
            continue
        valid_ids = {str(item) for item in current_placements_by_room.get(room) or ()}
        air_id = str(_attr(rel, "air_terminal_id") or "")
        if air_id in valid_ids:
            continue
        terminal_id = str(_attr(rel, "terminal_id") or "")
        related = [
            item for item in _rows(relationships)
            if str(_attr(item, "relationship_id") or "") == str(_attr(rel, "relationship_id"))
            or (
                getattr(_attr(item, "relationship_type"), "value", _attr(item, "relationship_type"))
                == RelationshipType.TERMINAL_NETWORK.value
                and str(_attr(item, "terminal_id") or "") == terminal_id
            )
        ]
        for item in related:
            network_id = str(_attr(item, "network_id") or "")
            if network_id:
                affected_networks.add(network_id)
            candidate = candidate.without(str(_attr(item, "relationship_id") or ""))
            removed.append(str(_attr(item, "relationship_id") or ""))
        # Drop a ROOM_NETWORK link only when no other mapping still needs it.
        for item in _rows(candidate):
            if (
                getattr(_attr(item, "relationship_type"), "value", _attr(item, "relationship_type"))
                == RelationshipType.ROOM_NETWORK.value
                and str(_attr(item, "room_id") or "") == room
                and str(_attr(item, "network_id") or "") in affected_networks
            ):
                still_used = any(
                    getattr(_attr(other, "relationship_type"), "value", _attr(other, "relationship_type"))
                    == RelationshipType.ROOM_TERMINAL.value
                    and str(_attr(other, "room_id") or "") == room
                    and str(_attr(other, "network_id") or "") == str(_attr(item, "network_id") or "")
                    for other in _rows(candidate)
                )
                if not still_used:
                    candidate = candidate.without(str(_attr(item, "relationship_id") or ""))
                    removed.append(str(_attr(item, "relationship_id") or ""))

    if removed:
        ctx.project_relationships = candidate
        if isinstance(p4_state, dict):
            from integration.p4_dependency_coordinator import invalidate_for_network_change

            for network_id in sorted(affected_networks):
                invalidate_for_network_change(
                    ctx,
                    p4_state,
                    network_id=network_id,
                    affected_room_ids=(),
                    reason=(
                        "A mapped supply diffuser placement no longer exists; the terminal "
                        "mapping was removed and the network must be recalculated."
                    ),
                    source_value={"removed_relationship_ids": tuple(removed)},
                )
    return {
        "removed_relationship_ids": tuple(removed),
        "affected_network_ids": tuple(sorted(affected_networks)),
    }
