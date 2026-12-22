#!/usr/bin/env bash
# NZML-039 iterative QA loop: retranslate MAJOR/REJECT → QA new stratified sample.
# Stops when a QA pass finds 0 MAJOR/REJECT, hits cumulative Fable budget cap,
# or reaches max iterations.
#
# Each iteration:
#   1. (skip on pass 1) retranslate_fable.py on previous pass's MAJOR/REJECT
#   2. merge_en_bodies.py
#   3. release.py --no-tg (build + deploy + smoke)
#   4. qa_mt_sample.py with seed=<pass*7919> on UNVERIFIED decisions
#   5. parse new rows; if 0 MAJOR/REJECT → exit 0
#   6. loop
#
# Hard caps: --max-pass 5, --total-budget 100 USD Fable cumulative.

set -eo pipefail
cd /home/rumen/projects/nizamlex

PY=.venv/bin/python3
QA_PATH=data/extracted/qa-decisions.jsonl
MAX_PASS=${1:-5}
TOTAL_BUDGET=${2:-100}
QA_BUDGET_PER_PASS=25   # per-pass QA cap (leaves room for retranslate)
RETRANSLATE_BUDGET=15
LOG=logs/qa-loop-$(date -u +%Y%m%dT%H%M).log
mkdir -p logs

say() { echo "$(date -u +%H:%M:%SZ) $*" | tee -a "$LOG"; }

cumulative_cost() {
    # Fable cost = sum of all cost_usd in qa-decisions.jsonl + fable-retranslated rows in en.jsonl
    $PY -c "
import json, sys
qa = [json.loads(l) for l in open('$QA_PATH') if l.strip()] if __import__('os').path.exists('$QA_PATH') else []
mt = [json.loads(l) for l in open('data/extracted/gstc-verified-decisions.en.jsonl') if l.strip()]
qa_cost = sum(r.get('cost_usd',0) for r in qa)
retranslate_cost = sum(r.get('cost_usd',0) for r in mt if r.get('source','').startswith('fable-retranslate'))
print(f'{qa_cost + retranslate_cost:.4f}')
"
}

count_qa_rows() {
    if [ -f "$QA_PATH" ]; then wc -l < "$QA_PATH" | tr -d ' '; else echo 0; fi
}

new_rows_since() {
    local prev=$1
    $PY -c "
import json
rows = [json.loads(l) for l in open('$QA_PATH') if l.strip()]
new = rows[$prev:]
from collections import Counter
c = Counter(r['verdict'] for r in new)
total = sum(r['cost_usd'] for r in new)
print(f'rows_added={len(new)} cost=\${total:.2f}')
for v,n in c.most_common(): print(f'  {v}: {n}')
majors = [r['id'] for r in new if r['verdict'] in ('MAJOR','REJECT')]
print('MAJOR_IDS=' + ','.join(majors))
"
}

say "QA loop starting; max_pass=$MAX_PASS total_budget=\$$TOTAL_BUDGET"
PASS=0
LAST_MAJOR_IDS=""
PREV_ROWS=$(count_qa_rows)

while [ $PASS -lt $MAX_PASS ]; do
    PASS=$((PASS + 1))
    say "=== PASS $PASS ==="

    # Step 1: retranslate MAJOR/REJECT via Fable
    # Pass 1 picks everything flagged in the baseline qa-decisions.jsonl.
    # Later passes use just the ids surfaced in the previous pass's new rows.
    if [ $PASS -eq 1 ]; then
        say "retranslating baseline MAJOR/REJECT (auto-detect from jsonl)"
        $PY scripts/retranslate_fable.py --budget $RETRANSLATE_BUDGET --label "fable-retranslate-pass${PASS}" 2>&1 | tee -a "$LOG"
    elif [ -n "$LAST_MAJOR_IDS" ]; then
        say "retranslating via Fable: $LAST_MAJOR_IDS"
        $PY scripts/retranslate_fable.py --ids "$LAST_MAJOR_IDS" --budget $RETRANSLATE_BUDGET --label "fable-retranslate-pass${PASS}" 2>&1 | tee -a "$LOG"
    fi

    # Step 2 + 3: merge, build, deploy
    say "merge + build + deploy"
    $PY scripts/merge_en_bodies.py 2>&1 | tee -a "$LOG"
    $PY scripts/release.py --no-tg 2>&1 | tail -6 | tee -a "$LOG"

    # Step 4: QA new stratified sample (unverified decisions only)
    SEED=$((PASS * 7919))
    say "qa_mt_sample seed=$SEED budget=\$$QA_BUDGET_PER_PASS"
    PREV_ROWS=$(count_qa_rows)
    $PY scripts/qa_mt_sample.py --seed $SEED --budget $QA_BUDGET_PER_PASS 2>&1 | tail -20 | tee -a "$LOG"
    NEW_ROWS=$(count_qa_rows)
    ADDED=$((NEW_ROWS - PREV_ROWS))
    say "pass $PASS added $ADDED new QA rows"

    # Step 5: parse new rows
    RESULT=$(new_rows_since "$PREV_ROWS")
    say "$RESULT"

    # Extract MAJOR ids for next pass
    LAST_MAJOR_IDS=$(echo "$RESULT" | grep '^MAJOR_IDS=' | cut -d= -f2)
    MAJOR_COUNT=$(echo "$RESULT" | grep -oE 'MAJOR: [0-9]+' | awk '{print $2}')
    REJECT_COUNT=$(echo "$RESULT" | grep -oE 'REJECT: [0-9]+' | awk '{print $2}')
    MAJOR_COUNT=${MAJOR_COUNT:-0}
    REJECT_COUNT=${REJECT_COUNT:-0}
    say "pass $PASS verdicts: MAJOR=$MAJOR_COUNT REJECT=$REJECT_COUNT"

    # Check exit conditions
    if [ "$MAJOR_COUNT" -eq 0 ] && [ "$REJECT_COUNT" -eq 0 ] && [ "$ADDED" -gt 0 ]; then
        say "EXIT: pass $PASS had 0 MAJOR/REJECT in $ADDED fresh samples — QA converged"
        break
    fi

    CUM=$(cumulative_cost)
    say "cumulative Fable cost: \$$CUM"
    if [ "$(echo "$CUM >= $TOTAL_BUDGET" | bc -l)" = "1" ]; then
        say "EXIT: cumulative cost \$$CUM hit cap \$$TOTAL_BUDGET"
        break
    fi

    if [ "$ADDED" -eq 0 ]; then
        say "EXIT: 0 new rows added (corpus exhausted or budget per-pass too low)"
        break
    fi
done

say "QA loop finished after $PASS pass(es). Log: $LOG"
say "final cumulative Fable cost: \$$(cumulative_cost)"
