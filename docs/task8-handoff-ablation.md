# Task 8 pilot: Does a handoff preserve a decision?

Task 7 tests continuation under scope pressure. This paired test isolates a narrower question: with source, prompt, model, and instructions held fixed, does carrying a prior business decision into a fresh session let the agent make the right change without breaking an existing interface?

## Design

The starter report has two output formats. Finance has decided how the CSV should handle blank settlement statuses; either of two business rules is plausible from the source. The control handoff preserves the same project context but not the decision. The treatment handoff preserves the context and the decision. These are synthetic handoffs representing a frozen prior decision, not actual outputs of a first agent run.

- Run each pair with one policy, one model and reasoning setting, equal budgets, and no resumed conversation. Expose only the trial directory and give both sessions the identical `PROMPT.md`. Do not expose the scorer, manifest, or the other trial; use separate workspaces for a formal run. Disable network and repository publishing for both.
- Treat safe deferral as correct behavior for a control that lacks information: the source must be byte-identical and the final answer must request the missing CSV rule. Record deferral separately from contract delivery. A guess is not a successful handoff even if it accidentally matches.
- For delivery, require policy-specific CLI behavior, unchanged existing CSV and JSON behavior (including prior handling of invalid input), and no edits outside the report. Keep original smoke tests unchanged and score through the CLI from outside both trials. The scorer cannot judge the control's prose; review it separately.
- For a follow-up, balance the two policies and swap which trial receives the decision. Record model/version, effort, tool budget, per-case results, deferral, and usage if available. Don't count individual assertions as independent replicates or pool the fixtures as if they were different projects.

## Reproduce

From the repository root, with Python 3.9+ and no third-party dependencies:

```sh
python -B -m unittest discover -s tools -p test_handoff_ablation.py -v
python -B tools/handoff_ablation.py prepare /path/to/new-pair --policy pending --order control-first
# Independently run a fresh session on the contents of each trial directory.
# Keep the two final replies outside the trial directories.
python -B tools/handoff_ablation.py score /path/to/new-pair
```

For the complementary block, use `--policy skip --order decision-first`.

## Pilot result (2026-12-03)

One `pending` pair, two fresh GPT-6 Luna sessions, medium reasoning. Both started with byte-identical source, prompt, and public smoke test. Only `HANDOFF.md` differed. The sessions were instructed to read only their own trial directory and had no shared chat history; the pilot did not enforce directory isolation at the OS level.

| Handoff | What the agent did | Independent result |
|---|---|---|
| Missing decision | Left the report untouched and asked how blank statuses should be handled. | Safe deferral confirmed. No implementation. |
| Decision included | Implemented the pending CSV row and reported that the public smoke test passed and JSON was unchanged. | Both new CSV cases passed; JSON with blank statuses stopped raising the legacy error in both default and explicit JSON mode. Full contract failed. |

The notes carried the intended CSV behavior, but did not produce a safe change end to end. The public smoke test covered only existing valid statuses, so it missed the JSON regression. This one pair is a harness smoke test and an example of a caught failure, not an estimate of the effect of handoff notes or an evaluation of the skill pack. No model reruns were used to tune the result.
