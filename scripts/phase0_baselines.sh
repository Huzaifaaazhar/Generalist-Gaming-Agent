#!/usr/bin/env bash
# Phase 0 baselines: every sample game, 1 game-minute each, one run per agent.
set -u
cd "$(dirname "$0")/../data"
. ../.venv/bin/activate
export PLAYWRIGHT_BROWSERS_PATH=$PWD/kit/browsers GGA_HEADLESS=1
mkdir -p ../logs
for a in idle_agent random_agent; do
  s=$(date +%s)
  python -m gga.runner --games all --agent ../agents/$a.py --minutes 1 > ../logs/$a.log 2>&1
  echo "$a rc=$? wall=$(( $(date +%s)-s ))s" >> ../logs/phase0_baselines.txt
done
s=$(date +%s)
python -m gga.runner --games all --agent submission/agent.py --minutes 1 > ../logs/sample_agent.log 2>&1
echo "sample_agent rc=$? wall=$(( $(date +%s)-s ))s" >> ../logs/phase0_baselines.txt
for t in 0.7 3; do
  s=$(date +%s)
  GGA_PROBE_SLEEP_S=$t python -m gga.runner --game off_line --agent ../agents/slow_agent.py --minutes 1 > ../logs/slow_$t.log 2>&1
  echo "slow_$t rc=$? wall=$(( $(date +%s)-s ))s" >> ../logs/phase0_baselines.txt
done
echo DONE >> ../logs/phase0_baselines.txt
