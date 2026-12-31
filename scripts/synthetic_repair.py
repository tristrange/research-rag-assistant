"""One fixed synthetic comparison. No input files, retrieval or application hooks."""

import json
import sys
import tempfile
from collections.abc import Callable
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import monotonic
from unittest.mock import DEFAULT, patch

import httpx

from app import grounding as g
from app.llm import ollama
from app.llm.telemetry import RuntimeSnapshot, capture_calls, runtime_snapshot
from app.types import AnswerClaim
from scripts import frozen_preflight as frozen
from scripts.clause_first_repair import repair_once
from scripts.synthetic_cases import CASES, Case

MODEL = "gpt-oss:20b"
DIGEST = "9ba9cc2b4e02463b933096090530aef679d534dd91ecc9afadfb2dbfdc59f3c5"
URL = "http://localhost:11434/api/chat"
ROOT = Path(__file__).resolve().parents[1]
type Trace = list[dict[str, object]]


def write(path: Path, value: object) -> str:
    raw = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode()
    with path.open("xb") as file:
        file.write(raw)
    return sha256(raw).hexdigest()


def runtime() -> RuntimeSnapshot:
    if ollama.OLLAMA_URL != URL or g.GROUNDING_MODEL != MODEL:
        raise ValueError("unexpected endpoint or model")
    snapshot = runtime_snapshot([MODEL])
    if snapshot.model_digests != {MODEL: DIGEST} or not snapshot.ollama_version:
        raise ValueError("unverified local runtime")
    return snapshot


def rejection(case: Case) -> Trace:
    draft = g.GroundedDraft(
        answerable=True,
        claims=[
            g.GroundedClaim(
                text=case.draft,
                attribution="this_document_authors",
                citations=[g.ClaimCitation(source_id=2)],
            )
        ],
    )
    support = {"supporting_evidence_ids": [1], "reason": "Reported result."}
    verdict: dict[str, object] = {
        "answers_question": True,
        "reason": "Answered.",
        "requirements": [{**support, "requirement": case.question, "supported": True}],
        "requested_answer": {
            **support,
            "status": "supported",
            "question_excerpt": case.question,
        },
        "verdicts": [
            {
                **support,
                "claim_index": 1,
                "supported": True,
                "correct_attribution": True,
                "relevant": True,
            }
        ],
    }
    sources = case.sources()
    # Do not run even a proof call during setup. Require exactly the target failure.
    result = g.VerificationResult.model_validate(verdict)
    g._validate_draft(draft, sources)
    try:
        g._validate_verification(case.question, result, draft.claims, sources)
    except ValueError as exc:
        reason = str(exc)
        if reason != (
            "Claim 1: approved evidence lacks explicit absence of effect wording; "
            "preserve the source's result strength"
        ):
            raise
    else:
        raise ValueError("missing initial rejection")
    return [
        {"stage": "draft", "output": draft.model_dump()},
        {
            "stage": "verification",
            "output": verdict,
            "evidence_catalogue": g.build_verifier_evidence(draft.claims, sources),
        },
        {"stage": "rejected", "reason": reason},
    ]


def repair(
    arm: str, inputs: frozen.Inputs, initial: Trace, trace: Trace
) -> list[AnswerClaim]:
    q, sources = inputs.question, inputs.sources
    if arm == "B":
        return repair_once(q, sources, initial, trace=trace)
    claims: list[AnswerClaim] = []
    # Replay only the initial draft and verdict. DEFAULT delegates every repair
    # call to the original generator, including the independent proof.
    with patch.object(
        g,
        "generate_json",
        wraps=ollama.generate_json,
        side_effect=[
            initial[0]["output"],
            initial[1]["output"],
            DEFAULT,
            DEFAULT,
            DEFAULT,
        ],
    ):
        g.grounded_answer(q, sources, trace=trace, claim_evidence=claims)
    if trace[:3] != initial:
        raise ValueError("initial rejection drift")
    return claims


