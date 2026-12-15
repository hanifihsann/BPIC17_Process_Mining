"""Audit local XES and reproduce model metrics directly with the pinned PM4Py."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import multiprocessing as mp
import os
from collections import Counter
from datetime import datetime
from itertools import islice
from math import isclose
from pathlib import Path
from time import perf_counter
from xml.etree import ElementTree

os.environ.setdefault("TQDM_DISABLE", "1")

import networkx as nx
import pm4py
from pm4py.objects.log.obj import Event, EventLog, Trace


def xml_audit(path: Path, parsed: EventLog | None = None) -> dict:
    """Stream the raw trace/event elements and compare ordering if PM4Py log is supplied."""
    counts = Counter()
    activities = Counter()
    starts, ends, variants = Counter(), Counter(), Counter()
    case_ids, event_keys, trace_keys = set(), set(), set()
    durations = []
    exercise_duration_sums = Counter()
    is_gzip = path.name.casefold().endswith(".gz")
    with (gzip.open(path, "rb") if is_gzip else path.open("rb")) as stream:
        elements = ElementTree.iterparse(stream, events=("start", "end"))
        _, root = next(elements)
        for action, element in elements:
            if action != "end" or element.tag.rsplit("}", 1)[-1] != "trace":
                continue
            attributes = {child.get("key"): child.get("value") for child in element if child.get("key")}
            events = [
                {attr.get("key"): attr.get("value") for attr in child if attr.get("key")}
                for child in element if child.tag.rsplit("}", 1)[-1] == "event"
            ]
            case_id = attributes["concept:name"]
            names = tuple(event["concept:name"] for event in events)
            times = [datetime.fromisoformat(event["time:timestamp"]) for event in events]
            if case_id in case_ids:
                raise ValueError("Duplicate trace identifier in input")
            if parsed is not None:
                trace = parsed[counts["cases"]]
                assert trace.attributes["concept:name"] == case_id
                assert tuple(event["concept:name"] for event in trace) == names
                assert [event["time:timestamp"] for event in trace] == times
            case_ids.add(case_id)
            trace_keys.update(attributes)
            for event in events:
                event_keys.update(event)
            counts["cases"] += 1
            counts["events"] += len(events)
            counts["tied_timestamp_pairs"] += sum(a == b for a, b in zip(times, times[1:]))
            counts["descending_timestamp_pairs"] += sum(a > b for a, b in zip(times, times[1:]))
            counts["repeated_activity_occurrences"] += len(names) - len(set(names))
            frequencies = Counter(tuple(sorted(event.items())) for event in events)
            counts["repeated_flat_event_records"] += sum(n - 1 for n in frequencies.values())
            activities.update(names)
            if names:
                starts[names[0]] += 1
                ends[names[-1]] += 1
                variants[names] += 1
                duration = (times[-1] - times[0]).total_seconds() / 86400
                durations.append(duration)
                for exercise, selected in (
                    ("11.7 C", "O_Accepted" in names), ("11.7 D", "O_Refused" in names),
                    ("11.7 E", names[-1] == "O_Cancelled"),
                ):
                    if selected:
                        counts[exercise] += 1
                        exercise_duration_sums[exercise] += duration
                if "O_Cancelled" in names and "O_Accepted" in names:
                    counts["11.22"] += names.index("O_Cancelled") < len(names) - 1 - names[::-1].index("O_Accepted")
            frauds = [
                event.get("org:resource") for event in events
                if event["concept:name"].strip().casefold() == "w_assess potential fraud"
                and (event.get("lifecycle:transition") or "").strip().casefold() == "complete"
            ]
            counts["11.15"] += len(frauds) >= 2
            counts["11.18"] += any(n >= 2 for n in Counter(resource for resource in frauds if resource and resource.strip()).values())
            root.remove(element)

    if parsed is not None:
        assert counts["cases"] == len(parsed)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "sha256": digest, **counts, "activities": len(activities), "activity_frequency": activities,
        "start_activities": starts, "end_activities": ends, "variants": len(variants),
        "event_keys": sorted(event_keys), "trace_keys": sorted(trace_keys),
        "mean_cycle_days": sum(durations) / len(durations) if durations else None,
        "exercise_mean_days": {key: value / counts[key] for key, value in exercise_duration_sums.items()},
    }


def _check_soundness(sender, net, initial, final) -> None:
    with sender:
        try:
            sound, diagnostics = pm4py.check_soundness(net, initial, final)
            if type(sound) is not bool:
                raise TypeError("PM4Py soundness result is not Boolean")
            messages = next(
                (value for key, value in diagnostics.items()
                 if getattr(key, "value", key) == "diagnostic_messages"), []
            )
            sender.send(("SOUND" if sound else "NOT_SOUND", messages))
        except Exception as error:
            sender.send(("ERROR", f"{type(error).__name__}: {error}"))


def check_soundness(net, initial, final, timeout: float) -> dict:
    ctx = mp.get_context("spawn")
    receiver, sender = ctx.Pipe(duplex=False)
    process = ctx.Process(target=_check_soundness, args=(sender, net, initial, final), daemon=True)
    started = perf_counter()
    terminated = False
    with receiver, sender:
        try:
            process.start()
            sender.close()
            if receiver.poll(timeout):
                outcome, diagnostics = receiver.recv()
            else:
                outcome, diagnostics = "TIMEOUT", f"PM4Py exceeded {timeout:g} s"
        except (OSError, EOFError, RuntimeError) as error:
            outcome, diagnostics = "ERROR", f"{type(error).__name__}: {error}"
        finally:
            if process.pid is not None:
                process.join(0.2)
                if process.is_alive():
                    process.terminate()
                    process.join()
                    terminated = True
            process.close()
    return {"outcome": outcome, "diagnostics": diagnostics,
            "terminated": terminated, "seconds": perf_counter() - started}


def projection(log: EventLog, limit: int) -> EventLog:
    traces = []
    for trace in islice(log, limit or len(log)):
        if trace:
            traces.append(Trace(
                [Event({"concept:name": event["concept:name"]}) for event in trace],
                attributes={"concept:name": trace.attributes["concept:name"]},
            ))
    return EventLog(traces)


def experiment(log: EventLog, algorithm: str, noise: float | None, timeout: float) -> dict:
    started = perf_counter()
    if algorithm == "Alpha Miner":
        net, initial, final = pm4py.discover_petri_net_alpha(log)
    elif algorithm == "Inductive Miner":
        net, initial, final = pm4py.discover_petri_net_inductive(log, noise_threshold=noise, multi_processing=False)
    else:
        net, initial, final = pm4py.discover_petri_net_heuristics(log, dependency_threshold=0.5)
    discovery_seconds = perf_counter() - started

    graph = nx.DiGraph()
    graph.add_nodes_from(net.places | net.transitions)
    graph.add_edges_from((arc.source, arc.target) for arc in net.arcs)
    sources = [place for place in net.places if graph.in_degree(place) == 0]
    sinks = [place for place in net.places if graph.out_degree(place) == 0]
    workflow_net = len(sources) == len(sinks) == 1 and (
        (nx.descendants(graph, sources[0]) | {sources[0]})
        & (nx.ancestors(graph, sinks[0]) | {sinks[0]}) == set(graph)
    )
    started = perf_counter()
    soundness = check_soundness(net, initial, final, timeout)
    scores = {
        "fitness": pm4py.fitness_token_based_replay(log, net, initial, final)["log_fitness"],
        "precision": pm4py.precision_token_based_replay(log, net, initial, final),
        "generalization": pm4py.generalization_tbr(log, net, initial, final),
        "simplicity": pm4py.simplicity_petri_net(net, initial, final),
    }
    evaluation_seconds = perf_counter() - started
    mean_degree = 2 * len(net.arcs) / len(graph)
    manual_simplicity = 1 / (1 + max(mean_degree - 2, 0))
    assert isclose(scores["simplicity"], manual_simplicity, rel_tol=0, abs_tol=1e-12)
    return {
        "algorithm": algorithm, "noise_threshold": noise, "cases": len(log),
        "events": sum(map(len, log)), "activities": len({event["concept:name"] for trace in log for event in trace}),
        "places": len(net.places), "labeled": sum(t.label is not None for t in net.transitions),
        "silent": sum(t.label is None for t in net.transitions), "arcs": len(net.arcs),
        "initial_tokens": sorted(initial.values()), "final_tokens": sorted(final.values()),
        "workflow_net": workflow_net, "source_places": len(sources), "sink_places": len(sinks),
        "discovery_seconds": discovery_seconds, "evaluation_seconds": evaluation_seconds,
        "soundness": soundness, **scores, "manual_simplicity": manual_simplicity, "mean_degree": mean_degree,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xes", type=Path, help="Sepsis XES")
    parser.add_argument("output", type=Path, help="Audit output JSON")
    parser.add_argument("--bpic17", type=Path, help="Optional independently parsed BPIC17 XES")
    parser.add_argument("--timeout", type=float, default=60.0, help="Soundness limit in seconds")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    if pm4py.__version__ != "2.7.23.13":
        parser.error(f"Expected PM4Py 2.7.23.13, found {pm4py.__version__}")
    parsed = pm4py.read_xes(
        str(args.xes.resolve()), variant="iterparse", return_legacy_log_object=True,
        timestamp_sort=False, show_progress_bar=False,
    )
    report = {"pm4py": pm4py.__version__, "soundness_timeout": args.timeout,
              "xes": xml_audit(args.xes, parsed), "experiments": {}}
    full, subset = projection(parsed, 0), projection(parsed, 10)
    cases = (
        ("alpha_full", full, "Alpha Miner", None),
        ("inductive_full", full, "Inductive Miner", 0.0),
        ("inductive_010", full, "Inductive Miner", 0.10),
        ("inductive_020", full, "Inductive Miner", 0.20),
        ("inductive_030", full, "Inductive Miner", 0.30),
        ("inductive_050", full, "Inductive Miner", 0.50),
        ("alpha_subset", subset, "Alpha Miner", None),
        ("inductive_subset", subset, "Inductive Miner", 0.0),
        ("heuristics_subset", subset, "Heuristics Miner", None),
    )
    for tag, log, algorithm, noise in cases:
        report["experiments"][tag] = experiment(log, algorithm, noise, args.timeout)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(tag, report["experiments"][tag]["soundness"]["outcome"], flush=True)
    if args.bpic17:
        report["bpic17"] = xml_audit(args.bpic17)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
