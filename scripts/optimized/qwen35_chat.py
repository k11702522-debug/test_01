#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Интерактивный чат с локальной Qwen3.6-35B-A3B (llama.cpp, OpenAI-совместимый API).

Только стандартная библиотека Python 3.12 — устанавливать ничего не нужно.

    python3 scripts/optimized/qwen35_chat.py

Сервер запускается отдельно, в своём терминале:

    bash scripts/optimized/run_qwen35_balanced.sh      # контекст 8192
    bash scripts/optimized/run_qwen35_hermes.sh        # контекст 65536, для Hermes

Переменные окружения: QWEN_PORT (8089), QWEN_HOST (127.0.0.1),
QWEN_MAX_TOKENS (2048), QWEN_TEMPERATURE (0.3), QWEN_TIMEOUT (900 с).
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request

HOST = os.environ.get("QWEN_HOST", "127.0.0.1")
PORT = os.environ.get("QWEN_PORT", "8089")
BASE = f"http://{HOST}:{PORT}"
API = f"{BASE}/v1"

# Лимит вывода по умолчанию. Должен быть заметно больше reasoning-бюджета
# сервера (1024 в профиле balanced), иначе рассуждения съедают весь ответ:
# модель тратит ~900 токенов на размышления и до ответа не доходит.
DEFAULT_MAX_TOKENS = int(os.environ.get("QWEN_MAX_TOKENS", "2048"))
READ_TIMEOUT = float(os.environ.get("QWEN_TIMEOUT", "900"))
TEMPERATURE = float(os.environ.get("QWEN_TEMPERATURE", "0.3"))

SYSTEM_PROMPT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "config", "qwen36_system_prompt.txt")


# ────────────────────────────── HTTP ──────────────────────────────

def _request(path: str, payload=None, timeout: float = 10.0):
    url = f"{API}{path}" if path.startswith("/") else path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout)


