# Локальные GGUF-модели: шпаргалка

Единая инфраструктура для запуска GGUF-моделей через `llama-server` (llama.cpp) и
подключения к ним CLI-агентов: Hermes Agent, Claude Code и любых OpenAI-совместимых клиентов.

Машина: i5-12450H, 32 ГБ RAM, RTX 3050 Laptop 4 ГБ VRAM. Поэтому все модели запускаются
в гибридном режиме: внимание и «плотные» веса — на GPU, эксперты MoE — в RAM.

---

## 1. Что где лежит

| Модель | Файл | Размер | Alias в API | Скорость (замер) |
|---|---|---|---|---|
| Qwen3.6-35B-A3B Q4_K_M | `~/models/qwen3.6-35b-a3b/Qwen3.6-35B-A3B-Q4_K_M.gguf` | 20,5 ГБ | `qwen3.6-35b-a3b` | ~20–25 ток/с |
| Ornith-1.5-35B-A3B Q4_K_M | `~/models/ornith-1.5-35b-a3b/Ornith-1.5-35B-A3B-Q4_K_M.gguf` | 21,9 ГБ | `ornith-1.5-35b-a3b` | ~16–25 ток/с |
| Inkling-2-Mini UD-Q4_K_XL | `~/models/inkling-2-mini/Inkling-2-Mini-UD-Q4_K_XL.gguf` | 17,6 ГБ | `inkling-2-mini` | ~7 ток/с, prefill ~22 ток/с |

Файл Qwen физически остался в `~/Hermes_Workspace/AI_Woodworking_Studio/models/qwen3.6-35b-a3b/`,
в `~/models` на него лежит симлинк — ничего не удалялось и не дублировалось.

Inkling-2-Mini — это «зацикленный» трансформер (`inkling2_loop`): 24 слоя, средние слои
проходят три раза. На 4 ГБ VRAM он работает, но медленно: эксперты живут в RAM, а
host-операции MoE нельзя отдавать на GPU (см. §5). Для агентов с большим системным
промптом он практически непригоден, для коротких диалогов — годится.

| Компонент | Путь |
|---|---|
| llama.cpp b12931 (CUDA 12.8) | `~/opt/llama.cpp/llama-b12931/` |
| CUDA runtime (cudart 12.8) | `~/opt/llama.cpp/cudart-llama-b12931-bin-ubuntu-cuda-12.8-x64/` |
| Лаунчер | `~/bin/llm` (симлинк `~/.local/bin/llm`) |
| Обёртки | `~/bin/run-qwen`, `~/bin/run-ornith`, `~/bin/run-inkling` |
| Claude Code на локальной модели | `~/bin/claude-local` |
| Реестр моделей | `~/.config/llm/models.conf` |
| Исправленные шаблоны чата | `~/.config/llm/templates/{qwen,ornith}.jinja` |
| Метаданные GGUF | `~/bin/gguf-info` |

---

## 2. Быстрый старт

```bash
llm list                 # что есть в реестре
llm start qwen           # поднять модель на 127.0.0.1:8080 (в фоне)
llm switch ornith        # остановить текущую и запустить другую
llm status               # что запущено, контекст, VRAM
llm logs qwen            # живой журнал сервера
llm stop                 # остановить всё
```

Короткая версия для повседневной работы: `~/Hermes_Workspace/ПАМЯТКА_МОДЕЛИ.md`.

Короткие команды-обёртки:

```bash
run-qwen                 # = llm start qwen
run-ornith               # = llm start ornith
run-inkling              # = llm start inkling
```

Одновременно работает только одна модель: 32 ГБ RAM не вмещают две.

Проверка, что сервер жив и что за модель отвечает:

```bash
curl -s http://127.0.0.1:8080/health      # {"status":"ok"}
curl -s http://127.0.0.1:8080/v1/models   # alias модели
```

