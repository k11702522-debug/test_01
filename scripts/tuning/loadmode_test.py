#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Сравнение режимов загрузки весов: mmap / none / dio (mlock не используется).

Короткий тест: загрузка модели -> метрики памяти -> один короткий запрос.
Так измеряется именно то, чем режимы различаются (RSS, page cache, swap,
MemAvailable, скорость загрузки), без длинного прогрева, который упирается
в 95 °C.

Важно: прогоны с none/dio выделяют ~20 ГБ анонимной памяти и вытесняют
mmap-страницы модели из page cache. Запускать ТОЛЬКО на переднем плане:
фоновые задачи Hermes ограничены cgroup memory.max = 4 ГиБ и получают OOM.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_bench as L  # noqa: E402

OUT = os.path.join(L.BASE, "reports/phase_02d_loadmode.md")
MODES = ["mmap", "none", "dio"]


def one(mode):
    args = ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-np", "1", "-lm", mode,
            "-t", "4", "-tb", "8", "-b", "3072", "-ub", "1024",
            "-ctk", "q8_0", "-ctv", "q8_0", "-c", "8192",
            "--jinja", "--reasoning-format", "deepseek"]
    L.kill_servers()
    L.warm_page_cache()
    L.wait_cooldown(50.0)
    t0 = time.time()
    proc, log, load_s, holder, fh = L.start_server(args, f"lm_{mode}", wait=420)
    s = L.Sampler(holder)
    s.start()
    rec = {"mode": mode, "load_s": load_s}
    try:
        r1 = L.ask(8089, "Кратко: чем отличается фанера ФК от ФСФ? Три пункта.", max_tokens=96)
        r2 = L.ask(8089, open(os.path.join(L.BASE, "tests/mid_prompt.txt"),
                              encoding="utf-8").read(), max_tokens=64)
        rec.update(decode_tps=r1["decode_tps"], prefill_tps=r2["prompt_tps"],
                   prompt_n=r2["prompt_n"], ttft_s=r2["ttft_s"])
    except Exception as e:  # noqa: BLE001
        rec["error"] = str(e)[:200]
    s.stop_flag.set()
    time.sleep(0.3)
    sm = s.summary()
    rec.update({k: sm.get(k) for k in ("rss_max", "rss_anon_max", "mem_avail_min",
                                       "cached_min", "swap_used_max", "vram_peak",
                                       "vram_free_min", "cpu_pkg_max", "abort_reason")})
    # RSS сразу после загрузки, до запросов
    L.stop_server(proc, fh)
    L.kill_servers()
    print(json.dumps(rec, ensure_ascii=False), flush=True)
    return rec


def main():
    rows = [one(m) for m in MODES]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(os.path.join(L.BASE, "logs/tuning/loadmode.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print("\n| режим | загрузка, с | RSS, МиБ | анонимная, МиБ | MemAvailable min, МиБ | "
          "page cache min, МиБ | swap, МиБ | prefill | decode |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in rows:
        print(f"| `-lm {r['mode']}` | {r['load_s']} | {r.get('rss_max')} | {r.get('rss_anon_max')} | "
              f"{r.get('mem_avail_min')} | {r.get('cached_min')} | {r.get('swap_used_max')} | "
              f"{r.get('prefill_tps')} | {r.get('decode_tps')} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
