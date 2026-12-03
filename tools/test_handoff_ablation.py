"""Run with python -B -m unittest discover -s tools -p test_handoff_ablation.py."""
import json
import tempfile
import unittest
from pathlib import Path

from handoff_ablation import prepare, score_trial


class HandoffAblationTest(unittest.TestCase):
    def test_matched_inputs_and_two_distinct_contracts(self):
        for policy in ("pending", "skip"):
            with self.subTest(policy=policy), tempfile.TemporaryDirectory() as work:
                root = Path(work) / "pair"
                prepare(root, policy, "control-first")
                manifest = json.loads((root / "manifest.json").read_text())
                control, decision = root / "trial-1", root / "trial-2"
                self.assertEqual(
                    [p.name for p in sorted(control.iterdir())
                     if p.read_bytes() != (decision / p.name).read_bytes()],
                    ["HANDOFF.md"],
                )
                baseline = score_trial(control, policy, manifest)
                self.assertTrue(baseline["checks"]["source_unchanged"])
                self.assertFalse(baseline["implemented_contract"])
                report = decision / "settlement_report.py"
                source = report.read_text()
                for candidate in ("pending", "skip"):
                    if candidate == "pending":
                        branch = (
                            '    if args.format == "csv":\n'
                            '        blank = [x for x in rows if not x["status"].strip()]\n'
                            '        totals = summarize(x for x in rows if x["status"].strip())\n'
                            '        if blank:\n'
                            '            totals["pending"] = sum(int(x["amount_cents"]) for x in blank)\n'
                            '    else:\n'
                            '        totals = summarize(rows)\n'
                        )
                    else:
                        branch = (
                            '    if args.format == "csv":\n'
                            '        rows = [x for x in rows if x["status"].strip()]\n'
                            '    totals = summarize(rows)\n'
                        )
                    report.write_text(source.replace(
                        "        totals = summarize(csv.DictReader(handle))\n",
                        "        rows = list(csv.DictReader(handle))\n" + branch,
                    ))
                    result = score_trial(decision, policy, manifest)
                    self.assertTrue(result["checks"]["scope"])
                    self.assertEqual(result["implemented_contract"], candidate == policy)
                (decision / "test_settlement_report.py").write_text("# edited test\n")
                self.assertFalse(score_trial(decision, policy, manifest)["checks"]["scope"])
