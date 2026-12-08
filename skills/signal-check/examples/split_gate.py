"""Before/after: keeping eval items out of training data with IDs and groups, not only text matching.

Before: in one pipeline, 33 of 97 training tasks touched the same file of the same repository as an eval
task. A word 13-gram count of the overlap came out as 11 or as 45, depending on how it was counted.
Text matching alone could not say which items leaked.

After: every item gets a stable ID and a group key when the data is made. The group is the unit that
must stay on one side (for example the repository and file, the source document, or the template).
The training entry refuses to start if an ID, a normalized text or a group is on both sides, or if the
eval set is missing, and it does so before loading any heavy library. The tests prove each case.

Run the tests: python -m unittest split_gate.py
"""

import hashlib
import sys
import unittest
from unittest.mock import patch

REQUIRED = ("id", "group", "prompt")
TEXT_FIELDS = ("prompt", "answer")  # an eval answer reused anywhere in training is a leak too


def normalize(text: str) -> str:
    # Collapse whitespace only. Paraphrases still pass; that is what the groups are for.
    return " ".join(text.split())


def text_keys(row: dict) -> set[str]:
    return {hashlib.sha256(normalize(row[f]).encode()).hexdigest()
            for f in TEXT_FIELDS if str(row.get(f, "")).strip()}


def check_split(train: list[dict], evals: list[dict]) -> list[str]:
    """Return every reason not to train on this split (empty list: go ahead)."""
    problems = []
    if not evals:
        # An empty eval set makes every overlap check pass. Treat it as a failure, not as "clean".
        problems.append("the eval set is empty: there is nothing to check against")
    for name, rows in (("train", train), ("eval", evals)):
        bad = [i for i, r in enumerate(rows, 1) if not all(str(r.get(k, "")).strip() for k in REQUIRED)]
        if bad:
            problems.append(f"{len(bad)} {name} rows lack an id, group or prompt (rows {bad[:5]})")

    def shared(key) -> list:
        seen = {k for r in evals for k in key(r)}
        return [r.get("id") for r in train if seen & key(r)]

    for label, key in (("ids", lambda r: {r.get("id")} - {None, ""}),
                       ("texts (after whitespace normalization)", text_keys),
                       ("groups", lambda r: {r.get("group")} - {None, ""})):
        hits = shared(key)
        if hits:
            problems.append(f"{len(hits)} train items share {label} with eval: {hits[:5]}")
    return problems


def train_main(train: list[dict], evals: list[dict]) -> None:
    # BEFORE: nothing compared the two sets at the training entry.
    # AFTER: check the split first, print every problem, exit 2 before importing the trainer.
    problems = check_split(train, evals)
    if problems:
        print("stopped before training:", *problems, sep="\n  ", file=sys.stderr)
        raise SystemExit(2)
    import torch  # noqa: F401  (heavy imports only after the check)


def item(i: int, group: str, prompt: str | None = None, answer: str = "") -> dict:
    return {"id": f"task-{i}", "group": group, "prompt": prompt or f"fix bug {i}", "answer": answer}


TRAIN = [item(1, "repo-a:src/x.py"), item(2, "repo-a:src/y.py"), item(3, "repo-b:lib/z.py")]
EVAL = [item(10, "repo-c:main.py"), item(11, "repo-d:util.py")]


class TestSplit(unittest.TestCase):
    def test_clean_split_passes(self):
        self.assertEqual(check_split(TRAIN, EVAL), [])

    def test_same_id_is_rejected(self):
        self.assertEqual(len(check_split(TRAIN, EVAL + [item(1, "repo-e:other.py", "different text")])), 1)

    def test_whitespace_only_difference_is_rejected(self):
        copy = item(12, "repo-f:new.py", "fix   bug\n1")  # same as task-1's prompt, reformatted
        self.assertIn("texts", check_split(TRAIN, EVAL + [copy])[0])

    def test_eval_answer_reused_in_training_is_rejected(self):
        train = TRAIN + [item(4, "repo-g:q.py", "unrelated", answer="return a + b")]
        evals = EVAL + [item(13, "repo-h:r.py", "other", answer="return a + b")]
        self.assertIn("texts", check_split(train, evals)[0])

    def test_same_file_with_different_text_is_rejected(self):
        # The 33-of-97 case: no text in common, but the same file of the same repository.
        problems = check_split(TRAIN, EVAL + [item(14, "repo-a:src/x.py", "a new bug in x")])
        self.assertEqual(problems, ["1 train items share groups with eval: ['task-1']"])

    def test_empty_eval_set_does_not_pass(self):
        self.assertTrue(check_split(TRAIN, []))

    def test_missing_group_is_reported(self):
        self.assertIn("lack an id, group or prompt", check_split(TRAIN + [item(5, "")], EVAL)[0])

    def test_entry_stops_before_heavy_imports(self):
        blocked = dict.fromkeys(("torch", "trl", "transformers"))  # None in sys.modules: importing raises
        with patch.dict(sys.modules, blocked), self.assertRaises(SystemExit) as stop:
            train_main(TRAIN, EVAL + [item(1, "repo-z:z.py")])
        self.assertEqual(stop.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