`llm start` поднимает сервер как transient-сервис systemd (`llm-<имя>.service`).
Поэтому он не попадает в «песочницу» с лимитом памяти (иначе модель не убивается по OOM,
а начинает читать веса с диска и работает в 10 раз медленнее), а останавливается
корректно по SIGINT — без core dump.

Команда возвращается сразу после загрузки модели (обычно 20–60 с) и печатает адреса.

---

## 3. Подключение агентов

Адрес для всех клиентов: **http://127.0.0.1:8080**
API-ключ: любой непустой (например `sk-local`). Сервер слушает только localhost и ключ не проверяет.

| Протокол | База | Эндпоинт |
|---|---|---|
| OpenAI | `http://127.0.0.1:8080/v1` | `/chat/completions` |
| Anthropic | `http://127.0.0.1:8080` | `/v1/messages` |
| Веб-чат llama.cpp | `http://127.0.0.1:8080` | — |

Имя модели в запросе = alias из таблицы в §1.

### Claude Code

Готовая обёртка (не меняет глобальные настройки Claude Code):

```bash
llm start ornith
claude-local                    # интерактивно
claude-local -p "объясни код"   # one-shot
```

Что подставляет обёртка:

| Переменная | Значение |
|---|---|
| `ANTHROPIC_BASE_URL` | `http://127.0.0.1:8080` |
| `ANTHROPIC_AUTH_TOKEN` | `sk-local` |
| `ANTHROPIC_MODEL` | alias запущенной модели |
| `CLAUDE_CODE_MAX_CONTEXT_TOKENS` | `65536` (реальное окно сервера) |
| `CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS` | `1` |
| `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` | `1` |

Если хотите включить насовсем — добавьте в `~/.claude/settings.json` блок `env`
(сначала сделайте резервную копию файла):

```json
{
  "env": {
    "ANTHROPIC_BASE_URL": "http://127.0.0.1:8080",
    "ANTHROPIC_AUTH_TOKEN": "sk-local",
    "ANTHROPIC_MODEL": "ornith-1.5-35b-a3b",
    "ANTHROPIC_SMALL_FAST_MODEL": "ornith-1.5-35b-a3b",
    "CLAUDE_CODE_MAX_CONTEXT_TOKENS": "65536",
    "CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS": "1",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"
  }
}
```

После этого **все** сессии `claude` пойдут на локальную модель. Чтобы вернуться к
облачной — удалите блок `env`.

### Claude Code внутри Herdr

Herdr запускает агентов по таблице `programs.json` (а не по `shared.json` — тот лишь кэш,
который приложение перезаписывает). Чтобы кнопка «Claude Code» в меню Herdr поднимала
локальную модель, в `~/.config/herdr-app/programs.json` добавлено:

```json
{ "programs": { "claude": { "run": ["/home/konstantin/bin/claude-local"] } } }
```

Сервер должен быть запущен заранее; вкладки, открытые до этой правки, остаются на
облачном Claude (выйти — `/exit`, затем `claude-local`).

Почему нужен исправленный шаблон: Claude Code вставляет системные сообщения не только
в начало диалога. Родной Jinja-шаблон Qwen/Ornith на это отвечает ошибкой 500
(`System message must be at the beginning`). Копии шаблонов в
`~/.config/llm/templates/` отличаются одной правкой: системное сообщение в середине
диалога превращается в `user`. Разбор ` thinking` при этом сохранён.

### Hermes Agent

Провайдер `local_llm` прописан в `~/.hermes/config.yaml`:

```yaml
providers:
  local_llm:
    api: http://127.0.0.1:8080/v1
    transport: chat_completions
    default_model: qwen3.6-35b-a3b
```

Переключение в текущей сессии (модель должна быть запущена):

```
/model local_llm/qwen3.6-35b-a3b
/model local_llm/ornith-1.5-35b-a3b
/model local_llm/inkling-2-mini
```

Разовая сессия из терминала:

```bash
hermes chat --provider local_llm -m ornith-1.5-35b-a3b
```

