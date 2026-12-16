"""Reusable filter recipes and live evidence for the BPIC2012 practical exam."""

from dataclasses import dataclass
from datetime import date

from pm4py.objects.log.obj import EventLog

from modules.log_workspace import FilterRule, local_event_date


SUBLOG_NAME = "BPIC2012_A.xes"
FOCUS_ACTIVITIES = ("A_APPROVED", "A_REGISTERED", "A_ACTIVATED")


@dataclass(frozen=True, slots=True)
class Exercise:
    title: str
    rules: tuple[FilterRule, ...]


EXERCISES = {
    "A.1": Exercise("Aktivitas A_", (FilterRule("activity_prefix", ("A_",)),)),
    "A.2": Exercise("Lifecycle COMPLETE", (FilterRule("lifecycle", ("COMPLETE",)),)),
    "A.3": Exercise("AMOUNT_REQ 10.000–20.000", (FilterRule("trace_number", ("AMOUNT_REQ", "10000", "20000")),)),
    "A.4": Exercise("Case dengan A_APPROVED", (FilterRule("contains", ("A_APPROVED",)),)),
    "A.5": Exercise("A_SUBMITTED sampai A_DECLINED", (FilterRule("start", ("A_SUBMITTED",)),
                                                     FilterRule("end", ("A_DECLINED",)))),
    "A.6": Exercise("Mulai November 2011 · zona asli", (FilterRule("start_local_date", ("2011-11-01", "2011-11-30")),)),
    "A.7": Exercise("Lima varian teratas", (FilterRule("top_variants", ("5",)),)),
}


@dataclass(frozen=True, slots=True)
class Evidence:
    summary: str
    values: tuple
    case_ids: bool = True


def available_exercises(file_name: str, activities: set[str], trace_attributes: list[str]) -> tuple[str, ...]:
    if file_name.casefold() == SUBLOG_NAME.casefold() and {"A_SUBMITTED", "A_DECLINED"} <= activities and all(
        activity.startswith("A_") for activity in activities
    ):
        return ("A.5",)
    if {"A_SUBMITTED", "A_APPROVED", "A_DECLINED", "O_ACCEPTED"} <= activities and "AMOUNT_REQ" in trace_attributes:
        return tuple(code for code in EXERCISES if code != "A.5")
    return ()


def analyze_exercise(code: str, source: EventLog, selected: EventLog) -> Evidence:
    if code == "A.2":
        original = {event["concept:name"] for trace in source for event in trace}
        remaining = {event["concept:name"] for trace in selected for event in trace}
        missing = tuple(sorted(original - remaining))
        return Evidence(f"{len(missing):,} aktivitas hilang setelah filter COMPLETE.", missing, False)

    target, description = {
        "A.1": ("A_CANCELLED", "mengandung A_CANCELLED"),
        "A.3": ("A_APPROVED", "mengandung A_APPROVED"),
        "A.4": ("O_ACCEPTED", "tanpa O_ACCEPTED"),
        "A.5": ("A_PREACCEPTED", "mengandung A_PREACCEPTED"),
        "A.6": ("", "memiliki event setelah November 2011"),
        "A.7": ("A_DECLINED", "mengandung A_DECLINED"),
    }[code]
    matches = []
    for trace in selected:
        if code == "A.6":
            qualifies = any(local_event_date(event) >= date(2011, 12, 1) for event in trace)
        else:
            contains = any(event["concept:name"] == target for event in trace)
            qualifies = not contains if code == "A.4" else contains
        if qualifies:
            matches.append(trace.attributes["concept:name"])

    summary = f"{len(matches):,} dari {len(selected):,} case {description}."
    if code in {"A.3", "A.7"}:
        percentage = f"{len(matches) / len(selected):.2%}" if selected else "N/A"
        summary = f"{percentage} · {summary}"
    return Evidence(summary, tuple(matches))
