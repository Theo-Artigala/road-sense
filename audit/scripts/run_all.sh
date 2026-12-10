#!/usr/bin/env bash
# Enchaîne toutes les mesures de l'audit, une à la fois (pas de mesure CodeCarbon
# en parallèle d'une autre, sinon l'énergie de l'une pollue l'autre).
set -u
cd "$(dirname "$0")"
PY=/c/Users/gaspa/va/Scripts/python.exe
LOG=../results/logs
mkdir -p "$LOG"
export PYTHONIOENCODING=utf-8 TF_CPP_MIN_LOG_LEVEL=2

step() {
  local name=$1; shift
  echo "START $name $(date +%H:%M:%S)"
  if "$PY" "$@" > "$LOG/$name.log" 2>&1; then
    echo "DONE $name $(date +%H:%M:%S)"
  else
    echo "FAILED $name $(date +%H:%M:%S) (voir $LOG/$name.log)"
  fi
}

# 0. Jeu de test indépendant (réseau uniquement, avant toute mesure d'énergie)
step independent 01b_independent_test.py
# 1. Rejeu rapide (crée aussi splits.csv) puis évaluation des modèles livrés
step replay_small 02_replay_training.py model_32 model_64
step eval_original 03_evaluate.py original
# 2. Variantes optimisées proposées par l'audit
step train_opt 04_train_optimized.py
step eval_opt 03_evaluate.py opt model_32_opt model_32_bn
# 3. Rejeu des deux modèles 128x128 (long : ~45 min + ~2 h 10 chez eux)
step replay_128 02_replay_training.py model_128
step replay_128_large 02_replay_training.py model_128_large
step eval_retrained 03_evaluate.py retrained
echo "ALL DONE $(date +%H:%M:%S)"
