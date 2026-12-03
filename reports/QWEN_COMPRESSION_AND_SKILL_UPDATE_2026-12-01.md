# Компрессия Qwen 128K + обновление навыка local-llm-serving

**Дата:** 2026-12-01
**Управляющая модель сессии:** DeepSeek V4.1 Flash / Polza — не менялась
**Локальная Qwen:** уже на 128K, серверная конфигурация не изменялась

---

## Сводка результата

| Пункт | Итог |
|---|---|
| Hermes | `vgit.bf0203a (2026.9.24) · stable`, git-установка |
| Per-model overrides | **поддерживаются** (`compression.model_thresholds`) |
| Провайдер-скоуп вида `custom:local_qwen:...` | **не работает** в этой версии (см. §3) |
| Фактический provider ID в рантайме | `custom` (буквально) |
| Глобальный `compression.threshold` | **0.50 — не изменён** |
| Эффективный порог Qwen | **98 304 токена (75%)** |
| Порог DeepSeek | **500 000 (50%) — без изменений** |
| Полезная история Qwen | **≈ 83 588 токенов** |
| Навык обновлён | `~/.hermes/skills/local-llm-serving/SKILL.md` (v1.0.0 → v1.1.0) |

---

## 1. Установленная версия Hermes

```
Hermes Agent vgit.bf0203a (2026.9.24) · stable · local bf0203a794a0
Install method: git · /home/konstantin/.hermes/hermes-agent
```

Код читался именно из этой установки (`agent/context_compressor.py`), а не из документации.

## 2. Поддержка настроек компрессии (проверено в коде этой версии)

| Настройка | Поддержка | Где |
|---|---|---|
| `compression.threshold` | **да** | `resolve_model_threshold(..., default)` |
| `compression.model_thresholds` | **да** | `_model_threshold_key_rank` / `resolve_model_threshold` (строки 2029–2052) |
| Провайдер-скоуп | **синтаксис есть, для нас неприменим** | ниже |
| Пол 0.75 для окон < 512K | **да, raise-only** | `_SMALL_CTX_THRESHOLD_PERCENT = 0.75`, `_SMALL_CTX_WINDOW_LIMIT = 512_000` |
| `threshold_tokens` (абсолютный кап) | **да** | `_apply_threshold_tokens_cap`, применяется к `min(ratio, cap)` |
| Резерв на выходные токены | **да** | `_effective_input_window = context_length − max_tokens`; `max_tokens = _compressor_max_tokens(agent)` |

**Ключевое:** `_effective_threshold_percent()` — «raise-only» пол: при окне меньше 512 000 токенов
порог поднимается до 0.75 независимо от конфига. Отсюда фактическое поведение:

| Окно | База | Эффективный порог | Сжатие при |
|---:|---:|---:|---:|
| 65 536 | 0.50 | 0.75 | 55 705 (срабатывает 85%-кап) |
| 131 072 | 0.50 | **0.75** | **98 304** |
| 262 144 | 0.50 | 0.75 | 196 608 |
| 1 048 576 | 0.50 | 0.50 | 524 288 |

## 3. Провайдер-скоуп: почему `custom:local_qwen` невозможен

Код разбирает ключ так:

```python
scope, sep, substr = key.partition(":")     # первый ":" — разделитель
return (len(substr), 1) if scope.strip().lower() == provider and substr in model else None
```

У нас provider в рантайме — строка `custom` (это видно в логе ниже), а ключ
`custom:local_qwen:qwen3.6-35b-a3b-64k` режется на `scope="custom"`,
`substr="local_qwen:qwen3.6-35b-a3b-64k"`, и `substr in model` даёт False. Проверено:

```
Qwen provider='custom'            -> 0.75   (после смены ключа)
Qwen provider='custom:local_qwen' -> 0.75   (после смены ключа)
```

