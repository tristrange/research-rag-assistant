import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.grounding import INSUFFICIENT_EVIDENCE, grounded_answer
from app.types import ChunkData
from scripts.diagnose_revival import RUNS, main


class RevivalDiagnosticTests(unittest.TestCase):
    def test_selected_versus_eligible_and_private_output(self) -> None:
        question = "What did the synthetic sensor measure?"
        source = ChunkData(
            document="private.pdf",
            page=1,
            chunk_index=0,
            text="The switch did not restore the signal.",
        )

        def draft(source_id: int) -> dict[str, object]:
            return {
                "answerable": True,
                "claims": [
                    {
                        "text": "The switch had no effect on the signal.",
                        "attribution": "this_document_authors",
                        "citations": [{"source_id": source_id}],
                    }
                ],
            }

        support = {"supporting_evidence_ids": [1], "reason": "Private verdict."}
        verdict = {
            "answers_question": True,
            "reason": "Private assessment.",
            "requirements": [{**support, "requirement": "Signal", "supported": True}],
            "requested_answer": {
                **support,
                "status": "supported",
                "question_excerpt": question,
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
        trace: list[dict[str, object]] = []
        # The repair has a lexical match in an unselected excerpt. It still fails.
        repair = source.copy()
        repair["text"] += " The switch had no effect on noise."
        repair["chunk_index"] = 1
        with patch(
            "app.grounding.generate_json",
            side_effect=[draft(1), verdict, draft(2), verdict],
        ):
            self.assertEqual(
                grounded_answer(question, [source, repair], trace=trace),
                INSUFFICIENT_EVIDENCE,
            )

        with (
            TemporaryDirectory() as directory,
            patch("sys.argv", ["diagnose", directory]),
        ):
            root = Path(directory)
            cases = [f"private-{i}" for i in range(8)]
            (root / "matrix.json").write_text(json.dumps({"cases": cases}))
            for run in RUNS:
                (root / run).mkdir()
                for case in cases:
                    row = {"id": f"A-{case}", "trace": trace}
                    (root / run / f"A-{case}.json").write_text(json.dumps(row))
            output = io.StringIO()
            with redirect_stdout(output):
                main()
            self.assertEqual(
                json.loads(output.getvalue()),
                {
                    run: [["absence_no_match", "absence_unselected_match"]] * 8
                    for run in RUNS
                },
            )

            # A schema error can contain the raw rejected input.
            trace[0]["output"] = "private content"
            (root / RUNS[0] / "A-private-0.json").write_text(
                json.dumps({"id": "A-private-0", "trace": trace})
            )
            with self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(
                str(error.exception), "Invalid or incomplete revival input."
            )
