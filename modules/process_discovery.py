"""Process discovery with three complementary PM4Py miners."""

from __future__ import annotations

from copy import deepcopy
from time import perf_counter
from typing import Any

import pm4py


def _model_summary(net: Any, initial: Any, final: Any, elapsed: float) -> dict[str, Any]:
    places = sorted(net.places, key=lambda place: place.name)
    transitions = sorted(net.transitions, key=lambda transition: transition.name)
    place_ids = {place: f"p{index}" for index, place in enumerate(places)}
    transition_ids = {transition: f"t{index}" for index, transition in enumerate(transitions)}
    nodes = []
    for place in places:
        nodes.append({
            "id": place_ids[place], "kind": "place", "label": "",
            "initial": initial.get(place, 0), "final": final.get(place, 0),
        })
    for transition in transitions:
        nodes.append({
            "id": transition_ids[transition], "kind": "transition",
            "label": transition.label or "τ", "initial": 0, "final": 0,
        })
    edges = []
    for arc in net.arcs:
        source = place_ids.get(arc.source, transition_ids.get(arc.source))
        target = place_ids.get(arc.target, transition_ids.get(arc.target))
        edges.append((source, target))
    return {
        "nodes": nodes,
        "edges": edges,
        "places": len(places),
        "transitions": len(transitions),
        "visible_transitions": sum(t.label is not None for t in transitions),
        "silent_transitions": sum(t.label is None for t in transitions),
        "arcs": len(edges),
        "duration_seconds": elapsed,
    }


def discover_process_models(
    log: Any, *, dependency_threshold: float = 0.5, noise_threshold: float = 0.0
) -> dict[str, Any]:
    """Mine Alpha, Heuristic, and Inductive Petri nets from the active log."""
    mining_log = deepcopy(log)
    def is_complete(event: Any) -> bool:
        return str(event.get("lifecycle:transition") or "").strip().lower() == "complete"

    completed_events = sum(is_complete(event) for trace in mining_log for event in trace)
    if completed_events:
        for trace in mining_log:
            trace[:] = [event for event in trace if is_complete(event)]
        mining_log[:] = [trace for trace in mining_log if trace]

    configurations = (
        ("Alpha Miner", lambda: pm4py.discover_petri_net_alpha(mining_log)),
        (
            "Heuristic Miner",
            lambda: pm4py.discover_petri_net_heuristics(
                mining_log, dependency_threshold=dependency_threshold
            ),
        ),
        (
            "Inductive Miner",
            lambda: pm4py.discover_petri_net_inductive(
                mining_log, noise_threshold=noise_threshold, multi_processing=False
            ),
        ),
    )
    models: dict[str, Any] = {}
    for name, discover in configurations:
        started = perf_counter()
        net, initial, final = discover()
        models[name] = _model_summary(net, initial, final, perf_counter() - started)
    return {
        "models": models,
        "case_count": len(mining_log),
        "event_count": sum(len(trace) for trace in mining_log),
        "activity_count": len({event.get("concept:name") for trace in mining_log for event in trace}),
        "lifecycle_filtered": bool(completed_events),
        "dependency_threshold": dependency_threshold,
        "noise_threshold": noise_threshold,
    }
