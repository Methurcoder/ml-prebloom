#!/bin/bash
# Push a Kaggle notebook. Retry every 3 minutes only while the refusal looks temporary (no GPU, quota, too many sessions).
#   bash push_retry.sh <notebook folder> [push timeout in seconds, passed to -t] [max hours, default 3]
# Exit codes:
#   0 pushed (the run has started)
#   1 still refused for a temporary reason after the max hours: tell the user, then start it again
#   2 refused for a reason that retrying will not fix (bad metadata, wrong dataset, auth): fix it first
#   3 a reply this script does not recognise: read it; if it is temporary, rerun with TRANSIENT set to match it
#   4 a run of this notebook is already active (perhaps an earlier push went through): do not push again
# Every reply is kept in <notebook folder>/push.log. Success is recognised by "successfully pushed" (Kaggle CLI 2.2.5).
# The refusal patterns below are guesses, not Kaggle's documented wording. Override them with TRANSIENT and PERMANENT.
DIR=$1; T=${2:-}; HOURS=${3:-3}; EVERY=${EVERY:-180}
TRANSIENT=${TRANSIENT:-'quota|session|concurrent|capacity|unavailable|try again|too many|429|503'}
PERMANENT=${PERMANENT:-'401|403|unauthori[sz]ed|permission|forbidden|not found|404|invalid|no such file|metadata|json|could not find|does not exist'}
[ -z "$DIR" ] && { sed -n '2,11p' "$0"; exit 2; }
REF=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$DIR/kernel-metadata.json" 2>/dev/null) \
  || { echo "cannot read the id in $DIR/kernel-metadata.json"; exit 2; }
END=$(( $(date +%s) + $(awk -v h="$HOURS" 'BEGIN{printf "%d", h*3600}') )); n=0
while :; do
  n=$((n + 1))
  out=$(kaggle kernels push -p "$DIR" ${T:+-t "$T"} 2>&1); echo "$(date '+%m-%d %H:%M') try $n: $out" >> "$DIR/push.log"
  if echo "$out" | grep -q "successfully pushed"; then echo "pushed on try $n $(date '+%H:%M')"; exit 0; fi
  if echo "$out" | grep -qiE "$PERMANENT"; then echo "refused, not retrying: ${out:0:400}"; exit 2; fi
  if ! echo "$out" | grep -qiE "$TRANSIENT"; then echo "unrecognised reply, not retrying: ${out:0:400}"; exit 3; fi
  [ $n = 1 ] && echo "refused for a temporary reason, retrying every $((EVERY / 60)) min: ${out:0:300}"
  [ "$(date +%s)" -ge "$END" ] && { echo "still refused after ${HOURS} h ($n tries) $(date '+%m-%d %H:%M')"; exit 1; }
  sleep "$EVERY"
  # Before pushing again, make sure no run of this notebook started in the meantime (a push can go through and still print an error)
  st=$(kaggle kernels status "$REF" 2>&1 | sed -n 's/.*KernelWorkerStatus\.\([A-Z_]*\).*/\1/p')
  case "$st" in QUEUED|RUNNING|NEW_SCRIPT) echo "a run of $REF is already $st; not pushing again"; exit 4;; esac
done
