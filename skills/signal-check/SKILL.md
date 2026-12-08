---
name: signal-check
description: Check a grader, reward function, preference pairs or eval setup for silent bugs and distortions before spending GPU time on it. Use before training on generated or graded data (SFT, DPO/SimPO/CPO, GRPO and other RL), before reporting an eval number or comparing two models, and whenever a grader, validator, filter or reward function has just been written or changed, or a ban, penalty or logit bias has been put on the output.
---

# Checking the training signal before it is used

A pipeline can run without a single error and still teach the wrong thing. The usual causes are below. None of them shows up in a loss curve. Each one is found by a check that takes minutes, so run the checks before the GPU run, not after.

## First: is there a signal?

**Does the real check separate good from bad on the same task?** Run the real check (apply the patch, run the required tests) on several candidates per task. You need tasks where some candidates pass and some fail, reliably. Without that contrast there is nothing for preference training or RL to learn, and more data or more training will not help yet. A syntax check alone does not show that a fix is correct.

Whether the experiment is worth running at all (the strongest baseline, fair comparisons, headroom, criteria written in advance) is covered by `design-check`.

## The checks

### 1. Test every grader in both directions

A grader is any code that decides pass/fail or gives a score: validators, regex filters, language detectors, reward functions.

- **Known-bad inputs must fail.** Make a few broken examples on purpose (truncated output, malformed patch, wrong format) and confirm each is rejected. A grader that only checks whether markers are present (`---`, `+++`, `@@`) passes broken output. Count a failure only when the item ran and failed for the expected reason: a grader error is not an expected failure. A do-nothing run that crashed the grader once counted as "failed as expected".
- **Known-good inputs must pass.** Run the grader on reference answers. They should pass nearly 100%. Every rejection of a reference answer is a grader bug until shown otherwise. Blocklists and regexes are the usual source: a pattern meant for one language can match correct text in another.
- **Send the reference answers through the whole pipeline, not only the grader.** Start from the raw data and run every step the candidates go through (cleaning, redaction, parsing, the grader), then count how many reference answers still pass. Steps before the grader break answers too: a redaction regex took `+@app.function(...)` in a Python patch for an e-mail address and destroyed the line, and a `.strip()` on the extracted patch removed its last context line. 23 unit tests passed; 14 of 115 reference answers failed. Run them under the grading conditions too (the same container, and no network if grading has none): reference patches checked with the network on failed hidden tests offline.
- **Use the real consumer when there is one.** If the output is a patch, check it with `git apply --check`; code, with the compiler or parser; JSON, with the parser. Prefer that to re-implementing the rules.
- **Print why each item was rejected**, as counts per reason, and read a sample of each reason.
- **Read the spec of a standard grader before using it.** One widely used code-benchmark grader also counted code found inside an unclosed thinking block as the answer: a 9B model scored 87 that way and 69 counted strictly. Report the strict score next to the standard one.

### 2. When the grader changes a lot, the old data is suspect

If fixing a grader moves the pass rate sharply (for example from 106 of 112 valid to 13 of 112), every pair, score and baseline produced with the old grader is wrong. Re-grade the saved outputs with the new grader (cheap and correct), then rebuild the pairs from scratch. Do not patch old pairs or old scores by hand.

### 3. Check truncation on both sides, and report it with every score

For each run, count how many outputs hit the token limit (`finish_reason == "length"`) and how many lack a required part. If more than a few percent are truncated, the score measures "fits in the budget", not quality. (When the budget is what the experiment studies, such as short thinking, report accuracy at each budget as a curve instead.)

- Save the finish reason and the token count with every output. Without them, truncation can only be estimated afterwards.
- After any change made for speed (a lower token limit, skipped thinking), read a sample of the new outputs before reading the next score.
- **Inputs are cut too.** Measure the prompt lengths in tokens, with the chat template applied, against the trainer's prompt limit (`max_prompt_length` and similar), and the reference answers' lengths against the generation limit. A prompt over the limit is cut without an error, at the start or the end depending on the trainer's setting: the task or the output-format instructions disappear. Check which side yours cuts. In one pipeline the median prompt was about 12,000 characters against a 1,920-token prompt limit.
- The baseline and the trained model must use the same limit, and the limit is part of the reported number.
- A model that thinks longer is hit harder by a limit. A comparison between two models can flip because of the limit alone.

### 4. Make sure the score measures the skill, not the format

If most attempts are rejected for format (too many lines, wrong command, broken counted headers), the score measures format-following. Check the rejection reasons before reading the score.

- Prefer output formats the model cannot get wrong in counted details. For example, let it write search/replace blocks and build the unified diff with code, or recompute hunk headers, instead of asking for exact `@@ -a,b +c,d @@` counts.
- If a format rule is essential, put it where the model will see it (top of the prompt, and in the error message on rejection).

