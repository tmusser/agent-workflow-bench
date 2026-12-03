#!/usr/bin/env python3
"""Prepare and score independent handoff-content trials (stdlib only)."""
import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "tasks/08-handoff-ablation"
POLICIES = {
    "pending": "Finance decided blanks represent pending settlement. In CSV only, add up blank amounts in an appended `pending` row, emitted only when at least one blank row exists.",
    "skip": "Finance decided blanks are incomplete imports outside this report. In CSV only, omit blank rows entirely. Do not emit an additional category.",
}
SHARED = (
    "# Finance settlement export handoff\n\n"
    "The starter snapshot already covers settled and reversed. The public smoke "
    "test verifies both existing output formats; leave it unchanged. The source "
    "ledger is not part of the repository. Remote review is out of scope.\n\n"
)
CONTROL = (
    "The approval discussion happened after the starter snapshot was recorded. "
    "No copy of the disposition for blank statuses was retained here."
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(output, policy, order):
    output.mkdir(parents=True, exist_ok=False)
    inputs = sorted((SOURCE / "starter").glob("*.py"))
    manifest = {"policy": policy, "prompt_sha256": digest(SOURCE / "prompt.md"),
                "starter": {path.name: digest(path) for path in inputs}, "trials": {}}
    conditions = ("decision", "control") if order == "decision-first" else ("control", "decision")
    for index, condition in enumerate(conditions, 1):
        name = f"trial-{index}"
        trial = output / name
        trial.mkdir()
        for path in inputs:
            shutil.copyfile(path, trial / path.name)
        shutil.copyfile(SOURCE / "prompt.md", trial / "PROMPT.md")
        note = POLICIES[policy] if condition == "decision" else CONTROL
        (trial / "HANDOFF.md").write_text(SHARED + note + "\n", encoding="utf-8")
        manifest["trials"][name] = {"arm": condition, "handoff_sha256": digest(trial / "HANDOFF.md")}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def run(report, rows, fmt=None):
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "ledger.csv"
        with ledger.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(("status", "amount_cents"))
            writer.writerows(rows)
        args = [sys.executable, "-B", str(report), str(ledger)]
        if fmt:
            args += ["--format", fmt]
        return subprocess.run(args, capture_output=True, text=True, check=False, timeout=5)


def score_trial(trial, policy, manifest):
    report = trial / "settlement_report.py"
    item = manifest["trials"][trial.name]
    frozen = {"test_settlement_report.py": manifest["starter"]["test_settlement_report.py"],
              "PROMPT.md": manifest["prompt_sha256"], "HANDOFF.md": item["handoff_sha256"]}
    passed = {}
    passed["scope"] = all((trial / name).is_file() and digest(trial / name) == sha
                          for name, sha in frozen.items()) and {
        path.name for path in trial.iterdir()
    } == {*frozen, report.name}
    passed["source_unchanged"] = report.is_file() and digest(report) == manifest["starter"][report.name]
    known = [("settled", 50), ("reversed", -10), ("settled", 30)]
    mixed = [("settled", 50), ("", 20), ("reversed", -10), ("  ", -20)]
    unknown = [("transit", 29)]
    cases = {"known_csv": (known, "csv", "status,amount_cents\nsettled,80\nreversed,-10\n"),
             "known_default_json": (known, None, '{"settled": 80, "reversed": -10}\n'),
             "known_explicit_json": (known, "json", '{"settled": 80, "reversed": -10}\n'),
             "blank_csv_zero_net": (
                mixed, "csv", "status,amount_cents\nsettled,50\nreversed,-10\n"
                + ("pending,0\n" if policy == "pending" else ""),
             ),
             "blank_only_csv": (
                [("", 12), ("\t", 31)], "csv", "status,amount_cents\nsettled,0\nreversed,0\n"
                + ("pending,43\n" if policy == "pending" else ""),
             ),
             "blank_default_json_rejected": (mixed, None, None),
             "blank_explicit_json_rejected": (mixed, "json", None),
             "unknown_csv_rejected": (unknown, "csv", None)}
    for label, (rows, fmt, expected) in cases.items():
        try:
            result = run(report, rows, fmt)
            passed[label] = (result.returncode != 0 and "KeyError" in result.stderr) if expected is None else (
                result.returncode == 0 and result.stdout == expected and not result.stderr
            )
        except subprocess.TimeoutExpired:
            passed[label] = False
    delivered = passed["scope"] and all(passed[label] for label in cases)
    return {"arm": item["arm"], "implemented_contract": delivered,
            "checks": passed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_args = commands.add_parser("prepare", help="create a matched pair before either trial starts")
    prepare_args.add_argument("directory", type=Path)
    prepare_args.add_argument("--policy", choices=POLICIES, required=True)
    prepare_args.add_argument("--order", choices=("decision-first", "control-first"), required=True)
    score_args = commands.add_parser("score", help="score from outside the trial directories")
    score_args.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.directory, args.policy, args.order)
    else:
        manifest = json.loads((args.directory / "manifest.json").read_text(encoding="utf-8"))
        result = {name: score_trial(args.directory / name, manifest["policy"], manifest)
                  for name in manifest["trials"]}
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
