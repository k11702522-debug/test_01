#!/usr/bin/env bash
# REASONING — сложные инженерные задачи, Python, планирование.
# Контекст 16384, thinking без ограничения бюджета, рассуждения сохраняются
# в истории (поведение шаблона по умолчанию).
# Проверено: VRAM 2863 МиБ (свободно 908), prefill ~311 ток/с, decode ~22 ток/с.
# Запуск: bash scripts/optimized/run_qwen35_reasoning.sh   (порт 8089)
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

run_server reasoning "${COMMON_ARGS[@]}" \
  -c 16384 \
  --reasoning on \
  --reasoning-budget -1 \
  --reasoning-preserve