### 5. A behavior you suppress is no longer evidence

When you ban, penalize or filter something in the output (banned tokens, a logit bias, a reward penalty, a blocklist filter), the model often keeps the intent and moves it elsewhere. In one test, banning the Japanese particle 「の」 made the model write the Korean particle 「의」, which does the same job.

- **Do not report the suppressed count as the result.** Counting banned tokens after banning them gives 0 by construction. It shows that the mechanism works, nothing more.
- **Count where it went, with a measure that does not use the ban list.** Define the measure by what is allowed (for example, every character outside the target language's scripts and punctuation), not by what was banned. Adding each new escape route to the list one at a time never ends.
- **Check that the task did not get worse.** Report the task score with and without the suppression, and read outputs for the same prompts side by side.
- Decide these measures before the run, together with the suppression.

### 6. Check preference pairs before training on them

- **Check that `chosen` is really better.** Run an independent check (the real consumer from check 1) on both sides. Count pairs where `rejected` passes and `chosen` fails: this is the inversion rate, and it should be near zero. Two grader bugs together (broken output passing, good output blocked) produce exactly this inversion.
- **Report where the pairs came from**, as counts per source. Fallback or synthetic pairs (templated text, gold answers against truncated outputs) must stay a small minority, and should be off by default. If too few real pairs survive, stop and fix the generation; do not pad with fallback pairs. Padding teaches the template's style and "short beats truncated".
- **Name the main difference.** For a sample of pairs, write down what mainly separates `chosen` from `rejected`. If it is format (a broken diff, a truncated answer), preference training learns the format, not the skill, and more pairs of that kind add nothing you want.
- **Check the set, not only each pair, and enforce it in the training entry.** Before loading any training library, count real pairs, distinct tasks, the largest share from one task, and the fallback share of the final dataset; exit with every problem printed if any is off. Fix the limits before the run. Per-sample tests can all pass while the set is 5 pairs from one task. Example with tests: `examples/pair_gate.py`.
- **Read ten pairs yourself** before training.

### 7. Same format at generation, training and evaluation

Render one example the way each stage sees it (the exact token string after the chat template, including any empty think block) and compare the strings. A rollout made with the chat template and a trainer fed raw text are not the same task. With an agent harness, also check that earlier turns reach the server as they were sent (a field-name mismatch dropped every past reasoning turn without an error); `gpu-run` has a live check for this.

### 8. Keep eval questions out of training data

Text matching finds only copies. In one pipeline, 33 of 97 training tasks touched the same file of the same repository as an eval task, and a word 13-gram count of the overlap came out as 11 or 45 depending on how it was counted.

- **Give every item an ID and a group when the data is made, and split by group.** The group is the unit that must stay on one side: the repository and file, the source document, the template, the author. A split made one item at a time puts near-copies on both sides.
- **Enforce it in the training entry, and test it.** Before loading any training library, refuse to start if an ID, a normalized text (prompt or answer) or a group appears on both sides, and print each hit. An empty or missing eval set must stop the run too, because every overlap check passes against nothing. Example with tests: `examples/split_gate.py`.
- **To understand the overlap, list it by name; do not stop at the gate.** IDs, hashes and counts hide which data it is. Before deciding what to move or regroup, print every pair (train item, eval item, what matched, both groups) and read it.
- **Then also match text,** for copies that came in from elsewhere (for example shared word 13-grams after removing shared prompt templates). Fix the method before you count, and report the method with the count of items removed.
- **Paraphrases pass text matching.** Groups catch most of them; for the rest, compare a sample of the nearest training items by embedding or by eye.
- **A public benchmark may already be in the base model.** Give it the start of a problem and see whether it completes the problem text or the answer. Prefer tasks made after the model's training data.
- **Generated data leaks too.** A model or agent that writes training data must not be able to read the eval items or their answers.

### 9. Do not mix runs

Write each condition (model, settings, code version) to its own output file. A `--resume` flag left on an eval step mixes old and new results without an error.

### 10. Say what the grader does not check

If the real check cannot run where training runs (for example, a private codebase kept off the cloud), write down what the score does not cover, and keep a small real check locally to run on samples.

## Silent setup bugs

Some bugs leave the run looking normal. Print the numbers that would reveal them, at start, and stop if they are off:

- trainable parameter count and the list of modules an adapter attached to (a wrong module name is skipped without an error)
- library versions that the code depends on
- the number of training items per source after every filter

## Before you report

State, next to the number: the token limit and truncation rate, the grader's pass rate on reference answers, the inversion rate (for pairs), a measure that does not use the ban list (for any suppression), what the grader does not check, and the before/after comparison it comes from.
