"""Offline selector, proof, and provenance controls. Never contact Ollama."""

import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import httpx

from scripts import split_ablation as experiment
from scripts import synthetic_repair as study
from scripts.audit_split_prefix import inventory
from scripts.split_cases import MATRIX
from tests.test_synthetic_repair import response


class SplitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(redirect_stdout(StringIO()))
        self.runtime = self.enterContext(
            patch.object(study, "runtime_snapshot", return_value=experiment.PIN)
        )
        # Direct execute() uses post. run_arm() replaces post and calls request.
        # Block the transport independently of both entry points.
        self.enterContext(
            patch.object(
                httpx.Client, "send", side_effect=AssertionError("network disabled")
            )
        )
        self.send = self.enterContext(patch.object(httpx, "request"))
        self.enterContext(patch.object(httpx, "post", self.send))
        self.raw, self.schedule = experiment.plan()

    def test_schedule_and_matched_inputs(self) -> None:
        self.assertEqual(self.raw, experiment.plan()[0])
        self.assertEqual(
            [a for _, _, a in self.schedule], ["OFS", "SFO", "FSO", "OSF", "SOFPN"]
        )
        self.assertEqual(
            sum(experiment.limit(a) for _, _, order in self.schedule for a in order), 47
        )
        for before, after in ((0, 2), (1, 4)):
            first, second = [self.schedule[i][0] for i in (before, after)]
            self.assertEqual(first.question, second.question)
            self.assertEqual(first.sources[0], second.sources[0])
            self.assertEqual(
                first.sources[1]["text"].split(";", 1)[1],
                second.sources[1]["text"].split(";", 1)[1],
            )
        self.send.assert_not_called()
        self.runtime.assert_not_called()

    def test_only_ranges_change_and_other_arm_choice_fails_closed(self) -> None:
        inputs, initial, _ = self.schedule[0]
        quote = MATRIX[0][1].finding.split(". ")[0] + "."
        start = quote.index("; ") + 2
        prompts = []
        for arm, offset in (("F", start), ("S", 0)):
            selection = {
                "evidence_id": 1,
                "start": offset,
                "end": len(quote),
                "clause": quote[offset:],
            }
            self.send.return_value = response({"selections": [selection]})
            trace: study.Trace = []
            self.assertFalse(experiment.execute(arm, inputs, initial, trace))
            self.assertEqual(trace[-1]["stage"], "invalid_selection")
            request = self.send.call_args.kwargs["json"]
            preamble, payload = request["messages"][0]["content"].split(
                "Repair input JSON:\n"
            )
            data = json.loads(payload)
            entries = data["rejection_feedback"][0]["evidence_catalogue"]
            for entry in entries:
                text = entry["quote"]
                split = text.index(";")
                self.assertEqual(
                    entry.pop("ranges"),
                    [[0, len(text)]]
                    if arm == "F"
                    else [[0, split], [split + 2, len(text)]],
                )
            prompts.append((preamble, data, request["format"], request["options"]))
        self.assertEqual(prompts[0], prompts[1])
        self.assertEqual(self.send.call_count, 2)

    def test_verifier_and_proof_keep_full_sentence_even_for_clause(self) -> None:
        inputs, initial, _ = self.schedule[0]
        quote = MATRIX[0][1].finding.split(". ")[0] + "."
        for arm, offset in (("F", 0), ("S", quote.index("; ") + 2)):
            selection = {
                "evidence_id": 1,
                "start": offset,
                "end": len(quote),
                "clause": quote[offset:],
            }
            self.send.side_effect = [
                response({"selections": [selection]}),
                response(initial[1]["output"]),
                response({"supported": True, "reason": "Direct."}),
            ]
            trace: study.Trace = []
            (claim,) = experiment.execute(arm, inputs, initial, trace)
            self.assertEqual(claim["text"], quote[offset:])
            self.assertEqual(claim["citations"], [{"source_index": 1, "quote": quote}])
            self.assertEqual(trace[-1]["stage"], "repair_verification_proof")
        self.assertEqual(self.send.call_count, 6)

    def test_full_run_controls_and_tamper_detection(self) -> None:
        outputs = {
            "O": {"answerable": False, "claims": []},
            "S": {"selections": []},
            "F": {"selections": []},
            "P": {"supported": True, "reason": "Both."},
            "N": {"supported": False, "reason": "No scope."},
        }
        self.send.side_effect = [
            response(outputs[a]) for _, _, order in self.schedule for a in order
        ]
        self.assertTrue(experiment.run(self.root, self.raw, self.schedule))
        self.assertEqual(self.send.call_count, 17)
        positive, negative = [
            json.loads((self.root / f"5-{arm}.json").read_bytes())["trace"][0][
                "evidence"
            ][0]
            for arm in "PN"
        ]
        self.assertEqual(positive["text"], negative["text"])
        scoped = MATRIX[-1][1].finding
        self.assertEqual(positive["citations"][0]["quote"], scoped)
        self.assertEqual(negative["citations"][0]["quote"], scoped.split(". ")[1])
        for name in (
            "plan.json",
            "1-O.call1.json",
            "5-N.json",
            "5-P.before.json",
            "2-F.provenance.json",
        ):
            with self.subTest(name=name):
                path = self.root / name
                prior = path.read_bytes()
                path.write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    experiment.audit(self.root, self.raw, self.schedule)
                path.write_bytes(prior)
        with self.assertRaises(FileExistsError):
            experiment.run(self.root, self.raw, self.schedule)

    def test_prefix_preserves_failure_and_pending_and_rejects_gaps(self) -> None:
        self.send.side_effect = [
            response({"answerable": False, "claims": []}),
            httpx.ReadTimeout("timeout"),
        ]
        self.assertFalse(experiment.run(self.root, self.raw, self.schedule))
        report = inventory(self.root)
        self.assertEqual(report["verified"], ["1-O"])
        self.assertEqual(report["blocked"], ["1-F"])
        self.assertEqual(len(report["pending"]), 15)
        self.assertEqual(self.send.call_count, 2)
        (self.root / "3-F.before.json").touch()
        with self.assertRaisesRegex(ValueError, "after stop"):
            inventory(self.root)

    def test_reject_plan_or_version_drift_before_sending(self) -> None:
        with (
            patch.object(sys, "argv", ["study", "--run", "unreviewed"]),
            redirect_stderr(StringIO()),
            self.assertRaises(SystemExit),
        ):
            experiment.main()
        self.runtime.assert_not_called()
        self.runtime.return_value = experiment.PIN.model_copy(
            update={"ollama_version": "0.40.27"}
        )
        self.assertFalse(experiment.run(self.root, self.raw, self.schedule))
        self.send.assert_not_called()
