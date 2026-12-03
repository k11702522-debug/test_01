#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Перебор конфигураций llama-server на одной и той же модели.
Для каждой: старт → /health → прогрев → замер → останов → строка в logs/bench.csv.

Использование: bench_configs.py
"""
import json
import os
import signal
import subprocess
import time
import urllib.request

BASE = os.path.expanduser("~/Hermes_Workspace/AI_Woodworking_Studio")
LL = os.path.join(BASE, "tools/llamacpp/b12383")
BIN = os.path.join(LL, "llama-b12383")
MODEL = os.path.join(BASE, "models/qwen3.6-35b-a3b/Qwen3.6-35B-A3B-Q4_K_M.gguf")
PROMPT = os.path.join(BASE, "tests/warmup2.txt")
LONG = os.path.join(BASE, "tests/long_prompt.txt")
CSV = os.path.join(BASE, "logs/bench.csv")

ENV = dict(os.environ)
ENV["LD_LIBRARY_PATH"] = BIN + ":" + os.path.join(LL, "cudart-llama-b12383-bin-ubuntu-cuda-12.8-x64")

CONFIGS = [
    ("t6_b512_ub128_ncmoe40", ["-t", "6", "-b", "512", "-ub", "128", "-ncmoe", "40"]),
    ("t4_b512_ub128_ncmoe40", ["-t", "4", "-b", "512", "-ub", "128", "-ncmoe", "40"]),
    ("t8_b512_ub128_ncmoe40", ["-t", "8", "-b", "512", "-ub", "128", "-ncmoe", "40"]),
    ("t6_b2048_ub512_ncmoe40", ["-t", "6", "-b", "2048", "-ub", "512", "-ncmoe", "40"]),
    ("t6_b512_ub128_ncmoe39", ["-t", "6", "-b", "512", "-ub", "128", "-ncmoe", "39"]),
]


def wait_health(timeout=180):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen("http://127.0.0.1:8089/health", timeout=3) as r:
                if json.loads(r.read()).get("status") == "ok":
                    return time.time() - t0
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1.5)
    raise RuntimeError("health timeout")


def ask(prompt_file, max_tokens, no_thinking=True):
    payload = {
        "model": "qwen3.6-35b-a3b",
        "messages": [{"role": "user", "content": open(prompt_file, encoding="utf-8", errors="replace").read()}],
        "max_tokens": max_tokens,
        "temperature": 0.2,
        "stream": False,
    }
    if no_thinking:
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    req = urllib.request.Request("http://127.0.0.1:8089/v1/chat/completions",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        b = json.loads(r.read())
    return b.get("timings") or {}, time.time() - t0


def vram():
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used,memory.free", "--format=csv,noheader,nounits"],
        text=True).strip()
    used, free = [x.strip() for x in out.split(",")]
    return int(used), int(free)


rows = []
if not os.path.exists(CSV):
    with open(CSV, "w") as f:
        f.write("config,load_s,decode_tps,prefill_tps,prompt_n,pred_n,vram_used,vram_free,wall_s\n")

for name, extra in CONFIGS:
    proc = subprocess.Popen(
        [os.path.join(BIN, "llama-server"), "--model", MODEL, "--host", "127.0.0.1",
         "--port", "8089", "-ngl", "99", "-fa", "on", "-c", "4096", "-np", "1",
         "-lm", "mmap", "--jinja"] + extra,
        env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        load = wait_health()
        time.sleep(1)
        ask(PROMPT, 24)                       # прогрев
        t1, wall1 = ask(PROMPT, 200)          # декод
        t2, wall2 = ask(LONG, 48)             # prefill на длинном промпте
        used, free = vram()
        row = {
            "config": name, "load_s": round(load, 1),
            "decode_tps": round(t1.get("predicted_per_second", 0), 2),
            "prefill_tps": round(t2.get("prompt_per_second", 0), 2),
            "prompt_n": t2.get("prompt_n"), "pred_n": t1.get("predicted_n"),
            "vram_used": used, "vram_free": free, "wall_s": round(wall1, 1),
        }
        print(json.dumps(row, ensure_ascii=False), flush=True)
        rows.append(row)
        with open(CSV, "a") as f:
            f.write(",".join(str(row[k]) for k in
                             ["config", "load_s", "decode_tps", "prefill_tps", "prompt_n",
                              "pred_n", "vram_used", "vram_free", "wall_s"]) + "\n")
    finally:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        time.sleep(3)

print("\nИТОГ:")
for r in rows:
    print(f"  {r['config']:<26} decode {r['decode_tps']:6.2f} т/с | prefill {r['prefill_tps']:7.2f} т/с | "
          f"VRAM {r['vram_used']} МиБ (free {r['vram_free']}) | загрузка {r['load_s']} с")
