"""Offline provenance check for fixed-source grounding. Never print private inputs."""

import json
import re
import sys
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field

from app import grounding
from app.llm.telemetry import RuntimeSnapshot
from app.types import ChunkData
from scripts.diagnose_revival import RUNS

type Nonblank = Annotated[str, Field(pattern=r"\S")]


class Inputs(grounding.StrictModel):
    cases: list[Nonblank] = Field(min_length=1)
    matrix_ordinal: int = Field(ge=1)
    question: Nonblank
    sources: list[ChunkData] = Field(min_length=1)
    corpus_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime: RuntimeSnapshot


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def _read(path: Path) -> bytes:
    if not path.is_file() or path.resolve() != path:
        raise ValueError
    return path.read_bytes()


def _decode(raw: bytes) -> dict[str, Any]:
    data = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(data, dict):
        raise ValueError
    return data


def _encode(value: object) -> bytes:
    # Preserve list order and exact text. In particular, true must not equal 1.
    return json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def capture(inputs: Inputs) -> dict[str, object]:
    """Capture immediately before generation, or recompute from independent inputs."""
    if len(set(inputs.cases)) != len(inputs.cases) or inputs.matrix_ordinal > len(
        inputs.cases
    ):
        raise ValueError
    for source in inputs.sources:
        if (
            not source["document"].strip()
            or not source["text"].strip()
            or source["page"] < 1
            or source["chunk_index"] < 0
            or not source.get("section", "").strip()
        ):
            raise ValueError

    model = grounding.GROUNDING_MODEL
    version = inputs.runtime.ollama_version
    digest = inputs.runtime.model_digests.get(model)
    if (
        not version
        or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][\w.-]+)?", version)
        or set(inputs.runtime.model_digests) != {model}
        or not digest
    ):
        raise ValueError

    return {
        "matrix_sha256": sha256(_encode(inputs.cases)).hexdigest(),
        "matrix_ordinal": inputs.matrix_ordinal,
        "question_sha256": sha256(inputs.question.encode()).hexdigest(),
        "sources_sha256": sha256(_encode(inputs.sources)).hexdigest(),
        "corpus_sha256": inputs.corpus_sha256,
        "ollama_version": version,
        "model": model,
        "model_digest": digest,
        "grounding_code_sha256": grounding.grounding_code_fingerprint(),
        "grounding_sha256": grounding.grounding_fingerprint(),
        "contract": grounding.GROUNDING_CONTRACT_VERSION,
        "draft_think": grounding.DRAFT_THINK,
        "repair_think": grounding.VERIFIER_THINK,
        "verifier_think": grounding.VERIFIER_THINK,
        "proof_think": grounding.VERIFIER_THINK,
        "sampling": grounding.GROUNDING_SAMPLING.options(),
        "context_tokens": grounding.GROUNDING_CONTEXT_TOKENS,
        "output_tokens": grounding.GROUNDING_OUTPUT_TOKENS,
        "draft_timeout_seconds": grounding.GROUNDING_DRAFT_TIMEOUT_SECONDS,
        "verifier_timeout_seconds": grounding.GROUNDING_VERIFIER_TIMEOUT_SECONDS,
        "repair_timeout_seconds": grounding.GROUNDING_VERIFIER_TIMEOUT_SECONDS,
        "proof_timeout_seconds": grounding.GROUNDING_VERIFIER_TIMEOUT_SECONDS,
    }


def compare(
    inputs: Inputs, run_ordinal: int, record: bytes, result: bytes
) -> dict[str, list[str]]:
    """Compare a generation-time record with the independent reference and result."""
    if run_ordinal < 1 or not result:
        raise ValueError
    expected = {
        **capture(inputs),
        "run_ordinal": run_ordinal,
        "result_sha256": sha256(result).hexdigest(),
        "runtime_after": inputs.runtime.model_dump(),
        "status": "complete",
        "truncated": False,
    }
    observed = _decode(record)
    missing = [key for key in expected if observed.get(key) is None]
    mismatch = [
        key
        for key in expected
        if key not in missing and _encode(expected[key]) != _encode(observed[key])
    ]
    if observed.keys() - expected.keys():
        mismatch.append("schema")
    return {
        key: fields
        for key, fields in (("missing", missing), ("mismatch", mismatch))
        if fields
    }


# Pin the development protocol independently of any shell overrides or future defaults.
_CLAUSE_PROFILE = {
    "contract": "claim-grounding-v49",
    "model": "gpt-oss:20b",
    "draft_think": "low",
    "repair_think": "medium",
    "verifier_think": "medium",
    "proof_think": "medium",
    "sampling": {"temperature": 1.0, "top_p": 1.0},
    "context_tokens": 12288,
    "output_tokens": 4096,
    "draft_timeout_seconds": 300.0,
    "verifier_timeout_seconds": 300.0,
    "repair_timeout_seconds": 300.0,
    "proof_timeout_seconds": 300.0,
}


def _check_row(row: dict[str, Any], row_id: str, inputs: Inputs) -> None:
    """Reject contradictory row evidence even when its byte digest matches."""
    if row["id"] != row_id or "error" in row:
        raise ValueError
    fields = {
        "status": "complete",
        "truncated": False,
        "question": inputs.question,
        "sources": inputs.sources,
        "corpus_sha256": inputs.corpus_sha256,
    }
    for key in fields.keys() & row.keys():
        if _encode(row[key]) != _encode(fields[key]):
            raise ValueError
    for call in row.get("calls", []):
        response = call["response"]
        if response.get("done_reason") == "length" or (
            "done" in response and response["done"] is not True
        ):
            raise ValueError


def check_revival(root: Path, inputs: Inputs) -> dict[str, object]:
    """Check all four repairs, or one screen refusal, in the saved A layout."""
    root = root.resolve()
    ordinal = inputs.matrix_ordinal
    if (
        ordinal not in (4, 5, 8)
        or len(inputs.cases) != 8
        or _decode(_read(root / "matrix.json"))["cases"] != inputs.cases
        or any("/" in case or "\\" in case for case in inputs.cases)
    ):
        raise ValueError
    current = capture(inputs)
    if any(current[key] != value for key, value in _CLAUSE_PROFILE.items()):
        return {"ok": False, "matched": 0, "mismatch": ["settings"]}

    runs = RUNS if ordinal == 5 else RUNS[:1]
    row_id = "A-" + inputs.cases[ordinal - 1]
    issues = []
    for number, run in enumerate(runs, 1):
        path = root / run / f"{row_id}.json"
        sidecar = path.with_suffix(".provenance.json")
        try:
            if not sidecar.exists():
                issues.append({"run": number, "missing": ["provenance"]})
                continue
            result = _read(path)
            _check_row(_decode(result), row_id, inputs)
            diff = compare(inputs, number, _read(sidecar), result)
            if diff:
                issues.append({"run": number, **diff})
        except Exception:
            issues.append({"run": number, "mismatch": ["record"]})
    return {
        "ok": not issues,
        "matrix_ordinal": ordinal,
        "matched": len(runs) - len(issues),
        "issues": issues,
    }


def main() -> None:
    try:
        _, root, reference = sys.argv
        path = Path(reference)
        inputs = Inputs.model_validate(
            _decode(_read(path.parent.resolve() / path.name)), extra="forbid"
        )
        report = check_revival(Path(root), inputs)
    except Exception:
        # Exception messages, keys and paths can contain private text.
        report = {"ok": False, "matched": 0, "mismatch": ["reference"]}
    print(json.dumps(report))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
