#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Контролируемый A/B перебор конфигураций llama-server b12383.

Использование:
    python3 bench_matrix.py <phase>
    phase: A1 A2 A3 A4 A5 A6 A7 A8 A9 C1 D1 ...

Каждый прогон: охлаждение -> старт -> замер -> стоп -> строки в CSV.
Ничего в системе не меняется, исходные скрипты не трогаются.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_bench as L  # noqa: E402

BASE = L.BASE
CSV = os.path.join(BASE, "reports/phase_02d_qwen35_benchmarks.csv")
LONG = os.path.join(BASE, "tests/long_prompt.txt")
MID = os.path.join(BASE, "tests/mid_prompt.txt")
SHORT = os.path.join(BASE, "tests/warmup2.txt")

# Этапы, где меряем полным длинным промптом (2400 токенов). Остальные — mid (~1200),
# чтобы не упираться в 95 °C на каждом прогоне: удельная скорость prefill от длины
# промпта на этом диапазоне не зависит (проверено: 94,9 / 97,9 / 97,2 / 97,4 ток/с
# на отрезках 512 / 1024 / 1536 / 2048 токенов).
LONG_PHASES = {"A9", "F1", "F2"}

FIELDS = ["phase", "config", "rep", "pset", "load_s", "prefill_tps", "decode_tps", "decode_short_tps",
          "ttft_s", "wall_s", "prompt_n", "pred_n", "vram_peak", "vram_free_min",
          "gpu_temp_max", "gpu_power_max", "cpu_pkg_max", "cpu_pkg_med",
          "mem_avail_min", "cached_min", "swap_used_max", "swapout_kib",
          "rss_max", "rss_anon_max", "abort", "notes"]

# ---------------------------------------------------------------------------
# Конфигурации.  База для сравнения — профиль ТЗ (последовательность 2026-11-14).
# ---------------------------------------------------------------------------
BASE_TZ = ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
           "-lm", "mmap", "-t", "6", "-b", "512", "-ub", "128", "--jinja",
           "--reasoning-format", "deepseek"]

