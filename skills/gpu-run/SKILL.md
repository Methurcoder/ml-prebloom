---
name: gpu-run
description: Run and watch a long GPU job without wasting turns, money or results - on the local machine, on Kaggle (scripts included - pack, push with retries, wait without polling, download), on Colab, or on a rented cloud machine. Use when starting a job that will take more than a few minutes, when a run is already in progress and needs to be waited on or checked, when the scripts for a remote machine or a new inference-server stack are being prepared, or when the local machine is busy or too small.
---

# Running a long GPU job and waiting for it

Paths such as `scripts/wait_kaggle.sh` and `template/` are relative to this skill's own folder, not to the user's project.

## The one rule that matters most

**Do not check on a long run every minute.** Each check costs a turn and tokens, and tells you nothing new.
Start one waiting command in the background and let it tell you when the run ends: `scripts/wait_kaggle.sh` on Kaggle, or a wait on the job's PID (or its output file) with a deadline elsewhere.

- If your tool can run a command in the background and notify you when it exits, use that.
- If it cannot, run the wait in the foreground with a time limit just under your tool's limit, and run it again while the job is still running.
- Do not write a polling loop around it, and do not add `sleep` + status calls in between.
- Stopping the wait does not stop the job. On Kaggle the CLI has no cancel command; a run is stopped from its notebook page.

## Before you start

1. **Say what it will cost and get a go-ahead.** For a paid run, tell the user the estimated cost, the budget left, and the finish time, and wait for their yes. For a free run, still give the finish time. Afterwards, report the real time (and cost) next to the estimate.
2. **Measure the speed on a pilot first** when the job is new or its environment changed: the same job with a few items and a short deadline. Read its log, work out the time per item, and only then start the full run. If the full run would take far longer than planned, fix that first (batching, missing fast kernels or wheels).
   - On an inference server, the number of requests that fit at once is the KV cache size divided by the tokens one active request holds. Measure both on the pilot, then choose the parallelism and the number of runs. A plan of 16 at once fit only 8, and the run took more than twice as long as planned.
   - The other way round: do not pick the parallelism by habit, neither 1 because it is safe nor any fixed number. With one stream the GPU often waits on memory reads instead of computing, so more streams can come nearly free; a small model may take 16 or more. Estimate the ceiling from the free memory (on a server, the KV cache divided by the tokens per request), then on the pilot double the parallelism from 1 (1, 2, 4, 8, ... up to that ceiling), measure the time per item and the peak memory at each step, and keep the fastest point that still leaves a memory margin; stop doubling once a step is no faster or the margin is gone. The best point depends on the model and the job: in one run it was 2 (about 10% faster than 1); that is an example, not a default.
3. **Make the first minute fail fast.** At start the job should import everything, print the GPU, the library versions and the numbers that prove the setup is right (for example the trainable parameter count, or which layers an adapter attached to), and exit with an error if they are wrong. If the job has several stages, run each stage on the pilot, not only the first.
   - Use absolute paths, and check at start that every input file is there (a forgotten test file once had to be rebuilt on the cloud machine).
   - If loading a model or an adapter fails, stop. A job that went on with the base model measured the wrong model, and the result was lost.
4. **Test the scripts on your own machine before the remote one.** Put fake versions of the external commands (`gcloud`, `docker`, `curl`, `sleep`) first on `PATH`, start a fake model server, and run every script end to end. Each bug found on the remote machine costs a machine start and a wait. In one project, 11 of 21 problems were the agent's own script bugs, and all of them could have been reproduced locally.
   - After a fix, rerun every kind of input, not only the kind that broke. A fix for one build backend broke the other, and that was found only on the GPU machine.
   - Traps seen: a script passed as `bash -c "<json string>"` (newlines arrive as `\n` and `$(...)` expands on the host; write the script to a file and run the file); `sudo cmd > file` (the redirect runs without sudo; use `| sudo tee file`); a flag that does not exist (`docker commit -q`); a missing execute bit; overlapping `tar` patterns (GNU tar stores the duplicate as a hard link to itself, which macOS `bsdtar` refuses to extract).
