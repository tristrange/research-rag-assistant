"""Synthetic paired replay. Every model call is scripted at the JSON boundary."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from app import grounding
from app.llm.errors import OllamaOutputLimitError
from app.types import ChunkData
from scripts.clause_first_repair import Selection, _compose, repair_once

QUESTION = "Did the switch restore the S7 signal?"
CLAUSE = "the switch did not restore the S7 signal."
PREFIX = "The lamp stayed at 3 °C; "
QUOTE = PREFIX + CLAUSE
SOURCES = [
    ChunkData(document="fixture", page=1, chunk_index=0, text="S7 was unchanged."),
    ChunkData(
        document="fixture",
        page=2,
        chunk_index=1,
        text=QUOTE.replace("; ", ";\n ") + " The S7 light dimmed.",
    ),
]
DRAFT = {
    "answerable": True,
    "claims": [
        {
            "text": "The switch had no effect on the S7 signal.",
            "citations": [{"source_id": 2}],
            "attribution": "this_document_authors",
        }
    ],
}
SELECTION = {
    "evidence_id": 1,
    "start": len(PREFIX),
    "end": len(QUOTE),
    "clause": CLAUSE,
}
REPAIR = {"selections": [SELECTION]}
PROOF = {"supported": True, "reason": "Direct result."}


def approval(evidence_id: int = 1) -> dict[str, object]:
    support = {"supporting_evidence_ids": [evidence_id], "reason": "Signal result."}
    return {
        "answers_question": True,
        "reason": "Answered.",
        "requirements": [{**support, "requirement": "Signal", "supported": True}],
        "requested_answer": {
            **support,
            "status": "supported",
            "question_excerpt": QUESTION,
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


class ClauseFirstTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(
            patch(
                "app.grounding.generate_json",
                side_effect=AssertionError("unscripted model call"),
            )
        )
        # Capture a real baseline rejection and repair with an over-permissive
        # verifier. The uncited first source must not rescue either attempt.
        baseline: list[dict[str, object]] = []
        with patch(
            "app.grounding.generate_json",
            side_effect=[DRAFT, approval(), DRAFT, approval()],
        ) as calls:
            answer = grounding.grounded_answer(QUESTION, SOURCES, trace=baseline)
        self.assertEqual(answer, grounding.INSUFFICIENT_EVIDENCE)
        self.assertEqual(len(baseline), 6)
        for event in (baseline[2], baseline[5]):
            self.assertIn("absence of effect", str(event["reason"]))
        self.baseline_options = calls.call_args_list[2].kwargs
        self.initial = deepcopy(baseline[:3])
        self.trace: list[dict[str, object]] = []

    def test_exact_result_one_repair_same_budget_and_ordinary_proof(self) -> None:
        frozen = deepcopy(self.initial)
        with patch(
            "app.grounding.generate_json", side_effect=[REPAIR, approval(), PROOF]
        ) as calls:
            claims = repair_once(QUESTION, SOURCES, self.initial, trace=self.trace)
        self.assertEqual(frozen, self.initial)
        selection, verification, proof = calls.call_args_list
        self.assertEqual(selection.kwargs, self.baseline_options)
        prompt, schema = selection.args
        instructions, payload = prompt.split("Repair input JSON:\n")
        self.assertEqual(json.loads(instructions.split("JSON schema:\n")[1]), schema)
        feedback = json.loads(payload)["rejection_feedback"]
        self.assertIn(
            [len(PREFIX), len(QUOTE)], feedback[0]["evidence_catalogue"][0]["ranges"]
        )
        self.assertEqual(claims[0]["text"], CLAUSE)
        self.assertEqual(claims[0]["citations"], [{"source_index": 1, "quote": QUOTE}])
        draft = grounding.GroundedDraft.model_validate(self.trace[1]["output"])
        self.assertEqual(
            verification.args,
            (
                grounding.build_verifier_prompt(QUESTION, draft.claims, SOURCES),
                grounding._bounded_verifier_schema(QUESTION, draft.claims, SOURCES),
            ),
        )
        self.assertEqual(
            proof.args,
            (
                grounding.build_proof_prompt(QUESTION, claims, SOURCES),
                grounding.PROOF_SCHEMA,
            ),
        )

    def test_malformed_ineligible_or_partial_selections_fail_before_verification(
        self,
    ) -> None:
        for response in (
            {},
            {"selections": [SELECTION, SELECTION]},
            {"selections": [SELECTION], "answer": "Unverified."},
            ValueError("invalid JSON"),
            *(
                {"selections": [{**SELECTION, **change}]}
                for change in (
                    {"start": -1},
                    {"end": len(QUOTE) + 1},
                    {"start": True},
                    {"end": str(len(QUOTE))},
                    {"evidence_id": 0},
                    {"evidence_id": 3},
                    {"evidence_id": 2},
                    {"clause": CLAUSE.upper()},
                    {"clause": "S7 was unchanged."},
                    {
                        "clause": "restore the S7 signal.",
                        "start": QUOTE.index("restore"),
                    },
                    {"text": "The switch had no effect."},
                )
            ),
        ):
            with (
                self.subTest(response=response),
                patch("app.grounding.generate_json", side_effect=[response]) as calls,
            ):
                trace: list[dict[str, object]] = []
                self.assertEqual(
                    repair_once(QUESTION, SOURCES, self.initial, trace=trace), []
                )
                self.assertEqual(trace[-1]["stage"], "invalid_selection")
                self.assertEqual(calls.call_count, 1)

    def test_evidence_from_another_claim_requires_a_shared_citation(self) -> None:
        previous = grounding.GroundedDraft.model_validate(DRAFT)
        other = previous.claims[0].model_copy(deep=True)
        other.citations = [grounding.ClaimCitation(source_id=1)]
        previous.claims.append(other)
        catalogue = grounding.build_verifier_evidence(previous.claims, SOURCES)
        selected = Selection.model_validate({**SELECTION, "evidence_id": 2})
        with self.assertRaisesRegex(ValueError, "ineligible"):
            _compose(previous, catalogue, [selected, selected])
        with self.assertRaises(ValueError):
            _compose(previous, catalogue, [selected])
        other.citations.append(grounding.ClaimCitation(source_id=2))
        shared = grounding.build_verifier_evidence(previous.claims, SOURCES)
        draft = _compose(previous, shared, [selected, selected])
        self.assertEqual([claim.text for claim in draft.claims], [CLAUSE, CLAUSE])

    def test_frozen_identifier_rejection_can_select_whole_result(self) -> None:
        sources = deepcopy(SOURCES)
        sources[1]["text"] = "The switch did not restore the signal. " + CLAUSE
        previous = grounding.GroundedDraft.model_validate(DRAFT)
        previous.claims[0].text = CLAUSE
        initial: list[dict[str, object]] = [
            {"stage": "draft", "output": previous.model_dump()}
        ]
        accepted, feedback = grounding._verify_draft_with_feedback(
            QUESTION, previous, sources, verifier=lambda *_: approval()
        )
        self.assertFalse(accepted)
        self.assertIn("evidence does not contain", str(feedback[-1]["reason"]))
        choice = {**SELECTION, "start": 0, "end": len(CLAUSE), "evidence_id": 2}
        with patch(
            "app.grounding.generate_json",
            side_effect=[{"selections": [choice]}, approval(2), PROOF],
        ):
            claims = repair_once(
                QUESTION, sources, initial + feedback, trace=self.trace
            )
        self.assertEqual(claims[0]["text"], CLAUSE)

    def test_abstention_does_not_retry(self) -> None:
        with patch("app.grounding.generate_json", side_effect=[{"selections": []}]):
            self.assertEqual(
                repair_once(QUESTION, SOURCES, self.initial, trace=self.trace), []
            )
        self.assertEqual(self.trace[-1]["stage"], "abstained")

    def test_matching_words_alone_never_approve_a_repair(self) -> None:
        for responses in (
            [REPAIR, {**approval(), "answers_question": False}],
            [REPAIR, approval(), {**PROOF, "supported": False}],
            [REPAIR, approval(), {"supported": True}],
            [REPAIR, approval(2), PROOF],  # approves a different result
        ):
            with (
                self.subTest(responses=responses),
                patch("app.grounding.generate_json", side_effect=responses) as calls,
            ):
                self.assertEqual(
                    repair_once(QUESTION, SOURCES, self.initial, trace=[]), []
                )
                self.assertEqual(calls.call_count, len(responses))

    def test_missing_identifier_is_rejected_even_when_full_quote_contains_it(
        self,
    ) -> None:
        part = PREFIX.removesuffix("; ")
        choice = {**SELECTION, "start": 0, "end": len(part), "clause": part}
        with patch(
            "app.grounding.generate_json",
            side_effect=[{"selections": [choice]}, approval()],
        ):
            self.assertEqual(
                repair_once(QUESTION, SOURCES, self.initial, trace=self.trace), []
            )
        self.assertIn("answer text does not contain", str(self.trace[-1]["reason"]))

    def test_stale_or_contaminated_freeze_stops_before_generation(self) -> None:
        with patch("app.grounding.generate_json") as calls:
            invalid: list[list[dict[str, object]]] = [
                self.initial + [{"stage": "repair_draft"}],
                [*self.initial[:2], {"stage": "rejected", "reason": "other"}],
                [
                    self.initial[0],
                    {**self.initial[1], "evidence_catalogue": []},
                    self.initial[2],
                ],
            ]
            for initial in invalid:
                with self.assertRaises(ValueError):
                    repair_once(QUESTION, SOURCES, initial, trace=[])
            with self.assertRaises(ValueError):
                repair_once(QUESTION, list(reversed(SOURCES)), self.initial, trace=[])
            calls.assert_not_called()

    def test_transport_error_is_not_a_refusal(self) -> None:
        with patch(
            "app.grounding.generate_json", side_effect=OllamaOutputLimitError
        ) as calls:
            with self.assertRaises(OllamaOutputLimitError):
                repair_once(QUESTION, SOURCES, self.initial, trace=self.trace)
            self.assertEqual(calls.call_count, 1)