Источник путаницы: комментарий в `runtime_provider_custom.py` прямо говорит, что
«Session persistence stores the agent's *resolved* provider, which for every named custom
endpoint is the literal string `"custom"` — the entry name is lost». То есть имя блока
`providers.local_qwen` живёт только в конфиге и в UI-каталоге (`custom:local_qwen`), а в агент
попадает `custom`.

**Принятое безопасное решение:** ключ без скоупа, ограниченный только именем модели:

```yaml
compression:
  model_thresholds:
    qwen3.6-35b-a3b-64k: 0.75
```

Модель с таким ID существует только у `local_qwen`, поэтому к DeepSeek
(`deepseek/deepseek-v4.1-flash-1017`) ключ примениться не может — проверено вызовом
`resolve_model_threshold`: 0.5 для любой строки провайдера.

Hermes не обновлялся, глобальный порог не менялся.

## 4. Исходный и эффективный порог

| | Значение |
|---|---|
| Глобальный `compression.threshold` | **0.50** (не изменён) |
| `compression.enabled` | **true** (автосжатие включено) |
| `compression.model_thresholds` | `{qwen3.6-35b-a3b-64k: 0.75}` (добавлено) |
| Эффективный порог Qwen | **0.75** |
| Токенов до сжатия | **98 304** |

**Честная оговорка:** до этой правки Qwen уже сжималась на 75%, потому что порог поднимал
системный пол для окон < 512K. Введённый ключ сегодня **поведение не меняет** — он фиксирует
намерение явно и защищает Qwen от будущего повышения глобального порога или изменения константы
пола. Приписывать ему прирост 64K→128K нельзя.

## 5. Расчёт полезного контекста

Служебная часть запроса измерена на реальном дампе `local_qwen`: system 5 564 + 20 инструментов
9 152 = **14 716 токенов** в каждом запросе.

```
Сжатие при            98 304
минус служебное      − 14 716
─────────────────────────────
полезная история    ≈ 83 588 токенов
```

Было на 64K: 55 705 − 14 716 = **≈ 41 000**. Прирост полезной истории — **×2.04**.

## 6. Подтверждение неизменности DeepSeek

Реальный запуск после правки, строка компрессора из `~/.hermes/logs/agent.log`:

```
15:26:27  model=qwen3.6-35b-a3b-64k context_length=131072 threshold=98304 (75%) provider=custom
15:26:31  model=deepseek/deepseek-v4.1-flash-1017 context_length=1000000 threshold=500000 (50%) provider=custom
```

DeepSeek: окно 1 000 000, порог 50% (пол 0.75 не применяется, окно > 512K), сжатие при 500 000 —
**ровно как до изменений**. `diff` конфига с бэкапом:

```
870a871,872
>   model_thresholds:
>     qwen3.6-35b-a3b-64k: 0.75
```

Единственное изменение в `config.yaml` — две строки выше. Провайдер Polza, ключ API, глобальная
модель, `compression.threshold`, `enabled` не тронуты.

## 7. Результаты проверок

| № | Проверка | Результат |
|---|---|---|
| 1 | Отдельная тестовая сессия Qwen создана | **PASS** (`local-b1478866…`, `local-74c3d0ac…`) |
| 2 | Контекст, который видит Hermes | **PASS** — `131072` (лог + `/props`) |
| 3 | Эффективный порог компрессии | **PASS** — `98304 (75%)` в логе агента |
| 4 | Расчёт токенов до сжатия | **PASS** — 98 304; полезных ≈ 83 588 |
| 5 | Сжатие не срабатывает раньше порога | **PASS** — см. §8 |
| 6 | DeepSeek сохранил прежнее поведение | **PASS** — 500 000 (50%) |
| 7 | Автосжатие включено | **PASS** — `compression.enabled: true` |
| 8 | Длинный тест 90–100K | **NOT TESTED** — запрещён ТЗ, не нужен |

## 8. Проверка порога фактическим вызовом

