# QWEN OPTIMIZATION CHECKPOINT

Обновляется после каждого завершённого этапа. При возобновлении: прочитать этот файл,
проверить фактическое состояние (`systemctl --user status hermes-qwen-llama.service`,
`ss -ltnp | grep 8089`), продолжить с первого незавершённого этапа.

## Состояние на 2026-11-28 23:08 (+05)

- Управляющая модель чата: DeepSeek `deepseek/deepseek-v4.1-flash-1017` (custom:polza) — активна.
- WebUI: работает, `127.0.0.1:8787`, pid 34416.
- `hermes-qwen-llama.service`: **inactive (dead)** на момент начала работ; порт 8089 свободен.
  В журнале: при предыдущей остановке llama-server сбросил core (SIGABRT на shutdown, pid 52335).
- Резервная копия (до изменений): `~/.hermes/backups/qwen-final-optimization/20261128-230751/`
  (unit-файл, common.sh, run_qwen35_hermes.sh, фрагменты config.yaml).
- Hardware: i5-12450H, 32 GiB RAM (MemAvailable ~26 GiB), swap 2 GiB (16.7 MiB занято),
  RTX 3050 Laptop 4096 MiB (96 MiB занято при простое), CPU package 54 °C, GPU 50 °C.
- cgroup: текущая оболочка в `/user.slice/.../app.slice/...vte-spawn-*.scope`; все родители
  (app.slice → user@1000.service → user.slice) `memory.max = max`. Лимита 4 ГиБ нет.
- GGUF: `models/qwen3.6-35b-a3b/Qwen3.6-35B-A3B-Q4_K_M.gguf` = 20 542 732 576 байт (19.13 GiB).
- llvm/llama.cpp: build 12383 (commit c56be864f). `--load-mode` поддержан, `--cache-prompt`,
  `--cache-reuse`, `--cache-idle-slots`, `-cram/--cache-ram` есть.
- Конфиг Hermes: `providers.local_qwen` = http://127.0.0.1:8089/v1, chat_completions,
  default_model `qwen3.6-35b-a3b-64k`. Глобальная модель — DeepSeek (не трогаем).

## Этапы

| Этап | Статус |
|---|---|
| 0. Checkpoint + бэкап | DONE 23:08 |
| I. Аудит архитектуры | DONE (PASS) |
| II. Threads -t 4 vs -t 5 | ЗАКРЫТ: `-t 4` закреплён; `-t 5` NOT TESTED (упор в охлаждение, решение владельца) |
| III. Load mode mmap vs none | NOT TESTED (перепроверка); mmap оставлен по прежним измерениям |
| IV. Prompt caching | DONE (PASS: 1322/1326 из кэша, TTFT 0,23 с) |
| V. Прочие параметры | DONE (анализ, изменений не требуется) |
| VI. Выбор и закрепление конфигурации | DONE (stop/start, cmdline идентична) |
| VII. Интеграция Hermes | DONE (providers OK, tool_calls OK) |
| VIII. Финальное состояние | DONE (active, health ok, 127.0.0.1:8089) |
| Памятка + отчёт | DONE (HERMES_WEBUI_ПАМЯТКА.md, QWEN_FINAL_OPTIMIZATION_2026-11-28.md) |

## Журнал

- 23:07 старт; прочитано ТЗ; создан бэкап.
- 23:10 служба запущена (PID 55030), /health OK за 10 с, /v1/models отдаёт `qwen3.6-35b-a3b-64k`,
  шаблон содержит tools, n_ctx 65536, VRAM 3393 МиБ занято / 378 МиБ свободно на простое.
- 23:12 аудит памяти: VmRSS 19,27 ГиБ (RssFile 18,8 ГиБ = mmap GGUF), RssAnon 0,3 ГиБ;
  `memory.current` 3,2 Г (file 2,9 Г) — file-backed страницы GGUF учтены в других cgroup;
  `memory.events` oom/oom_kill = 0. Расхождение RSS/systemd объяснено, не является утечкой.
- 23:14 первый прогон t4 (сэмплер без температур) — отброшен.
- 23:20 **ключевая находка**: при старте с 49 °C пакет выходит на 93–97 °C за ~1 с и держится
  91–95 °C; 3 замера по 512 токенов подряд прерваны по правилу ≥95 °C (abort=1,
  `package_throttle_count` +2 200 за прогон). При старте с 86 °C (тёплый радиатор, вентилятор
  уже на оборотах) 4 потока держат 83–91 °C. То есть пик — холодный старт + турбо-буст,
  а не число потоков.
- 23:26 baseline t4 (строгий протокол, остывание до 50 °C перед каждым замером): все 3 замера
  оборваны на 29–50 токенах, пик 95–97 °C. Decode на тёплом радиаторе ≈27 ток/с.
- 23:31 по решению владельца: перебор потоков прекращён (`-t 4` закреплён), разрешён замер
  ограничения частоты. `sudo` недоступен (пароль), проверен user-level `powerprofilesctl
  set power-saver`: пик 81 °C, decode 9,4 ток/с, prefill 240 — неприемлемо, профиль возвращён
  в `balanced` (EPP `balance_performance`).
- 23:35 prompt caching подтверждён: 1322/1326 токенов из кэша, TTFT 0,23 с; добавление хода —
  22 новых токена, 0,82 с. Ограничение: `-np 1` → один слот, чаты вытесняют кэш.
- 23:38 tool calling через `/v1/chat/completions`: `finish_reason=tool_calls`, аргументы верные.
- 23:41 обнаружено: каждая остановка давала SIGABRT + core dump 1–2 ГиБ (всего 3,2 ГБ).
  Добавлен drop-in `~/.config/systemd/user/hermes-qwen-llama.service.d/10-shutdown.conf`
  (`KillSignal=SIGINT`, `TimeoutStopSec=30`): stop стал мгновенным, дампов нет.
- 23:44 служба перезапущена, конфигурация сохранилась; health OK за 2 с, RSS 19,27 ГиБ,
  swap 0, VRAM 3393/378 МиБ, WebUI 200. Служба оставлена запущенной, автозапуск выключен.
- 23:50 обновлена памятка, написан итоговый отчёт.