def get_json(path: str, timeout: float = 10.0) -> dict:
    with _request(path, None, timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def server_info() -> tuple[bool, str, str, int | None]:
    """(ok, model_name, detail, n_ctx) — реальные данные сервера, без догадок."""
    try:
        models = get_json("/models")
    except urllib.error.HTTPError as exc:
        return False, "—", f"HTTP {exc.code} от {API}/models", None
    except urllib.error.URLError as exc:
        return False, "—", f"нет соединения с {BASE} ({exc.reason})", None
    except (TimeoutError, OSError) as exc:
        return False, "—", f"сервер не отвечает: {exc}", None

    entries = models.get("data") or models.get("models") or []
    if not entries:
        return False, "—", "сервер не вернул ни одной модели", None
    name = entries[0].get("id") or entries[0].get("name") or entries[0].get("model") or "—"

    n_ctx = None
    try:
        # /props живёт в корне сервера, а не под /v1 — иначе контекст не читается.
        with urllib.request.urlopen(f"{BASE}/props", timeout=10.0) as resp:
            props = json.loads(resp.read().decode("utf-8"))
        n_ctx = (props.get("default_generation_settings") or {}).get("n_ctx")
    except Exception:  # noqa: BLE001 — /props не обязателен для работы
        pass
    return True, str(name), "подключено", n_ctx


def load_system_prompt() -> tuple[str, str]:
    try:
        with open(SYSTEM_PROMPT_PATH, encoding="utf-8") as fh:
            return fh.read().strip(), ""
    except OSError as exc:
        return "", f"не удалось прочитать {SYSTEM_PROMPT_PATH}: {exc}"


# ────────────────────────── печать статистики ──────────────────────────

def print_stats(st: dict) -> None:
    """Статистика одного ответа. Серверные timings помечаются как серверные."""
    src = "сервер llama.cpp" if st.get("server_timings") else "клиент (оценка по времени)"
    print()
    print("  ┌─ статистика " + "─" * max(4, 58 - len(src)) + f" {src}")
    pn = st.get("prompt_n")
    if pn is None:
        print("  │ вход:      —")
    else:
        cached = st.get("cache_n") or 0
        cached_note = f" (из кэша {cached})" if cached else ""
        print(f"  │ вход:      {pn} ток.{cached_note}")
    if st.get("prefill_tps"):
        print(f"  │ prefill:   {st['prefill_tps']:.1f} ток/с"
              + (f" · {st['prompt_ms'] / 1000:.1f} с" if st.get("prompt_ms") else ""))
    out = st.get("predicted_n")
    if out is not None:
        extra = ""
        if st.get("reasoning_chars"):
            est = min(st["reasoning_chars"] // 4, out)
            extra = f" (в т.ч. рассуждения ≈{est} ток., ответ ≈{out - est} ток.)"
        print(f"  │ выход:     {out} ток.{extra}")
    if st.get("decode_tps"):
        print(f"  │ decode:    {st['decode_tps']:.1f} ток/с")
    else:
        # Честный fallback: это средняя скорость по всему ответу, а не decode.
        print("  │ decode:    — (сервер не прислал timings)")
    print(f"  │ TTFT:      {st['ttft']:.2f} с" if st.get("ttft") is not None else "  │ TTFT:      —")
    if st.get("ttft_any") is not None and st.get("reasoning_chars"):
        print(f"  │ 1-й токен: {st['ttft_any']:.2f} с (включая рассуждения)")
    print(f"  │ всего:     {st['wall']:.2f} с")
    print(f"  │ finish:    {st.get('finish_reason') or '—'}")
    if st.get("avg_tps"):
        print(f"  │ средняя:   {st['avg_tps']:.1f} ток/с (весь ответ / полное время)")
    print("  └" + "─" * 62)
    if st.get("finish_reason") == "length":
        print("  ⚠ ответ оборван по лимиту токенов. Для сложных вопросов: /max 4096")
    if not st.get("answer_chars"):
        print("  ⚠ ответ пуст. Обычно рассуждения заняли весь лимит —")
        print("    увеличьте лимит: /max 4096, либо выключите thinking: /think off")


# ───────────────────────────── генерация ─────────────────────────────

def stream_answer(messages: list[dict], model: str, max_tokens: int, show_reasoning: bool) -> dict:
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": TEMPERATURE,
        "stream": True,
        # b12383 поддерживает оба: usage в финальном чанке и timings сервера.
        "stream_options": {"include_usage": True},
        "timings_per_token": True,
    }
    st: dict = {"answer_chars": 0, "reasoning_chars": 0}
    parts: list[str] = []
    t0 = time.monotonic()
    first_content = None
    first_any = None
    usage = None
    timings = None
    finish_reason = None
    interrupted = False
    try:
        with _request("/chat/completions", payload, timeout=READ_TIMEOUT) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if chunk.get("usage"):
                    usage = chunk["usage"]
                if chunk.get("timings"):
                    timings = chunk["timings"]
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                choice = choices[0]
                if choice.get("finish_reason"):
                    finish_reason = choice["finish_reason"]
                delta = choice.get("delta") or {}
                think = delta.get("reasoning_content")
                piece = delta.get("content")
                if think:
                    if first_any is None:
                        first_any = time.monotonic() - t0
                    st["reasoning_chars"] += len(think)
                    if show_reasoning:
                        sys.stdout.write(think)
                        sys.stdout.flush()
                if piece:
                    if first_any is None:
                        first_any = time.monotonic() - t0
                    if first_content is None:
                        first_content = time.monotonic() - t0
                        if st["reasoning_chars"] and show_reasoning:
                            print("\n─── ответ ───")
                    st["answer_chars"] += len(piece)
                    parts.append(piece)
                    sys.stdout.write(piece)
                    sys.stdout.flush()
    except KeyboardInterrupt:
        interrupted = True
        print("\n  ⏹ генерация прервана (Ctrl+C). В историю ничего не записано.")
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", "replace")[:300]
        except Exception:  # noqa: BLE001
            pass
        print(f"\n  ✖ сервер вернул HTTP {exc.code}: {body or exc.reason}")
        return {"error": True, "wall": time.monotonic() - t0}
    except urllib.error.URLError as exc:
        print(f"\n  ✖ потеря соединения с сервером: {exc.reason}")
        print("    Проверьте, что сервер работает: curl -s http://127.0.0.1:8089/health")
        return {"error": True, "wall": time.monotonic() - t0}
    except (TimeoutError, OSError) as exc:
        print(f"\n  ✖ таймаут/ошибка чтения: {exc}")
        return {"error": True, "wall": time.monotonic() - t0}

    wall = time.monotonic() - t0
    print()

    if timings:
        st.update(server_timings=True,
                  prompt_n=timings.get("prompt_n"), cache_n=timings.get("cache_n"),
                  prompt_ms=timings.get("prompt_ms"), prefill_tps=timings.get("prompt_per_second"),
                  predicted_n=timings.get("predicted_n"), decode_tps=timings.get("predicted_per_second"))
    elif usage:
        st.update(prompt_n=usage.get("prompt_tokens"), predicted_n=usage.get("completion_tokens"))
    if first_content is not None:
        st["ttft"] = first_content
    if first_any is not None:
        st["ttft_any"] = first_any
    st["wall"] = wall
    st["finish_reason"] = finish_reason or ("interrupted" if interrupted else None)
    if st.get("predicted_n") and wall > 0:
        st["avg_tps"] = st["predicted_n"] / wall
    st["interrupted"] = interrupted
    st["_text"] = "".join(parts)
    return st


def nonstream_answer(messages: list[dict], model: str, max_tokens: int) -> dict:
    """Точный режим: ответ целиком, timings сервера без SSE."""
    payload = {"model": model, "messages": messages, "max_tokens": max_tokens,
               "temperature": TEMPERATURE, "stream": False}
    st: dict = {"answer_chars": 0, "reasoning_chars": 0}
    t0 = time.monotonic()
    try:
        with _request("/chat/completions", payload, timeout=READ_TIMEOUT) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print(f"\n  ✖ сервер вернул HTTP {exc.code}: {exc.reason}")
        return {"error": True, "wall": time.monotonic() - t0}
    except urllib.error.URLError as exc:
        print(f"\n  ✖ потеря соединения с сервером: {exc.reason}")
        return {"error": True, "wall": time.monotonic() - t0}
    except (TimeoutError, OSError) as exc:
        print(f"\n  ✖ таймаут/ошибка чтения: {exc}")
        return {"error": True, "wall": time.monotonic() - t0}

    wall = time.monotonic() - t0
    choice = (body.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    text = msg.get("content") or ""
    st["reasoning_chars"] = len(msg.get("reasoning_content") or "")
    st["answer_chars"] = len(text)
    print(text if text else "(пустой ответ)")
    t = body.get("timings") or {}
    usage = body.get("usage") or {}
    if t:
        st.update(server_timings=True,
                  prompt_n=t.get("prompt_n"), cache_n=t.get("cache_n"),
                  prompt_ms=t.get("prompt_ms"), prefill_tps=t.get("prompt_per_second"),
                  predicted_n=t.get("predicted_n"), decode_tps=t.get("predicted_per_second"),
                  ttft=(t.get("prompt_ms") or 0) / 1000 or None)
    elif usage:
        st.update(prompt_n=usage.get("prompt_tokens"), predicted_n=usage.get("completion_tokens"))
    st["wall"] = wall
    st["finish_reason"] = choice.get("finish_reason")
    st["_text"] = text
    if st.get("predicted_n") and wall > 0:
        st["avg_tps"] = st["predicted_n"] / wall
    return st


# ─────────────────────────────── CLI ───────────────────────────────

def help_text(max_tokens: int) -> str:
    return f"""
Команды:
  /help              эта справка
  /reset             очистить историю диалога (системный промпт остаётся)
  /stats             статистика последнего ответа
  /system on|off     дополнительный системный промпт (config/qwen36_system_prompt.txt)
  /think on|off      показывать рассуждения модели (по умолчанию скрыты)
  /max N             лимит токенов ответа (сейчас: {max_tokens})
  /stream on|off     потоковый вывод / точный неразрывный режим
  /exit              выйти (история нигде не сохраняется)

Остальное отправляется модели как вопрос. Ctrl+C прерывает генерацию,
Ctrl+D или /exit — выход.
"""


def main() -> int:
    ok, model, detail, n_ctx = server_info()
    print()
    print("Qwen3.6-35B-A3B")
    print("Локальная инженерная модель")
    print()
    print(f"Статус подключения: {'OK' if ok else 'ERROR'}")
    if not ok:
        print(f"Причина: {detail}")
        print()
        print("Запустите сервер в отдельном терминале:")
        print("  cd ~/Hermes_Workspace/AI_Woodworking_Studio")
        print("  bash scripts/optimized/run_qwen35_balanced.sh")
        return 1
    print(f"Модель: {model}")
    print(f"Контекст: {n_ctx if n_ctx else '—'}")
    print("Inference engine: llama.cpp b12383")
    print(f"Endpoint: {API}")

    system_text, warn = load_system_prompt()
    if warn:
        print(f"  ⚠ {warn}")
    use_system = bool(system_text)
    print(f"Системный промпт: {'включён' if use_system else 'выключен'}"
          f"{' (' + str(len(system_text)) + ' симв.)' if use_system else ''}")
    print("Подсказка: /help — команды, /exit — выход.")
    print()

    history: list[dict] = []
    max_tokens = DEFAULT_MAX_TOKENS
    show_reasoning = False
    streaming = True
    last_stats: dict | None = None

    while True:
        try:
            line = input("вы › ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue

        if line.startswith("/"):
            cmd, _, arg = line.partition(" ")
            cmd = cmd.lower()
            arg = arg.strip().lower()
            if cmd in ("/exit", "/quit", "/q"):
                break
            if cmd == "/help":
                print(help_text(max_tokens))
            elif cmd == "/reset":
                history.clear()
                print("  история очищена")
            elif cmd == "/stats":
                print_stats(last_stats) if last_stats else print("  пока нет ни одного ответа")
            elif cmd == "/system":
                if arg in ("on", "вкл", "1"):
                    if not system_text:
                        print("  файл системного промпта пуст или недоступен")
                    else:
                        use_system = True
                        print(f"  системный промпт включён ({len(system_text)} симв.)")
                elif arg in ("off", "выкл", "0"):
                    use_system = False
                    print("  системный промпт выключен — запросы уходят без него")
                else:
                    print("  использование: /system on | /system off")
            elif cmd == "/think":
                if arg in ("on", "1"):
                    show_reasoning = True
                    print("  рассуждения будут показаны")
                elif arg in ("off", "0"):
                    show_reasoning = False
                    print("  рассуждения скрыты (учитываются в статистике)")
                else:
                    print("  использование: /think on | /think off")
            elif cmd == "/max":
                try:
                    n = int(arg)
                    if n < 64:
                        raise ValueError
                    max_tokens = n
                    print(f"  лимит ответа: {max_tokens} токенов")
                except ValueError:
                    print("  использование: /max 2048 (не меньше 64)")
            elif cmd == "/stream":
                if arg in ("on", "1"):
                    streaming = True
                    print("  потоковый режим")
                elif arg in ("off", "0"):
                    streaming = False
                    print("  неразрывный режим: ответ придёт целиком, timings сервера точные")
                else:
                    print("  использование: /stream on | /stream off")
            else:
                print(f"  неизвестная команда: {cmd} (см. /help)")
            continue

        messages = ([{"role": "system", "content": system_text}] if use_system else []) + history + \
                   [{"role": "user", "content": line}]

        print()
        stats = (stream_answer(messages, model, max_tokens, show_reasoning) if streaming
                 else nonstream_answer(messages, model, max_tokens))
        if stats.get("error"):
            continue

        last_stats = stats
        print_stats(stats)
        if not stats.get("interrupted"):
            history.append({"role": "user", "content": line})
            history.append({"role": "assistant", "content": stats.get("_text") or "(пусто)"})
        # Держим историю компактной: контекст сервера 8192 (balanced).
        if len(history) > 12:
            del history[:2]
        print()

    print("Чат завершён. Сервер продолжает работать: остановите его отдельно (pkill -x llama-server).")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nВыход.")
        sys.exit(130)
