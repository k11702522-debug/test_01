#!/usr/bin/env bash
# HERMES — профиль для работы в Hermes Agent как провайдер local_qwen.
#
# Окно: 128K (-c 131072). Проверено 2026-12-01: 79 087 токенов на входе,
# ответ верный (извлечение факта из начала), отчёт:
# reports/QWEN_CONTEXT_UPGRADE_2026-12-01.md
#
# Почему именно так (4 ГБ VRAM — жёсткий предел):
#   -c 131072 + q8_0 KV на GPU  → cudaMalloc OOM (нужно +640 МиБ, свободно ~390).
#   -c 98304  + q8_0 KV на GPU  → не хватает ~70 МиБ даже при -ub 512 и без графов.
#   -c 131072 + -nkvo (KV в RAM)→ работает, но 3.76 ток/с на 79K — для агента мало.
#   -c 131072 + q4_0 KV на GPU  → РАБОТАЕТ: 14.2 ток/с на 79K, VRAM 3561/210 МиБ.
# Качество q4_0 KV проверено тем же тестом на 79K — ответ совпал с q8_0.
#
# -ub 512 обязательно: буфер префилла при 128K с ub 768 не влезает в VRAM.
# GGML_CUDA_DISABLE_GRAPHS=1 обязательно: CUDA-графы дублируют буферы и падают
# с cudaGraphInstantiate: OOM. Цена — несколько процентов скорости.
#
# Запуск: systemctl --user start hermes-qwen-llama.service   (порт 8089)
# Откат на 64K: reports/backups/20261201-context-upgrade/run_qwen35_hermes.sh.bak
#
# Отдельный ALIAS: имя модели входит в ключ кэша, которым Hermes запоминает
# найденный контекст (model@base_url). Суффикс 64k в имени — исторический,
# он НЕ ограничивает окно: Hermes берёт n_ctx из /props сервера.
ALIAS=qwen3.6-35b-a3b-64k
export ALIAS
UB="${UB:-512}"
export UB
export GGML_CUDA_DISABLE_GRAPHS=1
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

run_server hermes "${COMMON_ARGS[@]}" \
  -c 131072 \
  -ctk q4_0 -ctv q4_0 \
  --reasoning-budget 1024 \
  --reasoning-budget-message "Бюджет рассуждений исчерпан. Переходи к итоговому ответу по-русски."
