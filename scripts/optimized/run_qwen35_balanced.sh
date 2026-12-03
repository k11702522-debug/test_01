#!/usr/bin/env bash
# BALANCED — повседневный профиль.
# Контекст 8192, KV q8_0, prefill через -b 3072 -ub 1024, -tb 8.
# Thinking ограничен 1024 токенами: модель успевает подумать, но не съедает
# весь лимит вывода (в этапе 2B именно это давало пустые ответы).
# Проверено: decode ~21-23 ток/с, prefill ~300-380 ток/с, VRAM 2763 МиБ.
# Запуск: bash scripts/optimized/run_qwen35_balanced.sh   (порт 8089)
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

run_server balanced "${COMMON_ARGS[@]}" \
  -c 8192 \
  --reasoning-budget 1024 \
  --reasoning-budget-message "Бюджет рассуждений исчерпан. Переходи к итоговому ответу по-русски."
