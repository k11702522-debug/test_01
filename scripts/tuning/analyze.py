#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Агрегация reports/phase_02d_qwen35_benchmarks.csv: медианы по конфигурации."""
import csv
import os
import statistics as st
import sys

BASE = os.path.expanduser("~/Hermes_Workspace/AI_Woodworking_Studio")
CSV = os.path.join(BASE, "reports/phase_02d_qwen35_benchmarks.csv")
NUM = ["load_s", "prefill_tps", "decode_tps", "decode_short_tps", "ttft_s", "prompt_n",
       "vram_peak", "vram_free_min", "cpu_pkg_max", "cpu_pkg_med", "gpu_temp_max",
       "mem_avail_min", "swap_used_max", "rss_max", "rss_anon_max"]


def load(path=CSV):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fnum(r, k):
    v = r.get(k)
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def agg(rows, keys=("phase", "pset", "config")):
    groups = {}
    for r in rows:
        k = tuple(r[x] for x in keys)
        groups.setdefault(k, []).append(r)
    out = []
    for k, rs in groups.items():
        d = dict(zip(keys, k))
        d["n"] = len(rs)
        d["aborts"] = sum(1 for r in rs if r.get("abort") == "1")
        for m in NUM:
            vals = [fnum(r, m) for r in rs if fnum(r, m) is not None]
            if vals:
                d[m] = round(st.median(vals), 2)
                d[m + "_min"] = round(min(vals), 2)
                d[m + "_max"] = round(max(vals), 2)
        out.append(d)
    return out


def table(rows, sort_key="prefill_tps", rev=True):
    out = agg(rows)
    out.sort(key=lambda d: (d.get("phase", ""), -(d.get(sort_key) or 0)) if rev else d.get(sort_key) or 0)
    hdr = (f"{'phase':5s} {'pset':7s} {'config':28s} {'n':>2s} {'ab':>2s} "
           f"{'pref':>7s} {'dec':>6s} {'decS':>6s} {'ttft':>6s} {'vramP':>6s} "
           f"{'vramF':>6s} {'cpuMx':>6s} {'cpuMd':>6s} {'memAv':>6s}")
    print(hdr)
    print("-" * len(hdr))
    for d in out:
        print(f"{d['phase']:5s} {d.get('pset', ''):7s} {d['config'][:28]:28s} "
              f"{d['n']:2d} {d['aborts']:2d} "
              f"{d.get('prefill_tps', 0):7.1f} {d.get('decode_tps', 0):6.1f} "
              f"{d.get('decode_short_tps', 0):6.1f} {d.get('ttft_s', 0):6.1f} "
              f"{d.get('vram_peak', 0):6.0f} {d.get('vram_free_min', 0):6.0f} "
              f"{d.get('cpu_pkg_max', 0):6.0f} {d.get('cpu_pkg_med', 0):6.1f} "
              f"{d.get('mem_avail_min', 0):6.0f}")


if __name__ == "__main__":
    phase = sys.argv[1] if len(sys.argv) > 1 else None
    rows = load()
    if phase:
        rows = [r for r in rows if r["phase"] == phase]
    table(rows)
