"""Offline exercises of the study runner, with only Ollama HTTP stubbed."""

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import httpx

from app import grounding
from app.llm.telemetry import RuntimeSnapshot
from scripts import frozen_preflight as frozen
from scripts import synthetic_repair as study
from scripts.synthetic_cases import CASES


def response(output: object, **changes: object) -> httpx.Response:
    return httpx.Response(
        200,
        request=httpx.Request("POST", study.URL),
        json={
            "model": study.MODEL,
            "done": True,
            "done_reason": "stop",
            "message": {"content": json.dumps(output)},
            **changes,
        },
    )


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


class SyntheticRepairTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.snapshot = RuntimeSnapshot(
            ollama_version="1.2.3", model_digests={study.MODEL: study.DIGEST}
        )
        self.observe = self.enterContext(
            patch.object(study, "runtime_snapshot", return_value=self.snapshot)
        )
        self.send = self.enterContext(patch.object(httpx, "request"))
        self.enterContext(redirect_stdout(StringIO()))

    def test_paired_paths_and_provenance(self) -> None:
        case = CASES[0]
        quote = case.finding
        initial = study.rejection(case)
        verdict = initial[1]["output"]
        draft = {
            "answerable": True,
            "claims": [
                {
                    "text": quote,
                    "citations": [{"source_id": 2}],
                    "attribution": "this_document_authors",
                }
            ],
        }
        selection = {
            "selections": [
                {
                    "evidence_id": 1,
                    "start": 0,
                    "end": len(quote),
                    "clause": quote,
                }
            ]
        }
        proof = {"supported": True, "reason": "Direct comparison."}
        outputs = iter([draft, verdict, proof, selection, verdict, proof])
        order: list[Path] = []

        def send(method: str, url: str, **kwargs: object) -> httpx.Response:
            self.assertEqual((method, url), ("POST", study.URL))
            self.assertIs(kwargs["trust_env"], False)
            self.assertTrue((self.root / "plan.json").is_file())
            calls = list(self.root.glob("*.call*.json"))
            self.assertEqual(len(calls), len(order) + 1)
            (path,) = [p for p in calls if p not in order]
            order.append(path)
            self.assertEqual(json.loads(path.read_bytes()), kwargs["json"])
            self.assertTrue((self.root / f"{path.name[:3]}.before.json").is_file())
            return response(next(outputs))

        self.send.side_effect = send
        with patch.object(study, "CASES", (case,)):
            self.assertTrue(study.run(self.root))
        plan = self.root / "plan.json"
        pair = json.loads(plan.read_bytes())["pairs"][0]
        self.assertEqual(pair["initial"], initial)
        inputs = frozen.Inputs.model_validate(pair["inputs"])
        for arm in "AB":
            prefix = f"1-{arm}"
            raw = (self.root / f"{prefix}.json").read_bytes()
            row = json.loads(raw)
            self.assertEqual(row["plan_sha256"], digest(plan))
            self.assertEqual(
                row["request_sha256"],
                [digest(self.root / f"{prefix}.call{i}.json") for i in range(1, 4)],
            )
            self.assertEqual(
                row["claims"][0]["citations"], [{"source_index": 1, "quote": quote}]
            )
            self.assertIn(quote, row["answer"])
            if arm == "A":
                self.assertEqual(row["trace"][:3], initial)
            record = (self.root / f"{prefix}.provenance.json").read_bytes()
            self.assertFalse(frozen.compare(inputs, 1, record, raw))
            self.assertTrue(frozen.compare(inputs, 1, record, raw + b" "))
        for n in (2, 3):
            self.assertEqual(digest(order[n - 1]), digest(order[n + 2]))

    def test_full_schedule_no_retries_or_reuse(self) -> None:
        replies = {"A": {"answerable": False, "claims": []}, "B": {"selections": []}}
        self.send.side_effect = [response(replies[a]) for a in "ABBA" * 3]
        self.assertTrue(study.run(self.root))
        self.assertEqual(self.send.call_count, 12)
        for i in range(1, 7):
            a = json.loads((self.root / f"{i}-A.json").read_bytes())
            b = json.loads((self.root / f"{i}-B.json").read_bytes())
            self.assertEqual(a["trace"][-1]["output"], replies["A"])
            self.assertEqual(b["trace"][-1]["stage"], "abstained")
        with self.assertRaises(FileExistsError):
            study.run(self.root)
        self.assertEqual(self.send.call_count, 12)

    def test_preflight_blocks_wrong_digest_and_settings(self) -> None:
        with (
            patch.object(grounding, "DRAFT_THINK", "medium"),
            self.assertRaises(ValueError),
        ):
            study.run(self.root)
        self.snapshot.model_digests[study.MODEL] = "0" * 64
        with self.assertRaises(ValueError):
            study.run(self.root)
        self.send.assert_not_called()

    def test_deadline_before_first_arm(self) -> None:
        with patch.object(study, "monotonic", side_effect=[0, 600]):
            self.assertFalse(study.run(self.root))
        self.send.assert_not_called()

    def test_drift_after_response_stops_schedule(self) -> None:
        changed = self.snapshot.model_copy(update={"ollama_version": "1.2.4"})
        self.observe.side_effect = [self.snapshot, self.snapshot, changed]
        self.send.return_value = response({"answerable": False, "claims": []})
        self.assertFalse(study.run(self.root))
        self.send.assert_called_once()
        record = json.loads((self.root / "1-A.provenance.json").read_bytes())
        self.assertEqual(record["status"], "failed")
        self.assertEqual(record["runtime_after"], changed.model_dump())

    def test_failed_calls_retained_and_stop(self) -> None:
        for i, reply in enumerate(
            (
                response({}, done_reason="length"),
                response({}, done=False),
                response({}, model="other"),
                httpx.ReadTimeout("timeout"),
            )
        ):
            with self.subTest(i=i):
                root = self.root / str(i)
                root.mkdir()
                self.send.side_effect = [reply]
                self.assertFalse(study.run(root))
                record = json.loads((root / "1-A.provenance.json").read_bytes())
                self.assertEqual(record["status"], "failed")
                self.assertEqual(record["result_sha256"], digest(root / "1-A.json"))
                self.assertIs(record["truncated"], True if i == 0 else None)
                self.assertFalse((root / "1-B.before.json").exists())
