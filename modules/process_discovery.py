"""Prepare XES traces and run PM4Py discovery and evaluation."""

from __future__ import annotations

import logging
import multiprocessing
from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import islice
from math import isfinite
from time import perf_counter
from typing import Any

import pm4py
from pm4py.objects.log.obj import Event, EventLog, Trace
from pm4py.objects.petri_net.obj import Marking, PetriNet


LOGGER = logging.getLogger(__name__)
MINERS = ("Alpha Miner", "Heuristics Miner", "Inductive Miner")
EVENT_SCOPES = ("auto", "complete", "all")
SOUNDNESS_TIMEOUT_SECONDS = 60
METRICS = {
    "fitness": ("Fitness", "Seberapa baik model memutar ulang perilaku yang tercatat di log."),
    "precision": ("Precision", "Seberapa terbatas perilaku tambahan yang diizinkan model."),
    "generalization": ("Generalization", "Indikasi dukungan perilaku model dari frekuensi replay, tanpa menguji log terpisah."),
    "simplicity": ("Simplicity", "Kesederhanaan struktur Petri net menurut derajat arc."),
}
SOUNDNESS_LABELS = {
    "SOUND": "Sound", "NOT_SOUND": "Not Sound", "TIMEOUT": "N/A · Timeout", "ERROR": "N/A · Error",
    "CANCELLED": "N/A · Dihentikan",
}
RETRYABLE_SOUNDNESS = frozenset(("TIMEOUT", "CANCELLED"))
_CANCELLED_MESSAGE = "Pemeriksaan dihentikan. Status model belum ditentukan."


@dataclass(frozen=True, slots=True)
class PreparedLog:
    log: EventLog
    metadata: dict[str, Any]


@dataclass(frozen=True, eq=False, slots=True)
class DiscoveredModel:
    name: str
    prepared: PreparedLog
    parameters: dict[str, float]
    net: PetriNet
    initial: Marking
    final: Marking
    diagram: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ModelEvaluation:
    model: DiscoveredModel
    metrics: dict[str, Any]
    duration_seconds: float

    @property
    def completion_label(self) -> str:
        available = sum(metric["value"] is not None for metric in self.metrics.values())
        if available == len(self.metrics):
            return "Evaluasi selesai"
        if available:
            return "Evaluasi selesai sebagian"
        return "Evaluasi gagal"


def _is_complete(event: Event) -> bool:
    lifecycle = event.get("lifecycle:transition")
    return isinstance(lifecycle, str) and lifecycle.strip().casefold() == "complete"


def _project_log(log: EventLog, scope: str, case_limit: int) -> tuple[EventLog, set[str], bool]:
    """Keep case boundaries and event order, projecting only activity names."""
    selected_count = min(case_limit, len(log)) if case_limit else len(log)
    complete_only = scope == "complete" or (
        scope == "auto" and any(_is_complete(event) for trace in islice(log, selected_count) for event in trace)
    )
    projected = EventLog()
    activities = set()
    for trace in islice(log, selected_count):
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
            case_id = trace.attributes.get("concept:name")
            projected.append(Trace(events, attributes={"concept:name": case_id} if case_id is not None else {}))
    if not projected:
        if complete_only:
            raise ValueError("Tidak ada event berstatus complete. Pilih Semua event untuk memakai seluruh log.")
        raise ValueError("Dataset tidak memiliki event untuk dianalisis.")
    return projected, activities, complete_only


def prepare_log(
    log: EventLog, event_scope: str, source_name: str = "", case_limit: int = 0, *, working_filters: tuple[str, ...] = (),
) -> PreparedLog:
    if not isinstance(log, EventLog):
        raise TypeError("Process Discovery memerlukan EventLog PM4Py dari impor XES.")
    if event_scope not in EVENT_SCOPES:
        raise ValueError("Pilihan cakupan event tidak dikenal.")
    if case_limit < 0:
        raise ValueError("Batas case harus nol atau lebih.")
    mining_log, activities, complete_only = _project_log(log, event_scope, case_limit)
    return PreparedLog(mining_log, {
        "source_name": source_name,
        "source_case_count": len(log),
        "source_event_count": sum(len(trace) for trace in log),
        "case_count": len(mining_log),
        "event_count": sum(len(trace) for trace in mining_log),
        "activity_count": len(activities),
        "lifecycle_filtered": complete_only,
        "event_scope": event_scope,
        "case_limit": case_limit,
        "working_filters": working_filters,
        "pm4py_version": pm4py.__version__,
    })


