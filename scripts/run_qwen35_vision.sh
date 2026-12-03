#!/usr/bin/env bash
# Запуск llama-server в режиме Vision: тот же профиль + проектор на CPU.
# Проектор намеренно не выгружается в VRAM: 3,0 GiB уже заняты dense-весами.
set -euo pipefail

BASE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LL="$BASE/tools/llamacpp/b12383"
BIN="$LL/llama-b12383"
MODEL="$BASE/models/qwen3.6-35b-a3b/Qwen3.6-35B-A3B-Q4_K_M.gguf"
MMPROJ="$BASE/models/qwen3.6-35b-a3b/mmproj-Qwen3.6-35B-A3B-Q8_0.gguf"
mkdir -p "$BASE/logs"
LOG="$BASE/logs/llama-vision-$(date +%Y%m%d-%H%M%S).log"

CUDART_DIRS="$(find "$LL" -maxdepth 2 -type d \( -name '*cudart*' -o -name 'cuda12*' \) 2>/dev/null | paste -sd: || true)"
export LD_LIBRARY_PATH="$BIN${CUDART_DIRS:+:$CUDART_DIRS}"

echo "=== $(date '+%F %T') запуск режима Vision ===" | tee "$LOG"
echo "LD_LIBRARY_PATH=$LD_LIBRARY_PATH" | tee -a "$LOG"

exec "$BIN/llama-server" \
  --model "$MODEL" \
  --mmproj "$MMPROJ" \
  --no-mmproj-offload \
  --alias qwen3.6-35b-a3b \
  --host 127.0.0.1 --port 8089 \
  -ngl 99 \
  -ncmoe 40 \
  -fa on \
  -c 4096 \
  -np 1 \
  -t 6 \
  -lm mmap \
  -b 512 \
  -ub 128 \
  --jinja \
  --reasoning-format deepseek \
  2>&1 | tee -a "$LOG"
