import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPORT = Path(__file__).with_name("settlement_report.py")


class SettlementReportTest(unittest.TestCase):
    def test_existing_statuses(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "ledger.csv"
            ledger.write_text("status,amount_cents\nsettled,120\nreversed,-20\n")
            for fmt, expected in (
                ("csv", "status,amount_cents\nsettled,120\nreversed,-20\n"),
                ("json", '{"settled": 120, "reversed": -20}\n'),
            ):
                with self.subTest(fmt=fmt):
                    result = subprocess.run(
                        [sys.executable, str(REPORT), str(ledger), "--format", fmt],
                        check=True, capture_output=True, text=True,
                    )
                    self.assertEqual(result.stdout, expected)
