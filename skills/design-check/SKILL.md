---
name: design-check
description: Decide whether an experiment is worth running before spending time or money on it - the strongest baseline, a fair comparison (same size, same conditions as real use), headroom in the task, how the target benchmark really scores, and success and stop criteria written in advance. Use when planning a training run, an eval comparison or a model selection, and before claiming that one model or method beats another.
---

# Is this experiment worth running?

In practice the largest losses did not come from bugs. They came from experiments set up so that their answer could not mean what we wanted. Write the answers to the questions below into the design note before the run, and run the cheapest check that could kill the idea first.

## The questions

1. **What is the strongest baseline?** Compare against the best cheap way to get the same result, not the weakest. When the claim is "shorter" or "faster", compare with the other model's own short or fast mode (for example its no-thinking mode), not with a truncated version of its long mode. In one case a 19.8-point gap measured against truncated thinking became −1.4 against the no-thinking mode, after a paid GPU run had already been designed on it.
2. **Is the comparison fair in size and cost?** Compare models of the same size, or the same compute at inference. A 14.5B model against a 9B model answers nothing.
3. **Are the conditions those of real use?** Select and evaluate under the settings that will be used: thinking length, token limit, sampling. A model chosen under no-thinking or an 8k cap fell from 68 to 50 on a code benchmark at 32k, mostly from answers cut off at the limit.
4. **Is there headroom?** Measure the starting score on the training problems before training. If the model already gets most of them right (75% in one case), the reward has little to act on. That run used 14.5 GPU hours and did not meet its criteria.
5. **Does your grader measure what you want to move?** If the goal is a public benchmark, read how it scores (for example: an agent works in the real repository, and the repository's tests and the maintainers' criteria decide). Compare that with what your own grader runs. Do not infer why a model scores low from the score alone; you need a breakdown of its failures.
6. **Is the before/after comparison fixed in advance?** Decide the inputs, settings and grader of the comparison before training, and save both sides. Without it the run cannot say whether training helped. A different experiment that happened to finish (for example, a LoRA on the output layer only) is not evidence for the planned recipe.
7. **Will the difference be bigger than the noise?** Before the run, write how many problems the comparison uses, which paired test decides it (for example an exact sign test on the problems one side got right and the other wrong, or a bootstrap over problems), and how many runs or seeds. One training run says nothing about run-to-run spread. In practice, code-benchmark scores of 78 to 85 between candidates were all within the noise, and an 11-problem drop had p = 0.15 on a sign test.
8. **Is the reporting set kept apart from the selection set?** Once a set of problems has been used to choose a candidate, its score for that candidate is biased. Report on problems nothing was chosen on, and use fresh problems for the next round of choosing.
9. **Are the criteria written down before the run?** Write, before seeing any result, which numbers you will look at and what values mean "it worked" and "stop and find out why". Include numbers that warn early: how many tasks have no passing candidate at all, how many usable items survive out of how many generated, the truncation rate. When a warning number trips, stop and investigate; do not fill the gap and go on. Criteria chosen after seeing the result can be bent to fit it. A threshold on a rate you have never measured can fail a correct setup: one model skipped its reasoning in about a fifth of turns, so a check that 90% of turns carry reasoning failed a correct implementation. Check a mechanism exactly, per request, and put thresholds only on rates you have measured.

## Budget the checks, and fit them to the run

The checks above cost time and money too. In one project, measuring the baseline before training used all the time there was, and training never started.

- **Reserve the main run first.** Before measuring anything, write down the total time and money and set aside what the main run needs. Give the measurements before it (baselines, proxy benchmarks, headroom) a cap, for example a fifth of the total. If they would go over, cut tasks, settings or repeats until they fit. Do not let them eat the training time.
- **Estimate from a measurement, not a guess.** Run a short pilot (about 30 minutes), and derive the time per run and the parallelism from it (see `gpu-run`). Mark any number written before that as provisional. A plan of 20 minutes per run at 16 in parallel (8 hours) became 40 minutes at 8 in parallel: 19 to 27 hours.
- **Fit the depth to the run.** For a cheap or exploratory run, write the success and stop criteria and run it. Spend the full set of questions on runs whose cost would hurt.

## Order the work by cost

Put the free and cheap checks first: the strongest baseline, the starting score, a look at the benchmark's scoring, a few samples through the real check. A paid run comes last, once none of these has killed the idea, and only after the user has seen its estimated cost and the budget left and said yes. The 19.8-point case above cost no money only because a free check ran before the paid one.

## Before you claim a result

- Put the baseline, the model sizes and the conditions next to the number.
- Put the number of problems and the test result (p-value or interval) next to every difference.
- Use the narrowest words the numbers support. "Thinks about ten times shorter" was more than the measurement showed.
- If the number comes from a different experiment than the one planned, say so.

For the training data and graders themselves, see `signal-check`. For running the job, see `gpu-run`.