Вернуться на облачную модель: `/model deepseek/deepseek-v4.1-flash-1017`.

Ограничение Hermes: локальный сервер обязан отдавать **не меньше 64 000 токенов**
контекста, иначе Hermes откажется его использовать. Поэтому `-c 65536` — минимум,
он уже стоит по умолчанию. Hermes читает окно из `/props` сервера, а не из своего конфига.

Важно: Hermes кэширует найденное окно в запущенном процессе. Если поменять `-c` на том же
порту, нужно перезапустить шлюз: `hermes gateway restart --yes` (из другого терминала).

### Любой другой агент (Codex CLI, aider, Cline, скрипт)

```bash
export OPENAI_BASE_URL=http://127.0.0.1:8080/v1
export OPENAI_API_KEY=sk-local
```

Проверка одним запросом:

```bash
curl -s http://127.0.0.1:8080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen3.6-35b-a3b","max_tokens":2048,
       "messages":[{"role":"user","content":"Привет! Кто ты?"}]}'
```

`max_tokens` берите не меньше 2048: модели сначала «думают», и при маленьком лимите
ответ приходит пустым с `finish_reason: length`.

---

## 4. Как добавить четвёртую модель

1. Скачать GGUF в `~/models/<имя>/`:

```bash
mkdir -p ~/models/my-model
curl -fL -C - -o ~/models/my-model/model.gguf \
  "https://huggingface.co/<repo>/resolve/main/<file>.gguf"
```

2. Добавить строку в `~/.config/llm/models.conf`:

```
my-model|/home/konstantin/models/my-model/model.gguf|my-model|99|40|65536|q8_0||
```

Поля: `имя | путь | alias | ngl | ncmoe | ctx | kv | mmproj | доп. флаги`.

3. Посмотреть метаданные (слои, эксперты, контекст, квант):

```bash
gguf-info ~/models/my-model/model.gguf
```

4. Запустить и проверить VRAM:

```bash
llm start my-model
nvidia-smi --query-gpu=memory.used,memory.free --format=csv
```

- `cudaMalloc out of memory` в журнале (`llm logs my-model`) → увеличьте `ncmoe`
  на 4–8 (больше экспертов в RAM) и перезапустите.
- Свободно больше ~800 МиБ VRAM → можно уменьшить `ncmoe` и ускорить модель.

5. Если модель — MoE с большим числом экспертов и падает с гигантским CUDA-буфером
   (как Inkling), добавьте в девятое поле `--no-op-offload`.

6. Обёртка по желанию:

```bash
printf '#!/usr/bin/env bash\nexec "%s/bin/llm" start my-model "$@"\n' "$HOME" > ~/bin/run-my-model
chmod +x ~/bin/run-my-model
ln -sfn ~/bin/run-my-model ~/.local/bin/run-my-model
```

---

## 5. Флаги и почему именно так

| Флаг | Значение | Причина |
|---|---|---|
| `-ngl 99` | все слои, которые влезут, на GPU | ускоряет attention и плотные слои |
| `-ncmoe N` | первые N MoE-слоёв в RAM | 4 ГБ VRAM не вмещают экспертов 35B-модели |
| `-c 65536` | контекст 64K | минимум для Hermes; хватает большинству задач |
| `-ctk/-ctv q8_0` | KV-кэш в q8_0 | экономия VRAM без заметной потери качества |
| `-ub 768` | размер физического батча | prefill в 3–4 раза быстрее, чем при 128 |
| `-t 4 -tb 8` | 4 потока генерации, 8 prefill | больше — перегрев 95 °C без выигрыша |
| `-lm mmap` | веса через page cache | быстрый старт, память не дублируется |
| `--jinja` | шаблон чата из модели | без него не работают tool calls |
| `--reasoning-budget 1024` | лимит «размышлений» | иначе thinking съедает весь ответ |

