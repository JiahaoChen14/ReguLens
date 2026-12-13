"""Validate and bind immutable Stage 05 and newer observations."""

import json
from hashlib import sha256

from .dataset import Case, Rebinding
from .generation import generation_observation
from .settings import case_digest


STAGES = ("retrieval", "planning", "coverage", "corrective", "cross_reference", "generation", "citation", "refusal")
STAGE_FIELDS = {
    "retrieval": {"retrieval.hits": list, "retrieval.metrics": dict},
    "planning": {"agent.sub_queries": list, "expansion": (dict, type(None))},
    "coverage": {"agent.coverage_assessments": list},
    "corrective": {"agent.coverage_assessments": list, "corrective": (dict, type(None))},
    "cross_reference": {"agent.cross_reference_chunks": list, "cross_reference": list},
    "generation": {"agent.answer": str, "agent.claims": list, "agent.citations": list,
                   "agent.verification_result": dict, "agent.merged_chunks": list, "generation_context": list},
    "citation": {"agent.claims": list, "agent.citations": list},
    "refusal": {"agent.answer": str, "agent.claims": list},
}


def require(record, fields, label):
    for path, kind in fields.items():
        value = record
        for part in path.split("."):
            if not isinstance(value, dict) or part not in value:
                raise ValueError(f"{label}: missing {path}")
            value = value[part]
        if not isinstance(value, kind):
            raise ValueError(f"{label}: invalid {path}")


def validate_stages(row, stages, version):
    label = f"Replay case {row['question_id']}"
    require(row, {"errors": dict}, label)
    if stages - {"retrieval"}:
        require(row, {"agent.status": str, "agent.execution_trace": list}, label)
        state = row["agent"]
        if state["status"] in {"error", "running"}:
            raise ValueError(f"{label}: Agent did not complete ({state['status']})")
        for index, event in enumerate(state["execution_trace"]):
            require(event, {"node": str}, f"{label} trace[{index}]")
        if stages & {"generation", "citation", "refusal"} and (
            state.get("retrieval_only") or state["status"] == "retrieval_complete"
        ):
            raise ValueError(f"{label}: requested answer stage requires a full Agent run")
    for stage in sorted(stages):
        stage_label = f"{label} [{stage}]"
        require(row, STAGE_FIELDS[stage], stage_label)
        if stage == "retrieval":
            for hit in row["retrieval"]["hits"]:
                require(hit, {"chunk_id": str}, stage_label)
        elif stage in {"planning", "corrective"}:
            key = "expansion" if stage == "planning" else stage
            fields = ({"original": list, "first_batches": list, "initial_plans": dict} if stage == "planning"
                      else {"before_ids": list, "after_ids": list, "rewrites": list,
                            "resolved_targets": list, "final_coverage": list})
            if row[key] is not None:
                require(row[key], fields, stage_label)
            elif any(event["node"] == "retrieve" and event.get("retrieved_chunks")
                     for event in row["agent"]["execution_trace"]):
                raise ValueError(f"{stage_label}: missing applicable {key} observations")
        elif stage == "cross_reference":
            for item in row[stage]:
                require(item, {"before_ids": list, "after_ids": list, "edges": list}, stage_label)
        elif stage == "generation":
            if version == 2:
                require(row, {"generation_attempts": list, "generation_context_source": str}, stage_label)
                try:
                    measured = generation_observation(row["agent"])
                except (ValueError, KeyError, TypeError) as exc:
                    raise ValueError(f"{stage_label}: invalid actual generation input ({exc})") from exc
                for key, value in measured.items():
                    if row[key] != value:
                        raise ValueError(f"{stage_label}: {key} disagrees with the Agent trace")
            if row["agent"]["status"] == "answered" and not row["generation_context"]:
                raise ValueError(f"{stage_label}: answered case is missing its generation evidence")
            for item in row["generation_context"]:
                require(item, {"chunk_id": str, "excerpts": list}, stage_label)


def load_replay(payload, snapshot, selected, requested_stages, release, authorization=None):
    try:
        source = json.loads(payload)
    except (UnicodeError, ValueError) as exc:
        raise ValueError("Replay requires a single observations.json document") from exc
    require(source, {"complete": bool, "manifest": dict, "cases": list}, "Replay envelope")
    version = source.get("schema_version", 1)
    if version not in (1, 2):
        raise ValueError(f"Unsupported observations schema version: {version}")
    if not source["complete"]:
        raise ValueError("Replay observations are incomplete")
    manifest = source["manifest"]
    require(manifest, {"knowledge_snapshot": dict, "stages": list, "retrieval.cutoffs": list,
                       "dataset_version": str, "dataset_sha256": str, "started_at_utc": str}, "Replay manifest")
    if manifest["knowledge_snapshot"] != snapshot:
        raise ValueError("Replay knowledge snapshot mismatch with the active frozen snapshot")
    if not manifest["retrieval"]["cutoffs"] or any(type(k) is not int or k < 1 for k in manifest["retrieval"]["cutoffs"]):
        raise ValueError("Replay manifest has invalid retrieval cutoffs")
    if any(not isinstance(stage, str) for stage in manifest["stages"]):
        raise ValueError("Replay manifest has invalid collected stages")
    collected = set(manifest["stages"])
    stages = requested_stages or collected
    if not stages or not stages <= collected.intersection(STAGES):
        raise ValueError(f"Replay has empty, unknown or uncollected requested stages: "
                         f"{', '.join(sorted(stages - collected.intersection(STAGES)))}")
    indexed = {}
    for row in source["cases"]:
        require(row, {"question_id": str, "case_sha256": str}, "Replay case")
        case_id = row["question_id"]
        if case_id in indexed:
            raise ValueError(f"Replay duplicate case ID: {case_id}")
        indexed[case_id] = row
    source_hash = sha256(payload).hexdigest()
    approval = Rebinding.model_validate_json(authorization) if authorization is not None else None
    if approval and (approval.source_observations_sha256 != source_hash
                     or approval.scoring_dataset_sha256 != release.sha256):
        raise ValueError("Rebinding authorization must identify the exact observations and scoring dataset SHA-256")
    rows, rebound = [], set()
    for case in selected:
        case_id = case.question_id
        if case_id not in indexed:
            raise ValueError(f"Replay missing selected case ID: {case_id}")
        row = indexed[case_id]
        original, target = row["case_sha256"], case_digest(case)
        if "expected" in row:
            annotation = row["expected"]
            if isinstance(annotation, dict) and annotation.get("document_version") == "001.001":
                annotation = {**annotation, "document_version": "001.001.0"}
            if case_digest(Case.model_validate(annotation)) != original:
                raise ValueError(f"Replay case {case_id}: stored Gold semantic digest disagrees with expected")
        if original != target:
            link = approval.cases.get(case_id) if approval else None
            if not link or (link.original_case_sha256, link.scoring_case_sha256) != (original, target):
                raise ValueError(f"Replay case {case_id}: Gold semantic digest mismatch ({original} != {target})")
            expected = row.get("expected", {})
            if case.split != "dev" or any(expected.get(key) != getattr(case, key) for key in
                                          ("question_id", "question", "split", "query_language",
                                           "question_group_id", "upstream_question_id")):
                raise ValueError(f"Rebinding case {case_id} requires the original development question identity")
            rebound.add(case_id)
        validate_stages(row, stages, version)
        rows.append(row)
    if approval and rebound != approval.cases.keys():
        raise ValueError("Rebinding authorization must list exactly the selected cases with changed Gold")
    return manifest, stages, rows, indexed, version, source_hash
