"""Before/after: a preference-pair pipeline whose per-sample tests all passed, and the set-level gate it lacked.

Before the failure, every grader had tests in both directions: broken hunk counts were rejected,
correct Japanese that a Chinese-leakage regex used to flag (e.g. "根本的原因") was accepted, truncated
candidates were kept out of pairs. All passed. Training still ran on 5 real pairs, most from one task,
padded with templated fallback pairs. Nothing looked at the set of pairs as a whole.

After: the training entry checks the set before it loads any heavy library, and a test proves it.
The numbers below are the author's, written down before the next run. Pick your own, in advance.

Run the tests: python -m unittest pair_gate.py
"""

import sys
import unittest
from collections import Counter
from fractions import Fraction
from unittest.mock import patch

FALLBACK = "fallback"  # pairs not made from the model's own candidates (gold or templated answers)
MIN_PAIRS = 8  # pairs made from model candidates
MIN_TASKS = 4  # distinct tasks among them
MAX_TASK_SHARE = Fraction(2, 5)  # no task may supply more than 40% of them
MAX_FALLBACK_SHARE = Fraction(1, 5)  # of the final dataset, not of the real pairs


def fallback_limit(real: int, share: Fraction) -> int:
    # Fallback pairs may be at most `share` of real + fallback, so with 0 real pairs the limit is 0.
    return int(real * share / (1 - share))


def check_pair_set(rows: list[dict]) -> list[str]:
    """Return every reason not to train on these pairs (empty list: go ahead)."""
    real, fallback, bad = Counter(), 0, []
    for i, row in enumerate(rows, 1):
        if not all(str(row.get(k, "")).strip() for k in ("task_id", "source", "prompt", "chosen", "rejected")):
            bad.append(i)
        elif row["source"] == FALLBACK:
            fallback += 1
        else:
            real[row["task_id"]] += 1
    n, problems = sum(real.values()), []
    if bad:
        problems.append(f"{len(bad)} rows lack a task id, source or text (rows {bad[:5]})")
    if n < MIN_PAIRS:
        problems.append(f"too few real pairs: {n}, need {MIN_PAIRS}")
    if len(real) < MIN_TASKS:
        problems.append(f"too few tasks: {len(real)}, need {MIN_TASKS}")
    if n and Fraction(max(real.values()), n) > MAX_TASK_SHARE:
        problems.append(f"one task supplies {max(real.values())}/{n} real pairs")
    if fallback > fallback_limit(n, MAX_FALLBACK_SHARE):
        problems.append(f"fallback pairs over the cap: {fallback}, max {fallback_limit(n, MAX_FALLBACK_SHARE)}")
    return problems


def train_main(rows: list[dict]) -> None:
    # BEFORE: the entry stopped only on an empty file, so 5 pairs went straight to the GPU.
    # AFTER: check the set first, print every problem, exit 2 before importing the trainer.
    problems = check_pair_set(rows)
    if problems:
        print("stopped before training:", *problems, sep="\n  ", file=sys.stderr)
        raise SystemExit(2)
    import torch  # noqa: F401  (heavy imports only after the check)


def pairs(counts: list[int], source: str = "model") -> list[dict]:
    return [{"task_id": f"t{i}", "source": source, "prompt": f"p{i}", "chosen": f"c{j}", "rejected": f"r{j}"}
            for i, c in enumerate(counts) for j in range(c)]


class TestPairSet(unittest.TestCase):
    def test_the_run_that_happened_is_stopped(self):
        # 5 real pairs, mostly from one task, plus padding
        problems = check_pair_set(pairs([4, 1]) + pairs([3, 3, 3], FALLBACK))
        self.assertEqual(len(problems), 4)  # count, tasks, concentration, fallback cap

    def test_enough_pairs_but_concentrated(self):
        self.assertEqual(check_pair_set(pairs([5, 1, 1, 1])), ["one task supplies 5/8 real pairs"])

    def test_fallback_cap_counts_the_final_dataset(self):
        # BEFORE, the expected value was "0 real pairs, fallback on: 1 pair". AFTER: 0.
        self.assertEqual(fallback_limit(0, MAX_FALLBACK_SHARE), 0)
        self.assertEqual(check_pair_set(pairs([2, 2, 2, 2]) + pairs([1, 1], FALLBACK)), [])  # 2 of 10
        self.assertTrue(check_pair_set(pairs([2, 2, 2, 2]) + pairs([1, 1, 1], FALLBACK)))  # 3 of 11

    def test_entry_stops_before_heavy_imports(self):
        blocked = dict.fromkeys(("torch", "trl", "transformers"))  # None in sys.modules: importing raises
        with patch.dict(sys.modules, blocked), self.assertRaises(SystemExit) as stop:
            train_main(pairs([2]))
        self.assertEqual(stop.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
