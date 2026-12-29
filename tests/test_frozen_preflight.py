import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

from scripts import frozen_preflight as check
from scripts.diagnose_revival import RUNS


def encoded(value: object) -> bytes:
    return json.dumps(value).encode()


class FrozenPreflightTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.reference = self.root / "private-reference.json"
        cases = [f"private-{i}" for i in range(8)]
        self.matrix = self.root / "matrix.json"
        self.matrix.write_bytes(encoded({"cases": cases}))
        self.data: dict[str, Any] = {
            "cases": cases,
            "matrix_ordinal": 5,
            "question": "Private synthetic question?",
            "sources": [
                {
                    "document": "private.pdf",
                    "page": 2,
                    "chunk_index": i,
                    "text": f"private {i}",
                    "section": "body",
                }
                for i in range(2)
            ],
            "corpus_sha256": "a" * 64,
            "runtime": {
                "ollama_version": "1.2.3",
                "model_digests": {"gpt-oss:20b": "b" * 64},
            },
        }
        self.freeze(5)

    def freeze(self, ordinal: int) -> None:
        self.data["matrix_ordinal"] = ordinal
        self.reference.write_bytes(encoded(self.data))
        inputs = check.Inputs.model_validate(self.data)
        identity = check.capture(inputs)
        for i, run in enumerate(RUNS if ordinal == 5 else RUNS[:1], 1):
            folder = self.root / run
            folder.mkdir(exist_ok=True)
            row_id = "A-" + inputs.cases[ordinal - 1]
            self.row = folder / f"{row_id}.json"
            result = encoded({"id": row_id, "trace": [{"private": i}]})
            self.row.write_bytes(result)
            self.sidecar = self.row.with_suffix(".provenance.json")
            self.record = {
                **identity,
                "run_ordinal": i,
                "result_sha256": sha256(result).hexdigest(),
                "runtime_after": self.data["runtime"],
                "status": "complete",
                "truncated": False,
            }
            self.sidecar.write_bytes(encoded(self.record))

    def invoke(self, *, ok: bool = False) -> dict[str, Any]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch("sys.argv", ["check", str(self.root), str(self.reference)]),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            if ok:
                check.main()
            else:
                with self.assertRaises(SystemExit) as failure:
                    check.main()
                self.assertEqual(failure.exception.code, 1)
        self.assertEqual(stderr.getvalue(), "")
        for secret in ("private", "Private", "a" * 64, "b" * 64, str(self.root)):
            self.assertNotIn(secret, stdout.getvalue())
        report: dict[str, Any] = json.loads(stdout.getvalue())
        self.assertIs(report["ok"], ok)
        return report

    def test_exact_coverage_and_no_inference(self) -> None:
        with (
            patch("httpx.get", side_effect=AssertionError),
            patch("httpx.post", side_effect=AssertionError),
        ):
            for ordinal, count in [(5, 4), (4, 1), (8, 1)]:
                self.freeze(ordinal)
                self.assertEqual(
                    self.invoke(ok=True),
                    {
                        "ok": True,
                        "matrix_ordinal": ordinal,
                        "matched": count,
                        "issues": [],
                    },
                )

    def test_every_field_is_required_and_compared(self) -> None:
        inputs = check.Inputs.model_validate(self.data)
        for key in self.record:
            for replacement in ("missing", "private-mismatch"):
                with self.subTest(key=key, replacement=replacement):
                    altered = self.record.copy()
                    if replacement == "missing":
                        del altered[key]
                    else:
                        altered[key] = replacement
                    diff = check.compare(
                        inputs, 4, encoded(altered), self.row.read_bytes()
                    )
                    self.assertEqual(
                        diff["missing" if replacement == "missing" else "mismatch"],
                        [key],
                    )

    def test_mutated_reference_and_uncited_metadata(self) -> None:
        for field, value in [
            ("question", self.data["question"] + " "),
            ("corpus_sha256", "d" * 64),
            ("sources", self.data["sources"][::-1]),
            *[
                (
                    "sources",
                    [
                        self.data["sources"][0],
                        {**self.data["sources"][1], key: changed},
                    ],
                )
                for key, changed in (
                    ("text", "different"),
                    ("page", 3),
                    ("document", "other.pdf"),
                    ("section", "references"),
                    ("chunk_index", 7),
                )
            ],
        ]:
            with self.subTest(field=field):
                self.reference.write_bytes(encoded({**self.data, field: value}))
                self.assertEqual(self.invoke()["matched"], 0)

    def test_unknown_reference_and_incomplete_sources(self) -> None:
        for runtime in [
            {"ollama_version": "unknown", "model_digests": {"gpt-oss:20b": "b" * 64}},
            {"ollama_version": "1.2.3", "model_digests": {"other": "b" * 64}},
            {"ollama_version": "1.2.3", "model_digests": {"gpt-oss:20b": None}},
        ]:
            self.reference.write_bytes(encoded({**self.data, "runtime": runtime}))
            self.assertEqual(self.invoke()["mismatch"], ["reference"])
        del self.data["sources"][1]["section"]
        self.reference.write_bytes(encoded(self.data))
        self.invoke()

    def test_matrix_order_and_current_profile(self) -> None:
        with patch("app.grounding.GROUNDING_OUTPUT_TOKENS", 123):
            self.freeze(5)
            self.assertEqual(self.invoke()["mismatch"], ["settings"])
        self.freeze(5)
        cases = self.data["cases"]
        cases[0], cases[1] = cases[1], cases[0]
        self.matrix.write_bytes(encoded({"cases": cases}))
        self.invoke()
        self.reference.write_bytes(encoded(self.data))
        self.assertEqual(self.invoke()["issues"][0]["mismatch"], ["matrix_sha256"])

    def test_contradictory_result_even_when_bytes_match(self) -> None:
        for extra in (
            {"calls": [{"response": {"done_reason": "length"}}]},
            {"error": "private error"},
            {"truncated": True},
            {"status": "failed"},
            {"question": "private-other"},
            {"sources": self.data["sources"][::-1]},
            {"id": "private-other"},
        ):
            raw = encoded({"id": "A-private-4", **extra})
            self.row.write_bytes(raw)
            self.sidecar.write_bytes(
                encoded({**self.record, "result_sha256": sha256(raw).hexdigest()})
            )
            self.assertEqual(
                self.invoke()["issues"], [{"run": 4, "mismatch": ["record"]}]
            )

    def test_legacy_rows_alone_are_never_matches(self) -> None:
        for run in RUNS:
            (self.root / run / self.sidecar.name).unlink()
        report = self.invoke()
        self.assertEqual(report["matched"], 0)
        self.assertEqual(
            report["issues"],
            [{"run": i, "missing": ["provenance"]} for i in range(1, 5)],
        )

    def test_malformed_missing_changed_or_ambiguous_evidence(self) -> None:
        for raw in [
            b'{"private":',
            b'{"truncated":true,' + encoded(self.record)[1:],
            encoded({**self.record, "truncated": 0}),
            encoded({**self.record, "sampling": {"temperature": True, "top_p": 1.0}}),
            encoded(
                {
                    **self.record,
                    "runtime_after": {
                        **self.data["runtime"],
                        "ollama_version": "1.2.4",
                    },
                }
            ),
            encoded({**self.record, "private_key": "private"}),
        ]:
            self.sidecar.write_bytes(raw)
            self.assertEqual(self.invoke()["matched"], 3)
        self.sidecar.write_bytes(encoded(self.record))
        self.row.write_bytes(self.row.read_bytes() + b" ")
        self.assertEqual(self.invoke()["issues"][0]["mismatch"], ["result_sha256"])
        self.sidecar.unlink()
        self.assertEqual(
            self.invoke()["issues"], [{"run": 4, "missing": ["provenance"]}]
        )
        self.sidecar.symlink_to(self.reference)
        self.invoke()
        self.reference.unlink()
        self.invoke()
