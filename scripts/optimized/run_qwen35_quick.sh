#!/usr/bin/env bash
# QUICK — простые вопросы, вспомогательные операции, короткие ответы.
# Thinking выключен на уровне сервера (-rea off): запрос не тратит токены на
# рассуждения, ответ приходит сразу. Контекст 8192 — с запасом на system prompt.
# Запуск: bash scripts/optimized/run_qwen35_quick.sh   (порт 8089)
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

run_server quick "${COMMON_ARGS[@]}" \
  -c 8192 \
  -rea off \
  --no-reasoning-preserve
