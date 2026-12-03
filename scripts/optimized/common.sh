#!/usr/bin/env bash
# Общие переменные для профилей Qwen3.6-35B-A3B (b12383).
# Подключается через `source`, не запускается самостоятельно.
# Ничего в системе не меняет: только переменные окружения текущего процесса.
set -euo pipefail

BASE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LL="$BASE/tools/llamacpp/b12383"
BIN="$LL/llama-b12383"
MODEL="$BASE/models/qwen3.6-35b-a3b/Qwen3.6-35B-A3B-Q4_K_M.gguf"
MMPROJ="$BASE/models/qwen3.6-35b-a3b/mmproj-Qwen3.6-35B-A3B-Q8_0.gguf"
PORT="${PORT:-8089}"
mkdir -p "$BASE/logs/optimized"

# Локальный CUDA runtime из архива cudart: без ldconfig и без системного toolkit
CUDART="$LL/cudart-llama-b12383-bin-ubuntu-cuda-12.8-x64"
export LD_LIBRARY_PATH="$BIN:$CUDART"

# Общие флаги, общие для всех профилей.
#  -ngl 99 -ncmoe 40 : dense-часть и внимание на GPU, все 40 слоёв экспертов в RAM
#                      (проверено: ncmoe 38 не оставляет безопасного запаса VRAM)
#  -t 6 -tb 8        : 6 потоков на генерацию, 8 на prefill (P+E ядра)
#  -b 3072 -ub 1024  : prefill 314–379 ток/с против 79 при -ub 128
#  -ctk/-ctv q8_0    : KV в q8_0, экономия ~70 МиБ на 8192
#  -lm mmap          : page cache модели; none/dio проигрывают по всем метрикам
# Потоки: генерация (THREADS, по умолчанию 4) и prefill (BATCH_THREADS, по умолчанию 8).
# THREADS=4 выбран по температуре: пик 88 °C против 96–97 °C при -t 6, decode при этом
# не падает (21–25 ток/с в обоих случаях). Приоритет ТЗ — надёжность, не рекорд.
THREADS="${THREADS:-4}"
BATCH_THREADS="${BATCH_THREADS:-8}"
UB="${UB:-1024}"
ALIAS="${ALIAS:-qwen3.6-35b-a3b}"
COMMON_ARGS=(
  --model "$MODEL"
  --alias "$ALIAS"
  --host 127.0.0.1 --port "$PORT"
  -ngl 99 -ncmoe 40
  -fa on
  -np 1
  -t "$THREADS" -tb "$BATCH_THREADS"
  -b 3072 -ub "$UB"
  -ctk q8_0 -ctv q8_0
  -lm mmap
  --jinja
  --reasoning-format deepseek
)

run_server() {
  local profile="$1"; shift
  local log="$BASE/logs/optimized/llama-${profile}-$(date +%Y%m%d-%H%M%S).log"
  echo "=== $(date '+%F %T') профиль $profile, порт $PORT ===" | tee "$log"
  printf 'CMD: %s %s\n\n' "$BIN/llama-server" "$*" | tee -a "$log"
  "$BIN/llama-server" "$@" 2>&1 | tee -a "$log"
}
