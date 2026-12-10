#!/usr/bin/env bash
# Reprise de run_all.sh après correction des variantes optimisées (étapes restantes).
set -u
cd "$(dirname "$0")"
source <(sed -n '/^PY=/,/^}/p' run_all.sh)
step eval_opt 03_evaluate.py opt model_32_opt model_32_bn
step replay_128 02_replay_training.py model_128
step replay_128_large 02_replay_training.py model_128_large
step eval_retrained 03_evaluate.py retrained
echo "ALL DONE $(date +%H:%M:%S)"