def discover_model(
    prepared: PreparedLog, name: str, *, dependency_threshold: float = 0.5, noise_threshold: float = 0.0,
) -> DiscoveredModel:
    """Run exactly one PM4Py miner. Timing excludes projection and diagram preparation."""
    if not (0.0 <= dependency_threshold <= 1.0 and 0.0 <= noise_threshold <= 1.0):
        raise ValueError("Ambang dependency dan noise harus berada di antara 0 dan 1.")
    configurations = {
        MINERS[0]: (pm4py.discover_petri_net_alpha, {}),
        MINERS[1]: (pm4py.discover_petri_net_heuristics, {"dependency_threshold": dependency_threshold}),
        MINERS[2]: (pm4py.discover_petri_net_inductive, {"noise_threshold": noise_threshold}),
    }
    if name not in configurations:
        raise ValueError(f"Miner tidak dikenal: {name}")
    discover, parameters = configurations[name]
    options = {**parameters, "multi_processing": False} if name == MINERS[2] else parameters
    started = perf_counter()
    net, initial, final = discover(prepared.log, **options)
    elapsed = perf_counter() - started
    if not isinstance(net, PetriNet) or not net.places or not initial or not final:
        raise ValueError(f"{name} tidak menghasilkan Petri net dengan marking awal dan akhir.")
    return DiscoveredModel(name, prepared, parameters, net, initial, final, _model_summary(net, initial, final, elapsed))


def evaluate_model(
    model: DiscoveredModel, progress: Callable[[str], None] | None = None, *,
    soundness_timeout: float = SOUNDNESS_TIMEOUT_SECONDS,
) -> ModelEvaluation:
    """Evaluate the exact model and projected log used in discovery."""
    if not isfinite(soundness_timeout) or soundness_timeout <= 0:
        raise ValueError("Batas waktu soundness harus berupa durasi positif dan finite.")
    started = perf_counter()
    metrics = _evaluate_model(
        model.prepared.log, model.net, model.initial, model.final, progress,
        soundness_timeout=soundness_timeout,
    )
    return ModelEvaluation(model, metrics, perf_counter() - started)


def retry_soundness(result: ModelEvaluation, cancelled: Callable[[], bool]) -> ModelEvaluation:
    """Run PM4Py again on the same model without a deadline, retaining the four scores."""
    model = result.model
    started = perf_counter()
    soundness = _bounded_soundness(model.net, model.initial, model.final, None, cancelled)
    return replace(
        result, metrics={**result.metrics, "soundness": soundness},
        duration_seconds=result.duration_seconds + perf_counter() - started,
    )


def _metric_result(value: Any = None, error: Exception | str | None = None) -> dict[str, Any]:
    """Return a UI-safe metric result without turning failures into zero."""
    if error is not None:
        message = str(error).strip() or type(error).__name__
        return {"value": None, "status": "N/A", "error": message}
    return {"value": value, "status": "OK", "error": None}


def _soundness_result(net: PetriNet, initial: Marking, final: Marking) -> dict[str, Any]:
    try:
        sound, diagnostics = pm4py.check_soundness(net, initial, final)
        if type(sound) is not bool:
            raise ValueError("PM4Py tidak mengembalikan status soundness Boolean.")
        details = diagnostics
        if isinstance(diagnostics, dict):
            details = next(
                (messages for key, messages in diagnostics.items()
                 if getattr(key, "value", key) == "diagnostic_messages"),
                None,
            )
        if isinstance(details, (list, tuple)):
            details = "\n".join(map(str, details))
        return {
            "status": "Sound" if sound else "Not Sound",
            "outcome": "SOUND" if sound else "NOT_SOUND",
            "value": sound,
            "diagnostics": str(details) if details else None,
            "error": None,
        }
    except Exception as error:
        LOGGER.exception("Soundness gagal diperiksa")
        return _unavailable_soundness("ERROR", str(error).strip() or type(error).__name__)


def _unavailable_soundness(outcome: str, message: str) -> dict[str, Any]:
    return {"status": "N/A", "outcome": outcome, "value": None, "diagnostics": None, "error": message}