Инстанцирован реальный `ContextCompressor` этой версии (модель, `base_url`, provider `custom`):

```
context_length = 131072
threshold_percent = 0.75
threshold_tokens = 98,304
  prompt= 50,000 -> нет
  prompt= 14,716 -> нет
  prompt= 90,000 -> нет
  prompt= 98,303 -> нет
  prompt= 98,304 -> ДА
  prompt=100,000 -> ДА
```

Срабатывание ровно на границе. В коде условие — `self.last_real_prompt_tokens >= self.threshold_tokens`
в `should_compress_info`; раннего запуска нет.

## 9. Навык local-llm-serving

- **Путь:** `~/.hermes/skills/local-llm-serving/SKILL.md`
- **Размер:** было 196 строк / 12 807 Б → стало 280 строк
- **Версия в frontmatter:** 1.0.0 → **1.1.0**
- **Целостность:** `diff` показывает 1 изменённую строку (номер версии) и 84 добавленных;
  **ни одна существующая инструкция не удалена и не переписана**
- **Добавленный раздел:** `## Verified MAIBENBEN X525 / Qwen3.6-35B-A3B findings — 2026-12-01`
  (11 пунктов по ТЗ + служебная заметка о том, как агентские фреймворки читают окно)

Содержимое раздела: рабочая конфигурация 128K; обязательность `-ub 512`; обязательность
`GGML_CUDA_DISABLE_GRAPHS=1`; причина отказа от q8_0 KV на GPU; результат `--no-kv-offload`;
предел 256K; состояние cgroup; правильная оценка RAM (RSS/PSS против `free`);
управление systemd --user; запрет `pkill -f`; таблица производительности.

Все данные помечены как аппаратно-зависимые для конкретного ноутбука и сборки b12383.

## 10. Резервные копии

```
~/.hermes/skills/local-llm-serving/SKILL.md.bak-20261201
reports/backups/20261201-context-upgrade/local-llm-serving.SKILL.md.bak
reports/backups/20261201-context-upgrade/config.yaml.before-compression-20261201-152301.bak
reports/backups/20261201-context-upgrade/config.yaml.bak            (до работ по контексту)
```

Откат конфига:
```bash
cp reports/backups/20261201-context-upgrade/config.yaml.before-compression-20261201-152301.bak ~/.hermes/config.yaml
# либо точечно
hermes config set compression.model_thresholds '{}'
```
Откат навыка:
```bash
cp ~/.hermes/skills/local-llm-serving/SKILL.md.bak-20261201 ~/.hermes/skills/local-llm-serving/SKILL.md
```

## 11. Изменённые файлы (полный список)

| Файл | Что изменено |
|---|---|
| `~/.hermes/config.yaml` | добавлено `compression.model_thresholds.qwen3.6-35b-a3b-64k: 0.75` (2 строки) |
| `~/.hermes/skills/local-llm-serving/SKILL.md` | раздел от 2026-12-01, версия 1.1.0 |
| `~/.hermes/skills/local-llm-serving/SKILL.md.bak-20261201` | бэкап (создан) |
| `~/…/backups/20261201-context-upgrade/*` | бэкапы конфига и навыка (созданы) |

**Не изменялись:** GGUF, скрипт запуска llama.cpp, параметры 128K, KV-cache, GPU offload,
CPU threads, systemd unit, API Polza, глобальная модель Hermes. Gateway и WebUI не
перезапускались.

## 12. Побочное наблюдение (не входит в ТЗ, но важно)

В 15:11 этот чат получил от Polza:

```
402 INSUFFICIENT_BALANCE: Требуется: 18.53 ₽, доступно: 16.60 ₽
```

Именно поэтому предыдущее вложение не было обработано. Короткие одноразовые запросы при этом
проходят (стоят заметно меньше остатка), но полноценный ход этой сессии уже не оплачивается —
баланс стоит пополнить.