Профиль на 128K контекста (только Qwen, если реально нужен длинный контекст):

```bash
llm start qwen --ctx 131072 --kv q4_0
```

Лаунчер сам поставит `-ub 512` и отключит CUDA-графы — иначе не хватает VRAM.
Ниже 64K Hermes работать не будет.

### Особенности отдельных моделей

**Ornith-1.5-35B-A3B**: архитектура `qwen35moe`, 41 слой, 256 экспертов (8 активных),
гибридное внимание (3 линейных слоя + 1 полный). Работает с теми же флагами, что Qwen.

**Inkling-2-Mini**: 24 слоя, 128 экспертов, loop-ядро проходит 3 раза. Два отличия:

- `ncmoe 24` — все эксперты в RAM (при 20 не хватает VRAM: один слой экспертов ≈1,35 ГБ);
- `--no-op-offload` — без него llama.cpp резервирует ~7 ГБ CUDA-буфера под
  host-операции MoE и падает с OOM даже при `-ngl 0`. С флагом работает:
  VRAM 3,5 ГБ, но операции MoE идут на CPU, поэтому prefill ~22 ток/с.

---

## 6. Если что-то пошло не так

**Порт занят.** `llm start` скажет, кто держит порт. Остановите старый сервер:
`llm stop` (свои) или `systemctl --user stop hermes-qwen-llama.service` (старый сервис на 8089).

**Пустой ответ, `finish_reason: length`.** Мало `max_tokens` — модель потратила всё на
рассуждения. Ставьте ≥2048.

**`cudaMalloc out of memory` при старте.** Увеличьте `ncmoe` в `models.conf`.
Если буфер гигантский (5–8 ГБ при маленьких весах) — это op-offload, добавьте `--no-op-offload`.

**Медленно (единицы токенов в секунду).** Проверьте `free -h`: если swap занят, веса
вытесняются на диск. Закройте лишние программы, не держите два сервера. Первый запрос
после старта всегда медленный (чтение 20 ГБ с диска), дальше — page cache.

**Сервер не поднимается.** `llm logs <имя>` покажет причину: чаще всего опечатка в пути
к модели или нехватка памяти.

**Обновить llama.cpp.** Скачайте свежий релиз с
`https://github.com/ggml-org/llama.cpp/releases` (нужны
`llama-bXXXXX-bin-ubuntu-cuda-12.8-x64.tar.gz` и такой же `cudart`), распакуйте в
`~/opt/llama.cpp/`, поправьте `ROOT`/`BIN_DIR`/`CUDART` в `~/bin/llm`.

**Автозапуск при входе** (если понадобится): `llm start` создаёт transient-юнит, он не
переживает перезагрузку. Для постоянного автозапуска сделайте обычный юнит в
`~/.config/systemd/user/` с `ExecStart=/bin/bash ~/bin/llm run <имя>` и `WantedBy=default.target`.

---

## 7. Проверено на этой машине (03.12.2026)

| Проверка | Qwen3.6 | Ornith-1.5 | Inkling-2-Mini |
|---|---|---|---|
| `/health`, `n_ctx = 65536` | ok | ok | ok |
| Ответ на вопрос | «Париж» | «Париж» | «Париж» |
| Tool calling (`finish_reason: tool_calls`) | да | да | да |
| Anthropic `/v1/messages` | да | да | да |
| Claude Code (`claude-local -p`) | да | да | не проверялся (медленно) |
| Hermes (`hermes chat --provider local_llm`) | — | да, 1m04s | — |
| VRAM после загрузки | 3,4 / 4,1 ГБ | 3,0 / 4,1 ГБ | 3,5 / 4,1 ГБ |
| Остановка `llm stop` | чисто, без core dump | чисто | чисто |

Замеры на коротких промптах при работающих фоновых загрузках, поэтому цифры скорости
скорее занижены. Точные бенчмарки — в `~/Hermes_Workspace/AI_Woodworking_Studio/reports/`.