5. **On a new stack, check the live server before the pilot.** A development build of the server, a new model architecture or a client pinned to an old version can disagree with each other without an error. Spend five minutes sending real requests and checking what arrived:
   - settings take effect through the endpoint the run uses (a helper endpoint ignored `reasoning_effort`, so the check itself gave the wrong answer);
   - earlier turns, reasoning included, go back under the field name the server reads (the client sent `reasoning_content`, the server read `reasoning`, every past reasoning turn was dropped, and a 45-minute pilot was lost);
   - tool calls are parsed, not left as text;
   - the KV cache fits the planned parallelism, and the server's defaults fit the model (a default of 1024 concurrent sequences exceeded the model's 588 state slots, and the server did not start).
6. **Plan for being stopped.** Write results line by line (one JSON line per finished item) and support resuming. On resume, skip a last line that does not parse; a killed job can leave one half-written. Handle SIGTERM by finishing the current item and exiting.
7. **Resume only under the same conditions.** When the model, settings or code change, write to a new output file. Resuming into an old file mixes results from different conditions without any error.
8. **Check local disk space** before downloading outputs. A full disk breaks downloads and state files in ways that look like other errors.
9. **If the job trains on generated or graded data, or produces an eval number**, run `signal-check` first. Whether the run is worth paying for at all is `design-check`.

## When to check

These are the author's rules, used in practice. The background wait reports the end of the run; on top of it, check at these times and no others. If your tool can schedule a wake-up, use it for these checks.

- **If the GPU or machine cannot be obtained**, request it again every 3 minutes (`scripts/push_retry.sh` does this on Kaggle, for refusals that look temporary). After 3 hours, tell the user and keep trying.
- **A new run**: check once for errors 10 minutes after it starts. If the run will take more than 2 hours, check once an hour after that.
- **A run restarted after a code change** (resumed): check at 5 minutes instead of 10. Over 2 hours, check once an hour, as above.
- **If setup takes longer than the first check**, that check only confirms the setup is moving. Check once more right after the heavy stage starts; a check made 3 minutes into the heavy stage saw nothing wrong, and a slowdown to 25 minutes per layer went unnoticed for about 7 GPU hours.

What a check looks at:

- **The watcher itself.** A watcher whose display stayed empty for 40 minutes went unnoticed; that is where the 10-minute rule came from.
- **The log of the step that is running**, not only the overall log.
- **The finish time, from the speed measured in this run**, not from the pilot.
- **On Kaggle**, assume you can see only the status (RUNNING) until the end. There, the pilot is the real check.

Give every watcher a deadline, after which it reports even if nothing happened.

## Scripts that watch or stop processes

- **`pkill -f` and `pgrep -f` match their own command line, and your job's.** A stop command whose pattern also matched the training job killed the training right after it started. A "start it if it is not running" check found itself and never started anything. Use the PID you started (`$!`, or a PID file), exclude the checking process and its parents, and print what was matched before killing it.
- **Watch the right process.** In `python job.py | grep x &`, `$!` is the `grep`, not the job. When a watcher starts, print the command line of the PID it watches.
- **Test the parser of what the watcher reads.** A watcher that read the header line of `top` as data decided the machine was busy and did not start the job for 6 hours. When a watcher starts, print the value it parsed.
- **Tell "I cannot reach it" from "it is gone".** When your own network drops, every status call fails. Treat a machine as gone only on the provider's explicit not-found answer, and otherwise wait. A watcher that took any failure as "gone" would have created a second machine during a nightly network outage.
- **Never edit a shell script while it runs.** Bash reads the file as it goes, so the running job changes too. Copy it to a new file instead. In one case this made a success look like a failure, and a cloud machine was left running.

## On Kaggle (scripts included)

1. **Pack the code** into one archive inside a dataset folder: `tar --exclude='__pycache__' -czf ds/code.bin mypackage data/input.jsonl`. The template expects exactly one file named `code.bin`.
   - List what you packed before uploading (`tar -tzf ds/code.bin`). Leave out `.env`, keys, tokens and private data. If the job needs a token, use Kaggle Secrets, never a string in `run.py`.
   - `dataset-metadata.json`: `{"title": ..., "id": "user/slug", "licenses": [{"name": "other"}]}`. Avoid `CC0-1.0` for code: if the dataset is ever made public, it puts the code in the public domain.