CONFIGS = {
    # --- S: база + весь веер batch/ubatch (один промпт-набор P1mid) --------
    "S": [
        ("base_tz_b512_ub128", BASE_TZ),
        ("b2048_ub512", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                         "-lm", "mmap", "-t", "6", "-b", "2048", "-ub", "512",
                         "--jinja", "--reasoning-format", "deepseek"]),
        ("b3072_ub512", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                         "-lm", "mmap", "-t", "6", "-b", "3072", "-ub", "512",
                         "--jinja", "--reasoning-format", "deepseek"]),
        ("b3072_ub1024", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                          "-lm", "mmap", "-t", "6", "-b", "3072", "-ub", "1024",
                          "--jinja", "--reasoning-format", "deepseek"]),
        ("b3072_ub1536", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                          "-lm", "mmap", "-t", "6", "-b", "3072", "-ub", "1536",
                          "--jinja", "--reasoning-format", "deepseek"]),
        ("b3072_ub2048", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                          "-lm", "mmap", "-t", "6", "-b", "3072", "-ub", "2048",
                          "--jinja", "--reasoning-format", "deepseek"]),
    ],
    # --- A1: воспроизведение базы и проверка методики -----------------------
    "A1": [
        ("base_tz", BASE_TZ),
    ],
    # --- A2: batch / ubatch ------------------------------------------------
    "A2": [
        ("b2048_ub512", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                         "-lm", "mmap", "-t", "6", "-b", "2048", "-ub", "512",
                         "--jinja", "--reasoning-format", "deepseek"]),
        ("b3072_ub512", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                         "-lm", "mmap", "-t", "6", "-b", "3072", "-ub", "512",
                         "--jinja", "--reasoning-format", "deepseek"]),
        ("b3072_ub1024", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                          "-lm", "mmap", "-t", "6", "-b", "3072", "-ub", "1024",
                          "--jinja", "--reasoning-format", "deepseek"]),
        ("b3072_ub1536", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                          "-lm", "mmap", "-t", "6", "-b", "3072", "-ub", "1536",
                          "--jinja", "--reasoning-format", "deepseek"]),
        ("b3072_ub2048", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                          "-lm", "mmap", "-t", "6", "-b", "3072", "-ub", "2048",
                          "--jinja", "--reasoning-format", "deepseek"]),
    ],
    # --- A3: threads / threads-batch --------------------------------------
    "A3": [
        ("t6_tb6", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                    "-lm", "mmap", "-t", "6", "-tb", "6", "-b", "3072", "-ub", "1024",
                    "--jinja", "--reasoning-format", "deepseek"]),
        ("t6_tb8", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                    "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                    "--jinja", "--reasoning-format", "deepseek"]),
        ("t6_tb10", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                     "-lm", "mmap", "-t", "6", "-tb", "10", "-b", "3072", "-ub", "1024",
                     "--jinja", "--reasoning-format", "deepseek"]),
        ("t6_tb12", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                     "-lm", "mmap", "-t", "6", "-tb", "12", "-b", "3072", "-ub", "1024",
                     "--jinja", "--reasoning-format", "deepseek"]),
    ],
    # --- A3b: P-ядра (0-7) vs P+E через taskset (внешняя привязка) --------
    "A3b": [
        ("t6_tb12_pcores", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                            "-lm", "mmap", "-t", "6", "-tb", "12", "-b", "3072", "-ub", "1024",
                            "--jinja", "--reasoning-format", "deepseek"], "0-7"),
        ("t6_tb8_pcores", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                           "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                           "--jinja", "--reasoning-format", "deepseek"], "0-7"),
        ("t8_tb8_all", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                        "-lm", "mmap", "-t", "8", "-tb", "8", "-b", "3072", "-ub", "1024",
                        "--jinja", "--reasoning-format", "deepseek"], "0-11"),
        ("t10_tb10_all", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                          "-lm", "mmap", "-t", "10", "-tb", "10", "-b", "3072", "-ub", "1024",
                          "--jinja", "--reasoning-format", "deepseek"], "0-11"),
    ],
    # --- A4: MoE placement --------------------------------------------------
    "A4": [
        ("ncmoe40", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                     "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                     "--jinja", "--reasoning-format", "deepseek"]),
        ("cmoe", ["-ngl", "999", "-cmoe", "-fa", "on", "-c", "4096", "-np", "1",
                  "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                  "--jinja", "--reasoning-format", "deepseek"]),
        ("ot_exps_cpu", ["-ngl", "999", "-fa", "on", "-c", "4096", "-np", "1",
                         "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                         "-ot", r"blk\..*\.ffn_(gate_up|gate|up|down)_exps\.weight=CPU",
                         "--jinja", "--reasoning-format", "deepseek"]),
        ("ncmoe38", ["-ngl", "99", "-ncmoe", "38", "-fa", "on", "-c", "4096", "-np", "1",
                     "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                     "--jinja", "--reasoning-format", "deepseek"]),
    ],
    # --- A5: load-mode ------------------------------------------------------
    "A5": [
        ("lm_mmap", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                     "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                     "--jinja", "--reasoning-format", "deepseek"]),
        ("lm_none", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                     "-lm", "none", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                     "--jinja", "--reasoning-format", "deepseek"]),
        ("lm_dio", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                    "-lm", "dio", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                    "--jinja", "--reasoning-format", "deepseek"]),
    ],
    # --- A6: KV cache type / prompt cache ----------------------------------
    "A6": [
        ("kv_f16", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "8192", "-np", "1",
                    "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                    "--jinja", "--reasoning-format", "deepseek"]),
        ("kv_q8_0", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "8192", "-np", "1",
                     "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                     "-ctk", "q8_0", "-ctv", "q8_0",
                     "--jinja", "--reasoning-format", "deepseek"]),
        ("kv_q8_0_reuse256", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "8192", "-np", "1",
                              "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                              "-ctk", "q8_0", "-ctv", "q8_0", "--cache-reuse", "256",
                              "--jinja", "--reasoning-format", "deepseek"]),
        ("kv_q8_0_reuse256_cram512", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "8192", "-np", "1",
                                      "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                                      "-ctk", "q8_0", "-ctv", "q8_0", "--cache-reuse", "256",
                                      "--cache-ram", "512",
                                      "--jinja", "--reasoning-format", "deepseek"]),
    ],
    # --- A7: upstream MoE cache (--moe-cache-mib) --------------------------
    "A7": [
        ("mc_0", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                  "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                  "--jinja", "--reasoning-format", "deepseek"]),
        ("mc_256", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                    "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                    "--moe-cache-mib", "256",
                    "--jinja", "--reasoning-format", "deepseek"]),
        ("mc_384", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                    "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                    "--moe-cache-mib", "384",
                    "--jinja", "--reasoning-format", "deepseek"]),
        ("mc_512", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                    "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                    "--moe-cache-mib", "512",
                    "--jinja", "--reasoning-format", "deepseek"]),
    ],
    # --- A7b: MoE cache + pinned (none) + cpu-share ------------------------
    "A7b": [
        ("mc_512_none_share0", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                                "-lm", "none", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                                "--moe-cache-mib", "512", "--moe-cache-cpu-share", "0",
                                "--jinja", "--reasoning-format", "deepseek"]),
        ("mc_512_none_share05", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                                 "-lm", "none", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                                 "--moe-cache-mib", "512", "--moe-cache-cpu-share", "0.5",
                                 "--jinja", "--reasoning-format", "deepseek"]),
        ("mc_512_none_share095", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "4096", "-np", "1",
                                  "-lm", "none", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                                  "--moe-cache-mib", "512", "--moe-cache-cpu-share", "0.95",
                                  "--jinja", "--reasoning-format", "deepseek"]),
    ],
    # --- A8: контекст (проверка памяти) -----------------------------------
    "A8": [
        ("c8192", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "8192", "-np", "1",
                   "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                   "-ctk", "q8_0", "-ctv", "q8_0",
                   "--jinja", "--reasoning-format", "deepseek"]),
        ("c16384", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "16384", "-np", "1",
                    "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                    "-ctk", "q8_0", "-ctv", "q8_0",
                    "--jinja", "--reasoning-format", "deepseek"]),
        ("c32768", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "32768", "-np", "1",
                    "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                    "-ctk", "q8_0", "-ctv", "q8_0",
                    "--jinja", "--reasoning-format", "deepseek"]),
    ],
    # --- A9: финальные кандидаты (3 повтора) ------------------------------
    "A9": [
        ("final_balanced", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "8192", "-np", "1",
                            "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                            "-ctk", "q8_0", "-ctv", "q8_0", "--cache-reuse", "256",
                            "--jinja", "--reasoning-format", "deepseek"]),
    ],
    # --- K: контрольный A/B с чередованием (дрейф температуры и фона) ------
    "K": [
        ("K1_base_tz", BASE_TZ),
        ("K2_balanced", ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-c", "8192", "-np", "1",
                         "-lm", "mmap", "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
                         "-ctk", "q8_0", "-ctv", "q8_0",
                         "--jinja", "--reasoning-format", "deepseek"]),
    ],
}


