"""Run the three PM4Py miners on one ordered event projection."""

from __future__ import annotations

import logging
from collections.abc import Callable
from time import perf_counter
from typing import Any

import pm4py
from pm4py.objects.log.obj import Event, EventLog, Trace
from pm4py.objects.petri_net.obj import Marking, PetriNet


LOGGER = logging.getLogger(__name__)
MINERS = ("Alpha Miner", "Heuristics Miner", "Inductive Miner")
EVENT_SCOPES = ("auto", "complete", "all")


def _is_complete(event: Event) -> bool:
    lifecycle = event.get("lifecycle:transition")
    return isinstance(lifecycle, str) and lifecycle.strip().casefold() == "complete"


def _project_log(log: EventLog, scope: str) -> tuple[EventLog, set[str], bool]:
    """Keep case boundaries and event order, projecting only activity names."""
    complete_only = scope == "complete" or (
        scope == "auto" and any(_is_complete(event) for trace in log for event in trace)
    )
    projected = EventLog()
    activities = set()
    for trace in log:
        events = []
        for event in trace:
            if complete_only and not _is_complete(event):
                continue
            name = event.get("concept:name")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("Setiap event yang dianalisis harus memiliki nama aktivitas berupa teks.")
            activities.add(name)
            events.append(Event({"concept:name": name}))
        if events:
            projected.append(Trace(events))
    if not projected:
        if complete_only:
            raise ValueError("Tidak ada event berstatus complete. Pilih Semua event untuk memakai seluruh log.")
        raise ValueError("Dataset tidak memiliki event untuk dianalisis.")
    return projected, activities, complete_only


def _metric_result(value: Any = None, error: Exception | str | None = None) -> dict[str, Any]:
    """Return a UI-safe metric result without turning failures into zero."""
    if error is not None:
        message = str(error).strip() or type(error).__name__
        return {"value": None, "status": "N/A", "error": message}
    return {"value": value, "status": "OK", "error": None}


def _evaluate_model(
    log: EventLog, net: PetriNet, initial: Marking, final: Marking
) -> dict[str, Any]:
    """Evaluate one Petri net using PM4Py's built-in correctness/quality APIs."""
    evaluation: dict[str, Any] = {}

    try:
        sound, diagnostics = pm4py.check_soundness(net, initial, final, print_diagnostics=False)
        evaluation["soundness"] = {
            "status": "Sound" if sound else "Not Sound",
            "value": bool(sound),
            "diagnostics": str(diagnostics) if diagnostics else None,
            "error": None,
        }
    except Exception as error:
        evaluation["soundness"] = {
            "status": "N/A", "value": None, "diagnostics": None,
            "error": str(error).strip() or type(error).__name__,
        }

    metric_calls = {
        "fitness": lambda: pm4py.fitness_token_based_replay(log, net, initial, final)["log_fitness"],
        "precision": lambda: pm4py.precision_token_based_replay(log, net, initial, final),
        "generalization": lambda: pm4py.generalization_tbr(log, net, initial, final),
        "simplicity": lambda: pm4py.simplicity_petri_net(net, initial, final),
    }
    for name, calculate in metric_calls.items():
        try:
            evaluation[name] = _metric_result(calculate())
        except Exception as error:
            LOGGER.exception("Metrik %s gagal dihitung", name)
            evaluation[name] = _metric_result(error=error)
    return evaluation


def _model_summary(
    net: PetriNet,
    initial: Marking,
    final: Marking,
    elapsed: float,
    evaluation: dict[str, Any],
) -> dict[str, Any]:
    places = sorted(net.places, key=lambda place: str(place.name))
    transitions = sorted(net.transitions, key=lambda transition: (transition.label or "", str(transition.name)))
    ids = {place: f"p{index}" for index, place in enumerate(places)}
    ids.update({transition: f"t{index}" for index, transition in enumerate(transitions)})

    nodes = [
        {"id": ids[place], "kind": "place", "label": str(place.name),
         "initial": initial.get(place, 0), "final": final.get(place, 0), "silent": False}
        for place in places
    ]
    nodes.extend(
        {"id": ids[transition], "kind": "transition", "label": transition.label or "τ",
         "initial": 0, "final": 0, "silent": transition.label is None}
        for transition in transitions
    )
    arcs = sorted((ids[arc.source], ids[arc.target], arc.weight) for arc in net.arcs)
    visible = sum(transition.label is not None for transition in transitions)
    return {
        "nodes": nodes,
        "edges": [(source, target) for source, target, _ in arcs],
        "arc_weights": {(source, target): weight for source, target, weight in arcs},
        "places": len(places),
        "transitions": len(transitions),
        "visible_transitions": visible,
        "silent_transitions": len(transitions) - visible,
        "arcs": len(arcs),
        "duration_seconds": elapsed,
        "evaluation": evaluation,
    }


def discover_process_models(
    log: EventLog,
    *,
    dependency_threshold: float = 0.5,
    noise_threshold: float = 0.0,
    event_scope: str = "auto",
    progress: Callable[[int, str], None] | None = None,
) -> dict[str, Any]:
    """Mine Petri nets and retain successful models if one miner fails."""
    if not isinstance(log, EventLog):
        raise TypeError("Process Discovery memerlukan EventLog PM4Py dari impor XES.")
    if event_scope not in EVENT_SCOPES:
        raise ValueError("Pilihan cakupan event tidak dikenal.")
    if not (0.0 <= dependency_threshold <= 1.0 and 0.0 <= noise_threshold <= 1.0):
        raise ValueError("Ambang dependency dan noise harus berada di antara 0 dan 1.")

    if progress:
        progress(0, "Menyiapkan log untuk ketiga miner…")
    source_events = sum(len(trace) for trace in log)
    mining_log, activities, complete_only = _project_log(log, event_scope)
    configurations = (
        lambda: pm4py.discover_petri_net_alpha(mining_log),
        lambda: pm4py.discover_petri_net_heuristics(mining_log, dependency_threshold=dependency_threshold),
        lambda: pm4py.discover_petri_net_inductive(
            mining_log, noise_threshold=noise_threshold, multi_processing=False
        ),
    )
    models, errors = {}, {}
    for index, (name, discover) in enumerate(zip(MINERS, configurations)):
        if progress:
            progress(index, f"Menjalankan {name}…")
        started = perf_counter()
        try:
            net, initial, final = discover()
            discovery_elapsed = perf_counter() - started
            evaluation_started = perf_counter()
            evaluation = _evaluate_model(mining_log, net, initial, final)
            evaluation_seconds = perf_counter() - evaluation_started
            summary = _model_summary(net, initial, final, discovery_elapsed, evaluation)
            summary["evaluation_duration_seconds"] = evaluation_seconds
            models[name] = summary
        except Exception as error:
            LOGGER.exception("%s gagal", name)
            errors[name] = str(error).strip() or type(error).__name__

    if not models:
        details = " | ".join(f"{name}: {error}" for name, error in errors.items())
        raise RuntimeError(f"Ketiga miner gagal. {details}")
    return {
        "models": models,
        "errors": errors,
        "source_case_count": len(log),
        "source_event_count": source_events,
        "case_count": len(mining_log),
        "event_count": sum(len(trace) for trace in mining_log),
        "activity_count": len(activities),
        "lifecycle_filtered": complete_only,
        "event_scope": event_scope,
        "dependency_threshold": dependency_threshold,
        "noise_threshold": noise_threshold,
        "pm4py_version": getattr(pm4py, "__version__", "Tidak diketahui"),
    }
