"""Summarize the saved revival A runs locally, without printing case IDs or text."""

import json
import sys
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.grounding_models import ApprovedProof, GroundedDraft, VerificationResult
from app.grounding_validation import _validate_effect_strength

RUNS = ("screen", "A1", "A2", "A3")


def rejection(draft: GroundedDraft, verification: dict[str, Any], reason: str) -> str:
    """Distinguish a missing selection from no lexical match in eligible spans."""
    try:
        result = VerificationResult.model_validate(verification["output"])
    except ValidationError:
        return "verification_schema"
    if not (
        result.answers_question
        and result.requested_answer.status == "supported"
        and all(r.supported for r in result.requirements)
        and all(
            v.supported and v.correct_attribution and v.relevant
            for v in result.verdicts
        )
    ):
        return "negative_verdict"

    for verdict in result.verdicts:
        index = verdict.claim_index
        text = draft.claims[index - 1].text
        eligible = {
            entry["evidence_id"]: entry["quote"]
            for entry in verification["evidence_catalogue"]
            if index in entry["claim_indexes"]
        }
        selected = [eligible[i] for i in verdict.supporting_evidence_ids]
        try:
            _validate_effect_strength(text, selected)
        except ValueError as error:
            # Attribute only an observed rejection, never a hypothetical one.
            if (
                "absence of effect" not in str(error)
                or f"Claim {index}: {error}" not in reason.splitlines()
            ):
                continue
            try:
                _validate_effect_strength(text, list(eligible.values()))
            except ValueError:
                return "absence_no_match"
            return "absence_unselected_match"
    if reason.startswith("approved evidence does not contain question identifier(s):"):
        return "evidence_identifier"
    return "other_guard"


def classify(row: dict[str, Any]) -> list[str]:
    """Recognize only the attempt shapes captured in this fixed experiment."""
    trace = row["trace"]
    if "error" in row:
        if (
            [t["stage"] for t in trace] == ["draft"]
            and len(row["calls"]) == 2
            and row["calls"][-1]["response"]["done_reason"] == "length"
        ):
            return ["verification_output_limit"]
        return ["error"]

    outcomes: list[str] = []
    for prefix in ("", "repair_"):
        stages = [t["stage"] for t in trace[:3]]
        if stages == [prefix + "draft"]:
            if not GroundedDraft.model_validate(trace[0]["output"]).answerable:
                return [*outcomes, "draft_refusal"]
        if stages == [
            prefix + s for s in ("draft", "verification", "verification_proof")
        ]:
            if (
                len(trace) == 3
                and ApprovedProof.model_validate(trace[2]["output"]).supported
            ):
                return [*outcomes, "proof_pass"]
        if stages != [prefix + s for s in ("draft", "verification", "rejected")]:
            raise ValueError
        draft = GroundedDraft.model_validate(trace[0]["output"])
        outcomes.append(rejection(draft, trace[1], trace[2]["reason"]))
        trace = trace[3:]
    if trace:
        raise ValueError
    return outcomes


def report(root: Path) -> dict[str, list[list[str]]]:
    root = root.resolve()
    matrix = root / "matrix.json"
    if matrix.is_symlink():
        raise ValueError
    cases = json.loads(matrix.read_bytes())["cases"]
    if not isinstance(cases, list) or len(cases) != 8 or len(set(cases)) != 8:
        raise ValueError
    runs: dict[str, list[list[str]]] = {}
    if any(not isinstance(case, str) or "/" in case for case in cases):
        raise ValueError
    for run in RUNS:
        runs[run] = []
        for case in cases:
            path = root / run / f"A-{case}.json"
            if path.resolve() != path or not path.is_file():
                raise ValueError
            row = json.loads(path.read_bytes())
            if row["id"] != f"A-{case}":
                raise ValueError
            runs[run].append(classify(row))
    return runs


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m scripts.diagnose_revival DIRECTORY")
    try:
        runs = report(Path(sys.argv[1]))
    except Exception:
        # Even validation exceptions and filenames can contain private text.
        raise SystemExit("Invalid or incomplete revival input.") from None
    print(json.dumps(runs))


if __name__ == "__main__":
    main()
