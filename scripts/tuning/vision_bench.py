#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Замеры Vision: контекст, проектор (CPU/GPU), --image-max-tokens, разрешения.

Фазы:
  V1  c4096  CPU-проектор (как в исходном профиле ТЗ)
  V2  c8192  CPU-проектор
  V3  c8192  CPU-проектор + --image-max-tokens 512
  V4  c8192  GPU-проектор (--mmproj-offload)
  V5  c16384 CPU-проектор

Для каждой конфигурации: изображение 1280×720, 2560×1440 и кроп чертежа.
Пишет reports/phase_02d_vision_bench.csv.
"""
import base64
import csv
import json
import os
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_bench as L  # noqa: E402

BASE = L.BASE
SCR = os.path.join(BASE, "reports/screenshots")
CSV = os.path.join(BASE, "reports/phase_02d_vision_bench.csv")
IMG_1280 = os.path.join(SCR, "freecad_iso_1280.png")
IMG_2560 = os.path.join(SCR, "freecad_final_iso_200646.png")
IMG_CROP = os.path.join(SCR, "crop_drawing.png")
P_ISO = os.path.join(BASE, "tests/v_vision.txt")

FIELDS = ["phase", "config", "image", "img_w", "img_h", "prompt_n", "predicted_n",
          "prompt_tps", "decode_tps", "ttft_s", "wall_s", "finish_reason",
          "vram_peak", "vram_free_min", "cpu_pkg_max", "mem_avail_min",
          "find_slot", "reprocess", "answer_head", "abort"]

COMMON = ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-np", "1", "-lm", "mmap",
          "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
          "--jinja", "--reasoning-format", "deepseek"]

CONFIGS = {
    "V1": ("c4096_cpuproj", COMMON + ["-c", "4096", "--no-mmproj-offload"]),
    "V2": ("c8192_cpuproj", COMMON + ["-c", "8192", "--no-mmproj-offload"]),
    "V3": ("c8192_cpuproj_imgmax512",
           COMMON + ["-c", "8192", "--no-mmproj-offload", "--image-max-tokens", "512"]),
    "V4": ("c8192_gpuproj", COMMON + ["-c", "8192", "--mmproj-offload"]),
    "V5": ("c16384_cpuproj", COMMON + ["-c", "16384", "--no-mmproj-offload"]),
    "V6": ("c8192_cpuproj_imgmax768",
           COMMON + ["-c", "8192", "--no-mmproj-offload", "--image-max-tokens", "768"]),
    "V7": ("c8192_gpuproj_c4096_ub512",
           ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-np", "1", "-lm", "mmap",
            "-t", "6", "-tb", "8", "-b", "3072", "-ub", "512",
            "--jinja", "--reasoning-format", "deepseek",
            "-c", "4096", "--mmproj-offload"]),
}


def png_size(path):
    with open(path, "rb") as f:
        h = f.read(33)
    if h[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", h[16:24])
    return 0, 0


def b64(p):
    with open(p, "rb") as f:
        return base64.b64encode(f.read()).decode()


def count(log, needle):
    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            return f.read().count(needle)
    except OSError:
        return 0


def run(phase):
    name, args = CONFIGS[phase]
    L.kill_servers()
    wait_s, t0 = L.wait_cooldown(50.0)
    proc, log, load_s, holder, fh = L.start_server(args + ["--mmproj", L.MMPROJ], name)
    print(f"\n=== {phase} {name} load={load_s}s cool={wait_s}s/{t0:.0f}C log={log}", flush=True)
    sampler = L.Sampler(holder)
    sampler.start()
    prompt = open(P_ISO, encoding="utf-8").read()
    rows = []
    try:
        for img, label in ((IMG_1280, "1280x720"), (IMG_2560, "2560x1440"), (IMG_CROP, "crop")):
            if not os.path.exists(img):
                print("  нет файла", img)
                continue
            w, h = png_size(img)
            fs0, rp0 = count(log, "non-consecutive token position"), count(log, "forcing full prompt")
            payload = {
                "model": "qwen3.6-35b-a3b",
                "messages": [{"role": "user", "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64(img)}}]}],
                "max_tokens": 220, "temperature": 0.0, "seed": 5, "stream": False,
                "chat_template_kwargs": {"enable_thinking": False},
            }
            body, wall = L.post(8089, "/v1/chat/completions", payload, timeout=1800)
            ch = (body.get("choices") or [{}])[0]
            msg = ch.get("message", {}) or {}
            tim = body.get("timings") or {}
            fs1, rp1 = count(log, "non-consecutive token position"), count(log, "forcing full prompt")
            row = {"phase": phase, "config": name, "image": label, "img_w": w, "img_h": h,
                   "prompt_n": tim.get("prompt_n"), "predicted_n": tim.get("predicted_n"),
                   "prompt_tps": round(tim.get("prompt_per_second") or 0, 2),
                   "decode_tps": round(tim.get("predicted_per_second") or 0, 2),
                   "ttft_s": round((tim.get("prompt_ms") or 0) / 1000, 2),
                   "wall_s": round(wall, 2), "finish_reason": ch.get("finish_reason"),
                   "find_slot": fs1 - fs0, "reprocess": rp1 - rp0,
                   "answer_head": (msg.get("content") or "")[:160].replace("\n", " "),
                   "abort": 0}
            rows.append(row)
            print(f"  {label:10s} prompt_n={row['prompt_n']:5} pred={row['predicted_n']:4} "
                  f"pre={row['prompt_tps']:7.1f} dec={row['decode_tps']:5.1f} "
                  f"{wall:6.1f}s find_slot={row['find_slot']:3d} fr={row['finish_reason']}", flush=True)
            if sampler.abort_reason:
                print("  ABORT:", sampler.abort_reason)
                for r in rows:
                    r["abort"] = 1
                break
    except Exception as e:  # noqa: BLE001
        print("  ERR:", e)
        rows.append({"phase": phase, "config": name, "abort": 1,
                     "answer_head": str(e)[:150].replace("\n", " ")})
    finally:
        sampler.stop_flag.set()
        time.sleep(0.3)
        s = sampler.summary()
        for r in rows:
            for k in ("vram_peak", "vram_free_min", "cpu_pkg_max", "mem_avail_min"):
                r[k] = s.get(k)
        L.stop_server(proc, fh)
        L.kill_servers()

    new = not os.path.exists(CSV)
    with open(CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    print(f"  ресурсы: VRAM {s.get('vram_peak')}/{s.get('vram_free_min')} MiB, "
          f"CPU max {s.get('cpu_pkg_max')}°C, MemAvail {s.get('mem_avail_min')} MiB")
    return rows


def main():
    phases = sys.argv[1:] or list(CONFIGS)
    for p in phases:
        run(p)
    print("\nCSV:", CSV)
    return 0


if __name__ == "__main__":
    sys.exit(main())
