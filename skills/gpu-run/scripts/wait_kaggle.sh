#!/bin/bash
# Wait until a Kaggle notebook run finishes, then download its output (give a folder; it is needed to see a deadline stop).
#   bash wait_kaggle.sh <owner/slug> [max minutes, default 60] [output folder]
# Exit codes:
#   0 complete, and the job finished on its own
#   1 still running at the time limit
#   2 ERROR or cancelled (read run.log in the output folder)
#   3 status unavailable before the run was ever seen (wrong slug, no auth)
#   4 complete, but status.json says the job was stopped at its deadline: the results are partial
#   5 the run ended but the output could not be downloaded (disk space, network)
#   6 contact lost after the run was seen (status calls kept failing for about 20 minutes)
# Checks every EVERY seconds (default 60). Tested with Kaggle CLI 2.2.5:
# its status line reads <ref> has status "KernelWorkerStatus.<STATE>".
REF=$1; MIN=${2:-60}; OUT=$3; EVERY=${EVERY:-60}; WINDOW=${WINDOW:-1200}
case "$REF" in ""|-h|--help) sed -n '2,13p' "$0"; exit 3;; esac
END=$(( $(date +%s) + MIN * 60 )); fails=0; last=""; seen=0
state() { sed -n 's/.*KernelWorkerStatus\.\([A-Z_]*\).*/\1/p'; }
while :; do
  s=$(kaggle kernels status "$REF" 2>&1 | tail -1); st=$(echo "$s" | state)
  if [ -z "$st" ]; then
    fails=$((fails + 1))
    if [ $seen = 0 ]; then  # never seen: most likely the slug or auth
      echo "status unavailable ($fails/5): ${s:0:200}"; [ $fails -ge 5 ] && exit 3
    else  # seen before: most likely the network; wait longer
      limit=$(( WINDOW / (EVERY > 0 ? EVERY : 1) + 1 )); echo "status call failed ($fails/$limit): ${s:0:200}"; [ $fails -ge $limit ] && exit 6
    fi
  else
    fails=0; seen=1; [ "$st" != "$last" ] && { echo "$st $(date '+%H:%M')"; last=$st; }
    case "$st" in COMPLETE|ERROR|CANCEL_ACKNOWLEDGED) break;; esac  # QUEUED, RUNNING, NEW_SCRIPT, CANCEL_REQUESTED: keep waiting
  fi
  [ "$(date +%s)" -ge "$END" ] && { echo "time limit (${MIN} min) reached; last status: ${s:0:200}"; exit 1; }
  sleep "$EVERY"
done
[ "$st" = COMPLETE ] || { [ -n "$OUT" ] && mkdir -p "$OUT" && kaggle kernels output "$REF" -p "$OUT" 2>&1 | tail -2; exit 2; }
[ -z "$OUT" ] && { echo "no output folder given: cannot tell a finished job from one stopped at its deadline"; exit 0; }
mkdir -p "$OUT" && kaggle kernels output "$REF" -p "$OUT" > "$OUT/.download.log" 2>&1 || { echo "download failed:"; tail -3 "$OUT/.download.log"; exit 5; }
[ -n "$(ls -A "$OUT" | grep -v '^.download.log$')" ] || { echo "download left no files:"; tail -3 "$OUT/.download.log"; exit 5; }
if [ -f "$OUT/status.json" ]; then
  cat "$OUT/status.json"; echo
  grep -q '"deadline_hit": true' "$OUT/status.json" && { echo "stopped at the deadline: the results are partial"; exit 4; }
fi
exit 0
