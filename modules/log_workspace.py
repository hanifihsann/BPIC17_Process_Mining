"""Case-level selection and process statistics for any validated XES event log."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from gzip import open as gzip_open
from itertools import pairwise
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree.ElementTree import iterparse

import pandas as pd
import pm4py
from pm4py.objects.log.obj import EventLog, Trace


RULE_TYPES = {
    "contains": "Mengandung aktivitas",
    "excludes": "Tidak mengandung aktivitas",
    "start": "Dimulai dengan",
    "end": "Diakhiri dengan",
    "direct": "Langsung diikuti",
    "eventual": "Diikuti dalam trace",
    "time": "Event pada rentang tanggal",
    "duration": "Durasi case",
    "event_attribute": "Atribut event sama dengan",
    "trace_attribute": "Atribut trace sama dengan",
    "activity_prefix": "Prefix aktivitas (pilih event)",
    "lifecycle": "Lifecycle transition (pilih event)",
    "trace_number": "Rentang numerik atribut case",
    "start_local_date": "Tanggal mulai case (zona waktu asli)",
    "top_variants": "Varian teratas",
}


@dataclass(frozen=True, slots=True)
class FilterRule:
    kind: str
    values: tuple[str, ...]

    @property
    def label(self) -> str:
        if self.kind == "variant":
            return "Varian persis · " + " → ".join(self.values)
        return RULE_TYPES[self.kind] + " · " + " → ".join(self.values)


def _utc(value) -> datetime:
    if not isinstance(value, datetime):
        value = pd.Timestamp(value)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _bounds(values: tuple[str, ...], parse: Callable) -> tuple:
    low, high = map(parse, values)
    if low > high:
        raise ValueError("Batas bawah harus lebih kecil atau sama dengan batas atas.")
    return low, high


def _compile(rule: FilterRule, variants: Counter) -> Callable[[Trace, tuple[str, ...]], bool]:
    kind, values = rule.kind, rule.values
    if kind in {"contains", "excludes", "start", "end"}:
        (activity,) = values
        if not activity:
            raise ValueError("Pilih aktivitas untuk aturan ini.")
        if kind == "contains":
            return lambda trace, names: activity in names
        if kind == "excludes":
            return lambda trace, names: activity not in names
        if kind == "start":
            return lambda trace, names: bool(names) and names[0] == activity
        return lambda trace, names: bool(names) and names[-1] == activity
    if kind == "direct":
        return lambda trace, names: values in pairwise(names)
    if kind == "eventual":
        first, second = values

        def follows(trace: Trace, names: tuple[str, ...]) -> bool:
            return first in names and second in names[names.index(first) + 1:]

        return follows
    if kind == "time":
        low, high = _bounds(values, date.fromisoformat)
        return lambda trace, names: any(
            low <= _utc(event["time:timestamp"]).date() <= high for event in trace
        )
    if kind == "start_local_date":
        low, high = _bounds(values, date.fromisoformat)
        return lambda trace, names: bool(trace) and low <= local_event_date(trace[0]) <= high
    if kind == "duration":
        low, high = _bounds(values, float)
        if low < 0 or not isfinite(low) or not isfinite(high):
            raise ValueError("Batas durasi harus berupa jumlah hari yang finite dan tidak negatif.")
        return lambda trace, names: bool(trace) and low <= _duration_days(trace) <= high
    if kind in {"event_attribute", "trace_attribute"}:
        key, wanted = values

        def matches(attributes) -> bool:
            return key in attributes and attributes[key] is not None and str(attributes[key]) == wanted

        if kind == "trace_attribute":
            return lambda trace, names: matches(trace.attributes)
        return lambda trace, names: any(matches(event) for event in trace)
    if kind == "variant":
        return lambda trace, names: names == values
    if kind == "top_variants":
        limit = int(values[0])
        if limit < 1:
            raise ValueError("Jumlah varian harus lebih besar dari nol.")
        top = set(sorted(variants, key=lambda sequence: (-variants[sequence], sequence))[:limit])
        return lambda trace, names: names in top
    if kind == "trace_number":
        key, lower, upper = values
        low, high = _number(lower), _number(upper)
        if low is None or high is None or low > high:
            raise ValueError("Masukkan batas numerik yang valid dan berurutan.")

        def within(trace: Trace, names: tuple[str, ...]) -> bool:
            value = _number(trace.attributes.get(key))
            return value is not None and low <= value <= high

        return within
    raise ValueError(f"Jenis filter tidak dikenal: {kind}")


def filter_cases(log: EventLog, rules: tuple[FilterRule, ...]) -> EventLog:
    """Project requested events first, then select traces from that projection."""
    if not rules:
        return log
    event_rules = tuple(rule for rule in rules if rule.kind in {"activity_prefix", "lifecycle"})
    case_rules = tuple(rule for rule in rules if rule not in event_rules)
    if event_rules:
        log = _select_events(log, event_rules)
    variants = variant_frequencies(log) if any(rule.kind == "top_variants" for rule in case_rules) else Counter()
    predicates = tuple(_compile(rule, variants) for rule in case_rules)
    needs_names = any(rule.kind in {"contains", "excludes", "start", "end", "direct", "eventual",
                                   "variant", "top_variants"} for rule in case_rules)
    selected = []
    for trace in log:
        names = _sequence(trace) if needs_names else ()
        if all(matches(trace, names) for matches in predicates):
            selected.append(trace)
    return _with_traces(log, selected)


def _with_traces(log: EventLog, traces) -> EventLog:
    return EventLog(
        traces, attributes=log.attributes.copy(), extensions=log.extensions.copy(),
        omni_present=log.omni_present.copy(), classifiers=log.classifiers.copy(), properties=log.properties.copy(),
    )


def _number(value) -> Decimal | None:
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def _select_events(log: EventLog, rules: tuple[FilterRule, ...]) -> EventLog:
    prefixes = [rule.values[0] for rule in rules if rule.kind == "activity_prefix"]
    lifecycles = {rule.values[0].strip().casefold() for rule in rules if rule.kind == "lifecycle"}
    selected = []
    for trace in log:
        events = [event for event in trace
                  if all(event["concept:name"].startswith(prefix) for prefix in prefixes)
                  and (not lifecycles or lifecycles == {str(event.get("lifecycle:transition", "")).strip().casefold()})]
        if events:
            selected.append(Trace(events, attributes=trace.attributes.copy(), properties=trace.properties.copy()))
    return _with_traces(log, selected)


def _sequence(trace: Trace) -> tuple[str, ...]:
    return tuple(event["concept:name"] for event in trace)


def variant_frequencies(log: EventLog) -> Counter[tuple[str, ...]]:
    return Counter(_sequence(trace) for trace in log if trace)


def local_event_date(event) -> date:
    value = event["time:timestamp"]
    return value.date() if isinstance(value, datetime) else pd.Timestamp(value).date()


def restore_xes_offsets(log: EventLog, path: Path) -> EventLog:
    """Recover written local timestamps without mutating the PM4Py source log."""
    open_file = gzip_open if path.name.casefold().endswith(".gz") else open
    with open_file(path, "rb") as stream:
        elements = iterparse(stream, events=("start", "end"))
        _, root = next(elements)
        traces = []
        for action, node in elements:
            if action != "end" or node.tag.rsplit("}", 1)[-1] != "trace":
                continue
            if len(traces) >= len(log):
                raise ValueError("Isi XES berubah. Impor ulang file sumber.")
            trace = log[len(traces)]
            event_nodes = []
            case_id = None
            for child in node:
                if child.tag.rsplit("}", 1)[-1] == "event":
                    event_nodes.append(child)
                elif child.get("key") == "concept:name":
                    case_id = child.get("value")
            if case_id != str(trace.attributes["concept:name"]) or len(event_nodes) != len(trace):
                raise ValueError("Isi XES berubah. Impor ulang file sumber.")
            events = []
            for original, event_node in zip(trace, event_nodes, strict=True):
                raw = next((item.get("value") for item in event_node if item.get("key") == "time:timestamp"), None)
                if raw is None:
                    raise ValueError("Timestamp asli tidak tersedia pada XES.")
                local = datetime.fromisoformat(raw)
                if _utc(local) != _utc(original["time:timestamp"]):
                    raise ValueError("Timestamp XES berubah. Impor ulang file sumber.")
                event = original.__copy__()
                event["time:timestamp"] = local if local.tzinfo is not None else _utc(local)
                events.append(event)
            traces.append(Trace(events, attributes=trace.attributes.copy(), properties=trace.properties.copy()))
            root.remove(node)
        if len(traces) != len(log):
            raise ValueError("Jumlah trace XES berubah. Impor ulang file sumber.")
    return _with_traces(log, traces)


def _duration_days(trace: Trace) -> float:
    return (_utc(trace[-1]["time:timestamp"]) - _utc(trace[0]["time:timestamp"])).total_seconds() / 86400


@dataclass(frozen=True, slots=True)
class Relation:
    source: str
    target: str
    frequency: int
    mean_wait_seconds: float | None


@dataclass(frozen=True, slots=True)
class Variant:
    sequence: tuple[str, ...]
    cases: int
    mean_days: float
    example_case: str


@dataclass(frozen=True, slots=True)
class ProcessProfile:
    activities: Counter[str]
    starts: Counter[str]
    ends: Counter[str]
    mean_positions: dict[str, float]
    relations: tuple[Relation, ...]
    variants: tuple[Variant, ...]


def profile_log(log: EventLog) -> ProcessProfile:
    """Count DFG connections and activity sequences without sorting or deduplicating events."""
    activities, starts, ends, positions = Counter(), Counter(), Counter(), Counter()
    relations, timed_relations, wait_totals = Counter(), Counter(), Counter()
    variants = Counter()
    variant_days = Counter()
    case_example = {}
    for trace in log:
        if not trace:
            continue
        names = _sequence(trace)
        activities.update(names)
        starts[names[0]] += 1
        ends[names[-1]] += 1
        scale = max(len(names) - 1, 1)
        for index, name in enumerate(names):
            positions[name] += index / scale
        times = (_utc(event["time:timestamp"]) for event in trace)
        for names_pair, (earlier, later) in zip(pairwise(names), pairwise(times), strict=True):
            relations[names_pair] += 1
            wait = (later - earlier).total_seconds()
            if wait >= 0:
                timed_relations[names_pair] += 1
                wait_totals[names_pair] += wait
        variants[names] += 1
        variant_days[names] += _duration_days(trace)
        case_example.setdefault(names, trace.attributes["concept:name"])
    return ProcessProfile(
        activities, starts, ends, {name: positions[name] / count for name, count in activities.items()},
        tuple(
            Relation(
                source, target, count,
                wait_totals[source, target] / timed_relations[source, target]
                if timed_relations[source, target] else None,
            )
            for (source, target), count in sorted(relations.items(), key=lambda item: (-item[1], item[0]))
        ),
        tuple(
            Variant(names, count, variant_days[names] / count, case_example[names])
            for names, count in sorted(variants.items(), key=lambda item: (-item[1], item[0]))
        ),
    )


def export_xes(log: EventLog, path: Path) -> Path:
    """Publish the working log after PM4Py finishes writing the XES file."""
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, suffix=".xes", delete=False) as stream:
            temporary = Path(stream.name)
        pm4py.write_xes(log, str(temporary), variant_str="line_by_line", show_progress_bar=False)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return path
