# Runs on Kaggle. Unpacks code.bin from the attached dataset and runs one command with a deadline.
# The command must write its results to /kaggle/working line by line, so that whatever finished survives the deadline.
# It writes /kaggle/working/status.json: {"deadline_hit": ..., "exit_code": ..., "elapsed_s": ...}. wait_kaggle.sh reads it.
import glob, json, os, subprocess, sys, time

CMD = "python -m mypackage.job --out /kaggle/working/results.jsonl"  # edit this
LIMIT = 40 * 60  # seconds; keep it well under the push timeout (-t) and your remaining GPU quota
GRACE = 45  # seconds between asking the job to stop (SIGTERM) and killing it (SIGKILL)
W, OUT = "/tmp/w", "/kaggle/working"


def status(**kw):
    json.dump(kw, open(f"{OUT}/status.json", "w"))


t0 = time.time()
# The first minute: show what this run is on, and stop at once if the input is not what we expect
subprocess.run("nvidia-smi -L; python --version; pip list 2>/dev/null | grep -iE '^(torch|transformers|peft|trl|vllm) '", shell=True)
found = glob.glob("/kaggle/input/**/code.bin", recursive=True)
if len(found) != 1:
    print(f"expected exactly one code.bin, found {found}", flush=True)
    status(deadline_hit=False, exit_code=2, elapsed_s=0)
    sys.exit(2)
os.makedirs(W, exist_ok=True)
subprocess.run(["tar", "-xzf", found[0], "-C", W], check=True)

log = open(f"{OUT}/run.log", "w")
p = subprocess.Popen(f"exec {CMD}", shell=True, cwd=W, stdout=log, stderr=subprocess.STDOUT)
try:
    p.wait(timeout=LIMIT)
    deadline_hit = False
except subprocess.TimeoutExpired:
    deadline_hit = True
    print(f"deadline: asking the job to stop after {LIMIT} s", flush=True)
    p.terminate()  # SIGTERM: a job that handles it can finish the item it is writing
    try:
        p.wait(timeout=GRACE)
    except subprocess.TimeoutExpired:
        p.kill()
rc = p.wait()
elapsed = round(time.time() - t0)
status(deadline_hit=deadline_hit, exit_code=rc, elapsed_s=elapsed)
print(f"exit {rc} after {elapsed} s, deadline_hit={deadline_hit}", flush=True)
# A failed command shows as ERROR on Kaggle. A deadline stop ends as COMPLETE so the output is kept;
# status.json says it was cut short, and wait_kaggle.sh reports that as its own exit code.
sys.exit(0 if deadline_hit else rc)
