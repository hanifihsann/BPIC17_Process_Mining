"""Compare reachable behavior of Petri nets mined from the same event log."""

from collections import defaultdict, deque
from dataclasses import dataclass
from itertools import combinations, product

from pm4py.objects.petri_net import semantics

from modules.process_discovery import DiscoveredModel


MARKING_LIMIT = 3000


@dataclass(frozen=True, slots=True)
class ActivityRelation:
    first: str
    second: str
    relation: str


@dataclass(frozen=True, slots=True)
class ActivityAnalysis:
    pairs: tuple[ActivityRelation, ...]
    jointly_enabled: bool
    truncated: bool


def activity_relations(model: DiscoveredModel, labels: tuple[str, ...]) -> ActivityAnalysis:
    """Check reachable ordering and simultaneous enabling, with a marking limit."""
    predecessors = defaultdict(set)
    seen = {model.initial}
    pending = deque([model.initial])
    parallel = set()
    starts_by_label = defaultdict(set)
    ends_by_label = defaultdict(set)
    present = {transition.label for transition in model.net.transitions}
    truncated = False
    jointly_enabled = False
    while pending:
        marking = pending.popleft()
        enabled = semantics.enabled_transitions(model.net, marking)
        focus = [transition for transition in enabled if transition.label in labels]
        if not jointly_enabled:
            by_label = [[transition for transition in focus if transition.label == label] for label in labels]
            jointly_enabled = any(_jointly_enabled(marking, *selection) for selection in product(*by_label))
        for first, second in combinations(focus, 2):
            if first.label != second.label and _jointly_enabled(marking, first, second):
                parallel.add(frozenset((first.label, second.label)))
        for transition in enabled:
            target = semantics.execute(transition, model.net, marking)
            if transition.label in labels:
                starts_by_label[transition.label].add(marking)
            if target not in seen:
                if len(seen) == MARKING_LIMIT:
                    truncated = True
                    continue
                seen.add(target)
                pending.append(target)
            if transition.label in labels:
                ends_by_label[transition.label].add(target)
            predecessors[target].add(marking)

    def prior_markings(label):
        visited = set(starts_by_label[label])
        pending = deque(visited)
        while pending:
            for predecessor in predecessors[pending.popleft()] - visited:
                visited.add(predecessor)
                pending.append(predecessor)
        return visited

    can_reach = {label: prior_markings(label) for label in labels}
    results = []
    for first, second in combinations(labels, 2):
        forward = bool(ends_by_label[first] & can_reach[second])
        backward = bool(ends_by_label[second] & can_reach[first])
        if {first, second} - present:
            relation = "Label tidak lengkap pada net"
        elif frozenset((first, second)) in parallel:
            relation = "Paralel · keduanya dapat aktif bersama"
        elif forward and backward:
            relation = "Kedua urutan ditemukan"
        elif forward:
            relation = f"{first} → {second}"
        elif backward:
            relation = f"{second} → {first}"
        else:
            relation = "Belum ada urutan bersama" if truncated else "Tidak tercapai dalam satu lintasan"
        results.append(ActivityRelation(first, second, relation))
    return ActivityAnalysis(tuple(results), jointly_enabled, truncated)


def _jointly_enabled(marking, *transitions) -> bool:
    required = defaultdict(int)
    for transition in transitions:
        for arc in transition.in_arcs:
            required[arc.source] += arc.weight
    return all(marking[place] >= weight for place, weight in required.items())