def append_rows(rows):
    os.makedirs(os.path.dirname(CSV), exist_ok=True)
    new = not os.path.exists(CSV)
    import csv
    with open(CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def run_config(phase, name, args, rep, taskset=None, extra_env=None, tag=""):
    """Один замер: старт сервера + 2 запроса."""
    pset = "P2long" if phase in LONG_PHASES else "P1mid"
    prompt_file = LONG if pset == "P2long" else MID
    max_tok = 160 if pset == "P2long" else 96
    row = {"phase": phase, "config": name, "rep": rep, "pset": pset, "abort": 0, "notes": tag}
    L.kill_servers()
    if L.port_busy(8089):
        L.kill_servers(wait=40)
        if L.port_busy(8089):
            row.update(abort=1, notes="порт 8089 занят")
            return row

    warm_s, cached = L.warm_page_cache()
    wait_s, t0temp = L.wait_cooldown(50.0)
    row["notes"] = (tag + f" warm={warm_s}s/{cached}MiB cool={wait_s}s/{t0temp:.0f}C").strip()

    a = list(args)
    try:
        prefix = ["taskset", "-c", taskset] if taskset else None
        proc, log, load_s, holder, fh = L.start_server(a, name, extra_env=extra_env, prefix=prefix)
    except RuntimeError as e:
        row.update(abort=1, notes=str(e).replace("\n", " | ")[:300])
        L.kill_servers()
        return row

    row["load_s"] = load_s
    v_used, v_free, gt, gp, gu = L.vram()
    row["notes"] += f" vram_load={v_used}/{v_free}"
    sampler = L.Sampler(holder)
    sampler.start()
    try:
        long_txt = open(prompt_file, encoding="utf-8", errors="replace").read()
        short_txt = open(SHORT, encoding="utf-8", errors="replace").read()
        nonce = f"[замер {phase}/{name}/r{rep}/{time.strftime('%H%M%S')}]\n"
        r1 = L.ask(8089, nonce + long_txt, max_tokens=max_tok)
        if sampler.abort_reason:
            raise RuntimeError(sampler.abort_reason)
        time.sleep(2.0)  # пауза на сброс теплового пика перед вторым запросом
        r2 = L.ask(8089, nonce + short_txt, max_tokens=max_tok)
        if sampler.abort_reason:
            raise RuntimeError(sampler.abort_reason)
        row.update(prefill_tps=r1["prompt_tps"], decode_tps=r1["decode_tps"],
                   decode_short_tps=r2["decode_tps"], ttft_s=r1["ttft_s"],
                   wall_s=round(r1["wall_s"] + r2["wall_s"], 2),
                   prompt_n=r1["prompt_n"], pred_n=r1["predicted_n"] + r2["predicted_n"])
        row["notes"] += f" fr={r1['finish_reason']}/{r2['finish_reason']} cached={r1['cached_n']}"
    except Exception as e:  # noqa: BLE001
        row.update(abort=1, notes=(row["notes"] + " ERR " + str(e))[:400])
    finally:
        sampler.stop_flag.set()
        time.sleep(0.3)
        s = sampler.summary()
        row.update({k: v for k, v in s.items() if k in FIELDS})
        if s.get("abort_reason"):
            row["abort"] = 1
            row["notes"] = (row["notes"] + " ABORT:" + s["abort_reason"])[:400]
        L.stop_server(proc, fh)
        L.kill_servers()
    return row


def _start_with(wrapper, args, name, **kw):
    """Копия L.start_server, но вместо бинарника — обёртка (taskset)."""
    import subprocess
    os.makedirs(L.TUNE_LOGS, exist_ok=True)
    log = os.path.join(L.TUNE_LOGS, f"{time.strftime('%Y%m%d-%H%M%S')}_{name}.log")
    cmd = [wrapper, "--model", L.MODEL, "--host", "127.0.0.1", "--port", "8089",
           "--alias", "qwen3.6-35b-a3b"] + list(args)
    e = L.env()
    if kw.get("extra_env"):
        e.update(kw["extra_env"])
    fh = open(log, "w", encoding="utf-8")
    fh.write("CMD: " + " ".join(cmd) + "\n\n")
    fh.flush()
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, env=e, preexec_fn=os.setsid)
    holder = {"pid": proc.pid}
    ok = False
    import urllib.request
    while time.time() - t0 < 240:
        if proc.poll() is not None:
            break
        try:
            with urllib.request.urlopen("http://127.0.0.1:8089/health", timeout=3) as r:
                if json.loads(r.read()).get("status") == "ok":
                    ok = True
                    break
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1.0)
    load_s = round(time.time() - t0, 1)
    if not ok:
        tail = L.tail_log(log, 40)
        L.stop_server(proc, fh)
        raise RuntimeError(f"сервер не поднялся\n{tail}")
    return proc, log, load_s, holder, fh


