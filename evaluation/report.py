"""Write a stable per-question export, grouped statistics and triage records."""

import csv
from pathlib import Path
from collections import Counter
from statistics import mean

from regulens.retrieval_data import write_json

from .metrics import coverage_summary, ratio


def aggregate(rows):
    keys = sorted({key for row in rows for key in row["metrics"]})
    summary = {}
    for key in keys:
        measured = [row["metrics"][key] for row in rows
                    if key in row["metrics"] and row["metrics"][key]["value"] is not None]
        pooled = ratio(sum(s["numerator"] for s in measured), sum(s["denominator"] for s in measured))
        summary[key] = {**pooled, "cases": len(measured),
                        "case_mean": mean(s["value"] for s in measured) if measured else None}
    return summary


def grouped(rows):
    groups = {"overall": rows}
    for row in rows:
        for key in ("query_language", "hop_type", "question_type"):
            groups.setdefault(f"{key}/{row[key]}", []).append(row)
    return {name: {"cases": len(items), "metrics": aggregate(items),
                   "coverage": coverage_summary([(v["expected_coverage"], v["actual_coverage"])
                                                 for row in items for v in row.get("coverage", [])])}
            for name, items in groups.items()}


def export(directory: Path, manifest, raw, evaluated):
    groups = grouped(evaluated)
    by_id = {record["question_id"]: record for record in raw}
    bad = [{**by_id[row["question_id"]], "evaluation": row} for row in evaluated if row["errors"]]
    write_json(directory / "manifest.json", manifest)
    write_json(directory / "results.json", {"manifest": manifest, "groups": groups, "cases": evaluated})
    write_json(directory / "bad_cases.json", bad)
    with (directory / "cases.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        keys = ["question_id", "question_group_id", "query_language", "hop_type", "question_type", "status", "errors"]
        metrics = sorted({key for row in evaluated for key in row["metrics"]})
        writer = csv.DictWriter(stream, keys + metrics)
        writer.writeheader()
        for row in evaluated:
            writer.writerow({**{key: row[key] for key in keys},
                             **{key: value["value"] for key, value in row["metrics"].items()}})
    lines = ["# ReguLens Stage 05", "", f"Dataset `{manifest['dataset_version']}` · split `{manifest['split']}`",
             f"Run kind `{manifest['kind']}` · {len(evaluated)} rows · {len(bad)} triage rows.", ""]
    statuses = Counter(row["status"] for row in evaluated)
    lines += ["| Observed status | Rows |", "| --- | ---: |"]
    lines += [f"| {status} | {count} |" for status, count in sorted(statuses.items())]
    lines.append("")
    for group, values in groups.items():
        lines.extend([f"## {group}", "", f"Cases {values['cases']}", ""])
        metrics = values["metrics"]
        if values["coverage"]["observations"]:
            metrics = metrics | {f"coverage_{k}": {**v, "case_mean": None, "cases": None}
                                 for k, v in values["coverage"]["scores"].items()}
        if metrics:
            lines += ["| Metric | Pooled | Numerator | Denominator | Case mean | Scored cases |",
                      "| --- | ---: | ---: | ---: | ---: | ---: |"]
            def fmt(value):
                return f"{value:.4g}" if value is not None else "—"
            lines.extend(f"| {key} | {fmt(val['value'])} | {fmt(val['numerator'])} | {fmt(val['denominator'])} | "
                         f"{fmt(val['case_mean'])} | {fmt(val['cases'])} |" for key, val in sorted(metrics.items()))
        else:
            lines.append("No eligible scores.")
        lines.append("")
    if manifest["kind"] == "draft_capture":
        lines += ["## Draft capture", "", "Development observations only. Human verification is pending.", ""]
    lines += ["## Evaluation availability", "", "| Module | Scored rows | Availability |",
              "| --- | ---: | --- |"]
    for stage in manifest["stages"]:
        states = [row["availability"].get(stage, "not observed") for row in evaluated]
        lines.append(f"| {stage} | {states.count('scored')} | {', '.join(sorted(set(states)))} |")
    lines += ["", "Per-question results and triage include the raw trace via `observations.json` and `bad_cases.json`."]
    (directory / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
