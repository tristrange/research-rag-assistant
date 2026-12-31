"""Frozen synthetic-only ablation. Plan and audit modes require no model calls."""

import argparse
import json
import os
import sys
import tempfile
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import monotonic
from unittest.mock import patch

from app import grounding as g
from app.grounding_evidence import _assemble_citation_context
from app.llm.telemetry import RuntimeSnapshot
from app.types import AnswerClaim
from scripts import frozen_preflight as frozen
from scripts import synthetic_repair as study
from scripts.clause_first_repair import _frozen_input, _ranges, repair_once
from scripts.split_cases import MATRIX, PROOF_CLAIM

PIN = RuntimeSnapshot(
    ollama_version="0.40.26", model_digests={study.MODEL: study.DIGEST}
)
FILES = (
    "docs/split-ablation.md",
    "scripts/split_ablation.py",
    "scripts/split_cases.py",
    "scripts/synthetic_cases.py",
    "scripts/synthetic_repair.py",
    "scripts/clause_first_repair.py",
    "scripts/frozen_preflight.py",
    "app/llm/ollama.py",
    "app/llm/errors.py",
    "app/llm/telemetry.py",
    "app/config.py",
    "app/types.py",
    "app/ingestion/chunking.py",
    "uv.lock",
)
type Schedule = list[tuple[frozen.Inputs, study.Trace, str]]


def proof_input(
    inputs: frozen.Inputs, initial: study.Trace, arm: str
) -> list[AnswerClaim]:
    _, entries = _frozen_input(inputs.question, inputs.sources, initial)
    return [
        AnswerClaim(
            text=PROOF_CLAIM,
            attribution="this_document_authors",
            citations=_assemble_citation_context(
                [
                    {"source_index": e["source_id"] - 1, "quote": e["quote"]}
                    for e in entries
                    if arm == "P" or e["evidence_id"] == 2
                ],
                inputs.sources,
            ),
        )
    ]


def execute(
    arm: str, inputs: frozen.Inputs, initial: study.Trace, trace: study.Trace
) -> list[AnswerClaim]:
    if arm == "O":
        return study.repair("A", inputs, initial, trace)
    if arm in ("F", "S"):
        return repair_once(
            inputs.question,
            inputs.sources,
            initial,
            trace=trace,
            mode="full" if arm == "F" else "split",
        )
    if arm not in ("P", "N"):
        raise ValueError("unexpected arm")
    evidence = proof_input(inputs, initial, arm)
    raw = g.generate_approved_proof_json(inputs.question, evidence, inputs.sources)
    trace.append({"stage": "proof_control", "evidence": evidence, "output": raw})
    g.ApprovedProof.model_validate(raw)
    return []


def plan() -> tuple[bytes, Schedule]:
    sources = [case.sources() for _, case, _ in MATRIX]
    corpus = sha256(frozen._encode(sources)).hexdigest()
    schedule: Schedule = []
    rows = []
    for i, (label, case, order) in enumerate(MATRIX, 1):
        inputs = frozen.Inputs(
            cases=[key for key, _, _ in MATRIX],
            matrix_ordinal=i,
            question=case.question,
            sources=sources[i - 1],
            corpus_sha256=corpus,
            runtime=PIN,
        )
        profile = frozen.capture(inputs)
        if any(profile[k] != v for k, v in frozen._CLAUSE_PROFILE.items()):
            raise ValueError("unexpected v49 profile")
        initial = study.rejection(case)
        _, catalogue = _frozen_input(case.question, inputs.sources, initial)
        if len(catalogue) != 2 or any(
            len(_ranges(e["quote"], "full")) != 1
            or len(_ranges(e["quote"], "split")) != 2
            for e in catalogue
        ):
            raise ValueError("expected two splittable sentences")
        rows.append(
            {
                "label": label,
                "case": asdict(case),
                "inputs": inputs.model_dump(),
                "initial": initial,
                "profile": profile,
                "order": order,
                "controls": {
                    a: proof_input(inputs, initial, a) for a in order if a in ("P", "N")
                },
            }
        )
        schedule.append((inputs, initial, order))
    raw = frozen._encode(
        {
            "python": sys.version,
            "rows": rows,
            "files": {
                p: sha256((study.ROOT / p).read_bytes()).hexdigest() for p in FILES
            },
        }
    )
    return raw, schedule


def audit(root: Path, raw: bytes, schedule: Schedule) -> None:
    """Check all bindings before semantic review. Never print model content."""
    if (root / "plan.json").read_bytes() != raw:
        raise ValueError("plan drift")
    hashes = []
    total = 0
    for inputs, _, order in schedule:
        for arm in order:
            prefix = f"{inputs.matrix_ordinal}-{arm}"
            result = (root / f"{prefix}.json").read_bytes()
            record = (root / f"{prefix}.provenance.json").read_bytes()
            if frozen.compare(inputs, 1, record, result):
                raise ValueError("invalid provenance")
            row = frozen._decode(result)
            count = len(row["calls"])
            requests = [root / f"{prefix}.call{i}.json" for i in range(1, count + 1)]
            before = frozen._decode((root / f"{prefix}.before.json").read_bytes())
            if (
                frozen._encode(before)
                != frozen._encode({**frozen.capture(inputs), "run_ordinal": 1})
                or row["arm"] != arm
                or row["ordinal"] != inputs.matrix_ordinal
                or row["plan_sha256"] != sha256(raw).hexdigest()
                or row["error"] is not None
                or not 1 <= count <= limit(arm)
                or set(root.glob(f"{prefix}.call*.json")) != set(requests)
                or row["request_sha256"]
                != [sha256(p.read_bytes()).hexdigest() for p in requests]
                or any(
                    c["status"] != "complete"
                    or c["done_reason"] != "stop"
                    or c["response_model"] != study.MODEL
                    for c in row["calls"]
                )
            ):
                raise ValueError("invalid run binding")
            total += count
            hashes.append(sha256(result).hexdigest())
    print(
        json.dumps(
            {
                "records": len(hashes),
                "calls": total,
                "aggregate": sha256("".join(hashes).encode()).hexdigest(),
            }
        )
    )


def limit(arm: str) -> int:
    return 1 if arm in ("P", "N") else 3


def run(root: Path, raw: bytes, schedule: Schedule) -> bool:
    with (root / "plan.json").open("xb") as file:
        file.write(raw)
    digest = sha256(raw).hexdigest()
    deadline = monotonic() + 600
    for inputs, initial, order in schedule:
        for arm in order:
            if monotonic() >= deadline or study.runtime() != inputs.runtime:
                return False
            if not study.run_arm(
                root,
                arm,
                inputs,
                initial,
                deadline,
                digest,
                execute=execute,
                max_calls=limit(arm),
            ):
                return False
    audit(root, raw, schedule)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--plan", action="store_true")
    modes.add_argument("--run", metavar="PLAN_SHA256")
    modes.add_argument("--audit", type=Path, metavar="RUN_DIRECTORY")
    args = parser.parse_args()
    raw, schedule = plan()
    digest = sha256(raw).hexdigest()
    print(digest, flush=True)
    if args.plan:
        return
    if args.audit:
        audit(args.audit, raw, schedule)
        return
    if args.run != digest:
        parser.error("plan hash mismatch")
    parent = study.ROOT / "evaluation-results"
    parent.mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="split-ablation-", dir=parent))
    print(root, flush=True)
    # Metadata GETs use HTTPX defaults. Disable proxies for them as well as POSTs.
    with patch.dict(os.environ, {"NO_PROXY": "*", "no_proxy": "*"}):
        if not run(root, raw, schedule):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
