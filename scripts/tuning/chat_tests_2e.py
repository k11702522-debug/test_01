#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Три контрольных вопроса этапа 2E через тот же SSE-путь, что и чат-клиент.

Сохраняет полный текст ответа и серверные timings в logs/quality/2e_test*.json,
чтобы отчёт опирался на артефакты, а не на память.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:8089"
API = f"{BASE}/v1"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "logs/quality")
SYS = open(os.path.join(ROOT, "config/qwen36_system_prompt.txt"), encoding="utf-8").read().strip()

TESTS = {
    1: ("мебельная инженерия",
        "Я хочу сделать небольшой шкаф из берёзовой фанеры 18 мм. Какие исходные "
        "параметры нужно уточнить перед проектированием? Не придумывай размеры, "
        "которых я не сообщал."),
    2: ("Python",
        "Напиши Python-функцию, которая рассчитывает размеры двух боковых стенок и "
        "верхней и нижней панелей корпусного шкафа. Используй миллиметры, фанеру 18 мм, "
        "проверяй положительные размеры и возвращай JSON. Затем объясни формулы."),
    3: ("противоречие в задании",
        "Предлагаю изготовить одну цельную деталь шириной 1800 мм из фанеры 1525 × 1525 мм. "
        "Проверь выполнимость и предложи варианты."),
}


def cpu_temp():
    try:
        out = subprocess.run(["sensors"], capture_output=True, text=True, timeout=5).stdout
        m = re.search(r"Package id 0:\s+\+([\d.]+)", out)
        return float(m.group(1)) if m else None
    except Exception:  # noqa: BLE001
        return None


def cool(target=65.0, limit=240):
    t0 = time.time()
    while time.time() - t0 < limit:
        t = cpu_temp()
        if t is not None and t <= target:
            print(f"  температура {t:.0f} °C — ок", flush=True)
            return t
        time.sleep(5)
    print(f"  охлаждение не дождались ({cpu_temp()} °C), продолжаем", flush=True)
    return cpu_temp()


def ask(question, max_tokens=2400):
    payload = {"model": "qwen3.6-35b-a3b",
               "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": question}],
               "max_tokens": max_tokens, "temperature": 0.3, "stream": True,
               "stream_options": {"include_usage": True}, "timings_per_token": True}
    req = urllib.request.Request(f"{API}/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    parts, think = [], []
    timings = usage = None
    finish = None
    t0 = time.monotonic()
    ttft = None
    with urllib.request.urlopen(req, timeout=900) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            ch = json.loads(data)
            if ch.get("timings"):
                timings = ch["timings"]
            if ch.get("usage"):
                usage = ch["usage"]
            for c in ch.get("choices") or []:
                if c.get("finish_reason"):
                    finish = c["finish_reason"]
                d = c.get("delta") or {}
                if d.get("reasoning_content"):
                    if ttft is None:
                        ttft = time.monotonic() - t0
                    think.append(d["reasoning_content"])
                if d.get("content"):
                    if ttft is None:
                        ttft = time.monotonic() - t0
                    parts.append(d["content"])
    wall = time.monotonic() - t0
    text = "".join(parts)
    return {"text": text, "reasoning": "".join(think),
            "timings": timings, "usage": usage, "finish_reason": finish,
            "wall_s": round(wall, 2), "ttft_s": round(ttft, 2) if ttft else None,
            "temp_c": cpu_temp()}


def main():
    which = [int(a) for a in sys.argv[1:]] or [1, 2, 3]
    os.makedirs(OUT, exist_ok=True)
    for n in which:
        title, q = TESTS[n]
        print(f"\n=== Тест {n}: {title} ===", flush=True)
        cool()
        r = ask(q)
        r["question"] = q
        r["title"] = title
        path = os.path.join(OUT, f"2e_test{n}.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(r, fh, ensure_ascii=False, indent=2)
        t = r["timings"] or {}
        print(f"  prompt_n={t.get('prompt_n')} cache_n={t.get('cache_n')} "
              f"prefill={round(t.get('prompt_per_second', 0), 1)} tok/s "
              f"decode={round(t.get('predicted_per_second', 0), 1)} tok/s "
              f"predicted={t.get('predicted_n')} wall={r['wall_s']}s "
              f"ttft={r['ttft_s']}s finish={r['finish_reason']} temp={r['temp_c']}", flush=True)
        print(f"  символов ответа: {len(r['text'])}, рассуждений: {len(r['reasoning'])}", flush=True)
        print(f"  сохранено: {path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