def _send_soundness(connection, net: PetriNet, initial: Marking, final: Marking) -> None:
    with connection:
        connection.send(_soundness_result(net, initial, final))


def _bounded_soundness(
    net: PetriNet, initial: Marking, final: Marking, timeout: float | None,
    cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Run WOFLAN in a child process so reaching a deadline or cancelling frees the worker."""
    if cancelled and cancelled():
        return _unavailable_soundness("CANCELLED", _CANCELLED_MESSAGE)
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=_send_soundness, args=(sender, net, initial, final), daemon=True)
    try:
        process.start()
        sender.close()
        if timeout is None and cancelled is not None:
            while not cancelled():
                if receiver.poll(0.2):
                    return receiver.recv()
            return _unavailable_soundness("CANCELLED", _CANCELLED_MESSAGE)
        if receiver.poll(timeout):
            return receiver.recv()
        return _unavailable_soundness(
            "TIMEOUT", f"Pemeriksaan PM4Py melewati batas {timeout:g} detik. Status model belum ditentukan.",
        )
    except (OSError, EOFError, RuntimeError) as error:
        LOGGER.exception("Proses soundness tidak dapat mengirim hasil")
        message = str(error).strip() or "Proses pemeriksaan berhenti sebelum menghasilkan status."
        return _unavailable_soundness("ERROR", message)
    finally:
        receiver.close()
        sender.close()
        if process.pid is not None:
            process.join(timeout=0.2)
            if process.is_alive():
                process.terminate()
                process.join()
        process.close()


def _evaluate_model(
    log: EventLog, net: PetriNet, initial: Marking, final: Marking, progress: Callable[[str], None] | None = None,
    *, soundness_timeout: float,
) -> dict[str, Any]:
    """Evaluate one Petri net using PM4Py's built-in correctness/quality APIs."""
    if progress:
        progress("Memeriksa soundness…")
    evaluation = {"soundness": _bounded_soundness(net, initial, final, soundness_timeout)}
    metric_calls = {
        "fitness": lambda: pm4py.fitness_token_based_replay(log, net, initial, final)["log_fitness"],
        "precision": lambda: pm4py.precision_token_based_replay(log, net, initial, final),
        "generalization": lambda: pm4py.generalization_tbr(log, net, initial, final),
        "simplicity": lambda: pm4py.simplicity_petri_net(net, initial, final),
    }
    for name, calculate in metric_calls.items():
        if progress:
            progress(f"Menghitung {METRICS[name][0]}…")
        try:
            value = float(calculate())
            if not isfinite(value):
                raise ValueError("PM4Py mengembalikan nilai non-finite.")
            evaluation[name] = _metric_result(value)
        except Exception as error:
            LOGGER.exception("Metrik %s gagal dihitung", name)
            evaluation[name] = _metric_result(error=error)
    return evaluation


def _model_summary(
    net: PetriNet,
    initial: Marking,
    final: Marking,
    elapsed: float,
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
    if not (0.0 <= dependency_threshold <= 1.0 and 0.0 <= noise_threshold <= 1.0):
        raise ValueError("Ambang dependency dan noise harus berada di antara 0 dan 1.")

    if progress:
        progress(0, "Menyiapkan log untuk ketiga miner…")
    prepared = prepare_log(log, event_scope)
    models, errors = {}, {}
    for index, name in enumerate(MINERS):
        if progress:
            progress(index, f"Menjalankan {name}…")
        try:
            model = discover_model(prepared, name, dependency_threshold=dependency_threshold, noise_threshold=noise_threshold)
            evaluation = evaluate_model(model)
            models[name] = {
                **model.diagram, "evaluation": evaluation.metrics,
                "evaluation_duration_seconds": evaluation.duration_seconds,
            }
        except Exception as error:
            LOGGER.exception("%s gagal", name)
            errors[name] = str(error).strip() or type(error).__name__

    if not models:
        details = " | ".join(f"{name}: {error}" for name, error in errors.items())
        raise RuntimeError(f"Ketiga miner gagal. {details}")
    return {
        "models": models,
        "errors": errors,
        **prepared.metadata,
        "dependency_threshold": dependency_threshold,
        "noise_threshold": noise_threshold,
    }