def run_arm(
    root: Path,
    arm: str,
    inputs: frozen.Inputs,
    initial: Trace,
    deadline: float,
    plan_hash: str,
    *,
    execute: Callable[[str, frozen.Inputs, Trace, Trace], list[AnswerClaim]] = repair,
    max_calls: int = 3,
) -> bool:
    prefix = f"{inputs.matrix_ordinal}-{arm}"
    before = {**frozen.capture(inputs), "run_ordinal": 1}
    write(root / f"{prefix}.before.json", before)
    requests: list[str] = []

    def post(url: str, *, json: ollama.ChatRequest, timeout: float) -> httpx.Response:
        if (
            url != URL
            or json["model"] != MODEL
            or json["think"] != "medium"
            or json["options"]
            != {"temperature": 1.0, "top_p": 1.0, "num_ctx": 12288, "num_predict": 4096}
            or timeout != 300
            or len(requests) >= max_calls
            or runtime() != inputs.runtime
            or monotonic() >= deadline
        ):
            raise RuntimeError("request outside frozen protocol")
        requests.append(write(root / f"{prefix}.call{len(requests) + 1}.json", json))
        response = httpx.request(
            "POST", url, json=json, timeout=timeout, trust_env=False
        )
        response.raise_for_status()
        body = response.json()
        if (
            body.get("done") is not True
            or body.get("model") != MODEL
            or body.get("done_reason") not in ("stop", "length")
        ):
            raise RuntimeError("unconfirmed completion")
        return response

    trace: Trace = []
    claims: list[AnswerClaim] = []
    error = None
    after = None
    with capture_calls() as calls, patch.object(httpx, "post", post):
        try:
            claims = execute(arm, inputs, initial, trace)
        except Exception as exc:
            error = type(exc).__name__
        try:
            after = runtime()
        except Exception as exc:
            error = error or type(exc).__name__
    complete = (
        not error
        and after == inputs.runtime
        and 0 < len(calls) == len(requests)
        and all(c.status == "complete" and c.done_reason == "stop" for c in calls)
    )
    result = root / f"{prefix}.json"
    digest = write(
        result,
        {
            "plan_sha256": plan_hash,
            "arm": arm,
            "ordinal": inputs.matrix_ordinal,
            "request_sha256": requests,
            "calls": [c.model_dump() for c in calls],
            "trace": trace,
            "claims": claims,
            "error": error,
            "answer": g._render_claims(claims, inputs.sources) if claims else None,
        },
    )
    sidecar = root / f"{prefix}.provenance.json"
    write(
        sidecar,
        {
            **before,
            "runtime_after": after.model_dump() if after else None,
            "status": "complete" if complete else "failed",
            "truncated": any(c.done_reason == "length" for c in calls)
            if complete or any(c.done_reason == "length" for c in calls)
            else None,
            "result_sha256": digest,
        },
    )
    print(
        prefix, error or (trace[-1]["stage"] if trace else "failed"), digest, flush=True
    )
    return not frozen.compare(inputs, 1, sidecar.read_bytes(), result.read_bytes())


def run(root: Path) -> bool:
    snapshot = runtime()
    sources = [case.sources() for case in CASES]
    corpus = sha256(frozen._encode(sources)).hexdigest()
    cases = [case.name for case in CASES]
    pairs = []
    for i, case in enumerate(CASES, 1):
        inputs = frozen.Inputs(
            cases=cases,
            matrix_ordinal=i,
            question=case.question,
            sources=sources[i - 1],
            corpus_sha256=corpus,
            runtime=snapshot,
        )
        profile = frozen.capture(inputs)
        if any(profile[k] != v for k, v in frozen._CLAUSE_PROFILE.items()):
            raise ValueError("unexpected v49 settings")
        pairs.append((inputs, rejection(case)))
    files = (
        "scripts/synthetic_cases.py",
        "scripts/synthetic_repair.py",
        "scripts/clause_first_repair.py",
        "scripts/frozen_preflight.py",
        "app/llm/ollama.py",
        "app/llm/telemetry.py",
        "app/config.py",
        "app/ingestion/chunking.py",
        "uv.lock",
        "docs/synthetic-repair.md",
    )
    plan_hash = write(
        root / "plan.json",
        {
            "python": sys.version,
            "files": {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in files},
            "cases": [asdict(c) for c in CASES],
            "pairs": [
                {
                    "inputs": inputs.model_dump(),
                    "initial": initial,
                    "profile": frozen.capture(inputs),
                    "order": "AB" if inputs.matrix_ordinal % 2 else "BA",
                }
                for inputs, initial in pairs
            ],
        },
    )
    deadline = monotonic() + 600
    for inputs, initial in pairs:
        for arm in "AB" if inputs.matrix_ordinal % 2 else "BA":
            if monotonic() >= deadline or not run_arm(
                root, arm, inputs, initial, deadline, plan_hash
            ):
                return False
    return True


def main() -> None:
    parent = ROOT / "evaluation-results"
    parent.mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="synthetic-repair-", dir=parent))
    print(root, flush=True)
    if not run(root):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
