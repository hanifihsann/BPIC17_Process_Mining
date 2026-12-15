"""Compare two independently generated Stage 2 result files and write an audit CSV."""

import argparse
import csv
import json
from math import isclose
from pathlib import Path


METRICS = ("fitness", "precision", "generalization", "simplicity")
TOLERANCE = 5e-7


def compare(direct_report: dict, gui_report: dict) -> list[dict]:
    independent = direct_report["experiments"]
    gui = gui_report["experiments"]
    if set(independent) != set(gui):
        raise ValueError(f"Runs differ. Independent only {set(independent) - set(gui)}; GUI only {set(gui) - set(independent)}")
    rows = []
    for run, direct in independent.items():
        app = gui[run]
        metadata, diagram, evaluation = app["metadata"], app["diagram"], app["evaluation"]
        shape = (diagram["places"], diagram["visible_transitions"], diagram["silent_transitions"], diagram["arcs"])
        direct_shape = tuple(direct[key] for key in ("places", "labeled", "silent", "arcs"))
        selected_counts = tuple(metadata[key] for key in ("case_count", "event_count", "activity_count"))
        same_configuration = (
            app["name"] == direct["algorithm"]
            and metadata["pm4py_version"] == direct_report["pm4py"]
            and metadata["event_scope"] == "all" and not metadata["lifecycle_filtered"]
            and metadata["case_limit"] == (10 if run.endswith("_subset") else 0)
            and selected_counts == tuple(direct[key] for key in ("cases", "events", "activities"))
            and app["parameters"].get("noise_threshold") == direct["noise_threshold"]
            and (app["name"] != "Heuristics Miner" or app["parameters"].get("dependency_threshold") == 0.5)
        )
        marks_match = app["initial_tokens"] == direct["initial_tokens"] and app["final_tokens"] == direct["final_tokens"]
        values = [evaluation[key]["value"] for key in METRICS]
        same_scores = all(
            value is not None and isclose(value, direct[key], rel_tol=0, abs_tol=TOLERANCE)
            for key, value in zip(METRICS, values)
        )
        same_outcome = evaluation["soundness"]["outcome"] == direct["soundness"]["outcome"]
        row = {
            "run": run, "miner": app["name"], "pm4py": metadata["pm4py_version"],
            "xes_sha256": direct_report["xes"]["sha256"], "event_scope": metadata["event_scope"],
            "case_limit": metadata["case_limit"], "cases": selected_counts[0],
            "events": selected_counts[1], "activities": selected_counts[2],
            "noise_threshold": direct["noise_threshold"],
            "dependency_threshold": app["parameters"].get("dependency_threshold"),
            "gui_places": shape[0], "gui_labeled": shape[1], "gui_silent": shape[2], "gui_arcs": shape[3],
            "direct_places": direct_shape[0], "direct_labeled": direct_shape[1], "direct_silent": direct_shape[2],
            "direct_arcs": direct_shape[3], "direct_workflow_net": direct["workflow_net"],
            "direct_initial_tokens": json.dumps(direct["initial_tokens"]),
            "direct_final_tokens": json.dumps(direct["final_tokens"]), "markings_match": marks_match,
            "gui_soundness": evaluation["soundness"]["outcome"], "direct_soundness": direct["soundness"]["outcome"],
            "direct_soundness_seconds": direct["soundness"]["seconds"],
            "direct_child_terminated": direct["soundness"]["terminated"],
        }
        for key, value in zip(METRICS, values):
            row[f"gui_{key}"] = value
            row[f"direct_{key}"] = direct[key]
            row[f"abs_diff_{key}"] = abs(value - direct[key]) if value is not None else None
        row.update(
            manual_simplicity=direct["manual_simplicity"],
            gui_discovery_seconds=diagram["duration_seconds"], direct_discovery_seconds=direct["discovery_seconds"],
            gui_evaluation_seconds=app["evaluation_seconds"], direct_evaluation_seconds=direct["evaluation_seconds"],
            gui_timer_ticks=app["timer_ticks"], gui_max_timer_gap_seconds=app["max_timer_gap_seconds"],
            matched=same_configuration and marks_match and shape == direct_shape and same_scores and same_outcome,
        )
        rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("independent", type=Path)
    parser.add_argument("gui", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    direct = json.loads(args.independent.read_text(encoding="utf-8"))
    gui = json.loads(args.gui.read_text(encoding="utf-8"))
    rows = compare(direct, gui)
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    mismatched = [row["run"] for row in rows if not row["matched"]]
    print(f"{len(rows) - len(mismatched)}/{len(rows)} matched at absolute tolerance {TOLERANCE:g}")
    if mismatched:
        raise SystemExit(f"Results differ for {', '.join(mismatched)}")


if __name__ == "__main__":
    main()