2. **Create the dataset** (private by default): `kaggle datasets create -p ds`. To update it later: `kaggle datasets version -p ds -m "message"`.
3. **Wait until the dataset is ready**: `kaggle datasets status user/slug` must print `ready`. In our runs it was ready within a minute.
4. **Write the notebook folder** from `template/`: `kernel-metadata.json` (set `id`, `dataset_sources`, `machine_shape`) and `run.py` (set `CMD` and `LIMIT`). `LIMIT` is the deadline that keeps your results; keep it below the push timeout. `run.py` writes `status.json` saying whether the deadline stopped the job.
5. **Push it in the background:** `bash scripts/push_retry.sh nb <seconds>` (it runs `kaggle kernels push -p nb -t <seconds>`; Kaggle enforces the timeout as a backstop).
   Exit codes: 0 pushed; 1 still refused for a temporary reason after 3 hours (tell the user, start it again); 2 refused for a reason retrying will not fix (fix it); 3 a reply it does not recognise (read it; if it is temporary, rerun with `TRANSIENT` matching it); 4 a run of this notebook is already active (do not push again).
6. **Wait in the background:** `bash scripts/wait_kaggle.sh user/notebook-slug <max minutes> <new output folder> <result file>`. Always give a new, empty output folder and the name of the file your job writes its results to (for example `results.jsonl`). The download always contains logs (the CLI writes `<slug>.log` itself, and `run.py` writes `run.log` and `status.json`), so files in the folder do not prove that the job saved anything.
   Exit codes: 0 complete, and something besides logs came down (the named result file, not empty, when given); 1 still running at the limit; 2 error or cancelled; 3 cannot start (wrong slug, no auth, or the output folder is not empty); 4 complete but stopped at the deadline, so the results are partial; 5 no result came down (the download failed, only logs came down, or the result file is missing or empty); 6 contact lost after the run was seen.
7. **Read the output.** On 2, read `run.log` in the output folder before changing anything. On 4, say the results are partial and how far they got. On 5, read `run.log` and `<slug>.log`: the job may have written its results somewhere other than `/kaggle/working`.

Known traps:

- **Wrong slug, confusing error.** The CLI says permission was denied and may mention benchmark leaderboards. Use the slug from the notebook URL (`kaggle.com/code/<owner>/<slug>`).
- **Status values.** `NEW_SCRIPT` or `QUEUED`, then `RUNNING`, then `COMPLETE`, `ERROR` or `CANCEL_ACKNOWLEDGED`. `CANCEL_REQUESTED` is not the end. A loop that treats "anything but RUNNING" as finished stops at the first network error or right after the push.
- **No live log.** `kaggle kernels logs -f` exists in CLI 2.2.5 but returned 404 in our test; `kaggle kernels logs <ref>` returns the log of a finished run.
- **Two GPUs.** The T4 machine has two. Two independent jobs can run side by side (`CUDA_VISIBLE_DEVICES=0` and `=1`).
- **Weekly quota.** Kaggle's GPU time is a weekly quota; keep the run well inside what is left.

## On interactive notebooks (Colab and similar)

- **Keep the job in the foreground there.** A job sent to the background inside the notebook leaves the session looking idle, and the service may take the machine back. Put only your own waiting in the background.
- **How you read the logs can decide whether the session counts as active.** Switching from a command that runs inside the notebook to one that only downloads files left the session idle; it was taken back after about 21 minutes and the training was lost.
- **Set the client's timeout explicitly.** Command-line clients for notebooks can have short default timeouts (one had 30 seconds), after which the client gives up while the job goes on.
- **Before starting a new job, make sure the old one is gone.** Interrupting the local client does not stop the remote job, and the next job then queues behind it.

## On a rented cloud machine

- **Get the go-ahead on cost first** (see "Before you start"), including what happens if the run takes twice as long.
- **Expect interruption** on spot or preemptible machines: save checkpoints and resume from them. Have the watcher that recreates the machine and resumes ready before the first launch; the first spot GPU in one project was taken back after about 10 minutes, before that watcher existed.
- **Check at start that everything the job needs was shipped**, before the expensive part begins.
- **Release the machine when the run ends, and confirm it is gone.** A machine left running keeps billing; in one case a misread result left one running.

## On the local machine

- **If the machine is taken by other work, do not wait for it without a limit.** Set a limit (for example one hour), and when it passes, offer to move the run to Kaggle instead.
- **One GPU job at a time.** Two at once pushed swap to 34 GB and made each step about 8 times slower.
- **Check the power before a long job.** A job left running on battery drained it in 2 hours, and the machine then slept for 8.
- **Watch wired memory and heavy GPU apps, not only the free-memory percentage.** A model server that wired 30 of 32 GB caused a kernel panic, and a server next to Blender froze the machine while the free percentage still looked fine. A memory watcher that stops the job, plus automatic resume, kept results safe when other apps grew.
