#!/usr/bin/env bash
# LONG CONTEXT — длинные ТЗ, история проекта, анализ больших документов.
# Контекст 32768. Гибридная архитектура Qwen3.6 (30 слоёв Gated DeltaNet +
# 10 слоёв полного внимания) даёт медленный рост KV: измерено 2763 МиБ на 8192,
# 2863 на 16384, 3065 на 32768 — то есть +302 МиБ за +24576 токенов.
# Thinking включён без ограничения, рассуждения сохраняются.
# Запуск: bash scripts/optimized/run_qwen35_longctx.sh   (порт 8089)
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

run_server longctx "${COMMON_ARGS[@]}" \
  -c 32768 \
  --reasoning on \
  --reasoning-budget -1
