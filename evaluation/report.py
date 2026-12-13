"""Write a stable per-question export, grouped statistics and triage records."""

import csv
from pathlib import Path
from collections import Counter
from statistics import mean

from regulens.retrieval_data import write_json

from .efficiency import summarize
from .metrics import coverage_summary, ratio
from .ragas_eval import metric_outcomes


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
    return {name: {"cases": len(items), "metrics": aggregate(items), "efficiency": summarize(items),
                   "judge_metrics": metric_outcomes(items),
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
        efficiency = ["agent_wall_ms", "llm_calls", "retriever_calls", "retrieval_cache_hits"]
        tokens = ["input_tokens_reported", "output_tokens_reported", "total_tokens_reported"]
        metrics = sorted({key for row in evaluated for key in row["metrics"]})
        writer = csv.DictWriter(stream, keys + efficiency + tokens + metrics)
        writer.writeheader()
        for row in evaluated:
            writer.writerow({**{key: row[key] for key in keys},
                             **{key: row["efficiency"][key] for key in efficiency},
                             **{f"{key}_tokens_reported": row["efficiency"]["tokens"][key]["sum"]
                                for key in ("input", "output", "total")},
                             **{key: value["value"] for key, value in row["metrics"].items()}})
    lines = ["# ReguLens evaluation", "", f"Source dataset `{manifest['source_dataset']['dataset_version']}`",
             f"Scoring dataset `{manifest['scoring_dataset']['dataset_version']}` · split `{manifest['split']}`",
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
    overall = groups["overall"]
    summary = overall["efficiency"]
    latency = summary["agent_wall_latency_ms"]
    lines += ["", "## Efficiency", "",
              "| Measurement | Mean per measured question | Measured / selected |",
              "| --- | ---: | ---: |"]

    def display(value):
        return f"{value:.4g}" if value is not None else "—"

    measurements = {**summary["usage_per_question"], "agent_wall_latency_ms": latency,
                    **{f"{field}_tokens_complete": record["complete_per_question"]
                       for field, record in summary["tokens"].items()}}
    for name, record in measurements.items():
        lines.append(f"| {name} | {display(record['mean'])} | {record['measured']} / {record['eligible']} |")
    lines += ["", f"Agent wall clock P50 {display(latency['p50'])} ms · P95 {display(latency['p95'])} ms.",
              "", "| Token field | Measured / recorded Agent LLM calls |", "| --- | ---: |"]
    for name, record in summary["tokens"].items():
        coverage = record["call_coverage"]
        lines.append(f"| {name} | {coverage['numerator']} / {coverage['denominator']} |")
    lines += ["", "| Node | Visits | Mean ms | Timed visits | LLM calls | Retriever calls |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for node, record in summary["nodes"].items():
        duration = record["latency_ms"]
        lines.append(f"| {node} | {record['visits']} | {display(duration['mean'])} | {duration['measured']} | "
                     f"{display(record['llm_calls']['sum'])} | {display(record['retriever_calls']['sum'])} |")
    lines += ["", "| Retry metric | Numerator / opportunities | Measured / selected questions |",
              "| --- | ---: | ---: |"]
    for name, record in summary["retries"].items():
        lines.append(f"| {name} | {record['numerator']} / {record['denominator']} | "
                     f"{record['measured_cases']} / {record['selected_cases']} |")
    lines += ["", "## Judge metric availability", "", "| Metric | Successful / attempted | Skipped | Undispatched |",
              "| --- | ---: | ---: | ---: |"]
    for name, record in overall["judge_metrics"].items():
        lines.append(f"| {name} | {record['successes']} / {record['attempted']} | "
                     f"{sum(record['skips'].values())} | {record['not_dispatched']} |")
    lines += ["", "Per-question results and triage include the raw trace via `observations.json` and `bad_cases.json`."]
    (directory / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