def main():
    if len(sys.argv) < 2:
        print("фазы:", ", ".join(CONFIGS))
        return 1
    phase = sys.argv[1]
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    only = sys.argv[3] if len(sys.argv) > 3 else None
    os.makedirs(L.TUNE_LOGS, exist_ok=True)
    items = [i for i in CONFIGS[phase] if not only or only in i[0]]
    # для контрольных фаз чередуем конфигурации между повторами (дрейф температуры/фона)
    interleave = phase.startswith("K")
    order = ([(rep, it) for rep in range(1, reps + 1) for it in items] if interleave
             else [(rep, it) for it in items for rep in range(1, reps + 1)])
    for rep, item in order:
        name, args = item[0], item[1]
        taskset = item[2] if len(item) > 2 else None
        print(f"\n=== {phase} / {name} / rep {rep} ===", flush=True)
        row = run_config(phase, name, args, rep, taskset=taskset)
        append_rows([row])
        print(json.dumps({k: row.get(k) for k in
                          ("prefill_tps", "decode_tps", "decode_short_tps",
                           "ttft_s", "vram_peak", "vram_free_min", "cpu_pkg_max",
                           "mem_avail_min", "swap_used_max", "abort", "notes")},
                         ensure_ascii=False), flush=True)
    print("\nГотово. CSV:", CSV)
    return 0


if __name__ == "__main__":
    sys.exit(main())
