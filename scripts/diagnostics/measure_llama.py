#!/usr/bin/env python3
"""Controlled measurement of the running llama.cpp server (read-only, no config changes)."""
import json, time, subprocess, threading, urllib.request

BASE = "http://127.0.0.1:8089"
PID = 14711
CG = "/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service/app.slice/hermes-worker-proc_efb246af4f8d.scope"


def rd(p):
    try:
        with open(p) as f:
            return f.read().strip()
    except Exception:
        return ""


def meminfo():
    d = {}
    for ln in rd("/proc/meminfo").split("\n"):
        if ":" in ln:
            k, v = ln.split(":", 1)
            d[k] = int(v.split()[0])
    return d


def gpu():
    out = subprocess.run(
        ["nvidia-smi", "--query-gpu=temperature.gpu,power.draw,utilization.gpu,memory.used,memory.free,clocks.sm",
         "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout.strip()
    try:
        t, p, u, mu, mf, clk = [x.strip() for x in out.split(",")]
        return {"gpu_temp": float(t), "gpu_power": float(p), "gpu_util": float(u),
                "vram_used": float(mu), "vram_free": float(mf), "gpu_clk": float(clk)}
    except Exception:
        return {}


def cpu_pkg_temp():
    try:
        j = json.loads(subprocess.run(["sensors", "-j"], capture_output=True, text=True).stdout)
        return float(j["coretemp-isa-0000"]["Package id 0"]["temp0_input"])
    except Exception:
        return 0.0


def proc_stat():
    st = {}
    for ln in rd(f"/proc/{PID}/status").split("\n"):
        if ln.startswith(("VmRSS", "VmHWM", "VmSwap", "Threads")):
            k, v = ln.split(":", 1)
            st[k] = int(v.split()[0])
    io = {}
    for ln in rd(f"/proc/{PID}/io").split("\n"):
        if ":" in ln:
            k, v = ln.split(":", 1)
            io[k.strip()] = int(v)
    return st, io


def cgmem():
    d = {}
    for f in ("memory.current", "memory.max", "memory.swap.current"):
        v = rd(f"{CG}/{f}")
        d[f.replace(".", "_")] = int(v) if v.isdigit() else v
    stat = {}
    for ln in rd(f"{CG}/memory.stat").split("\n"):
        p = ln.split()
        if len(p) == 2 and p[1].isdigit():
            stat[p[0]] = int(p[1])
    d["file"] = stat.get("file")
    d["file_mapped"] = stat.get("file_mapped")
    d["pgmajfault"] = stat.get("pgmajfault")
    d["refault_file"] = stat.get("workingset_refault_file")
    return d


SAMPLES = []


class Sampler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.stop_flag = False

    def run(self):
        while not self.stop_flag:
            m = meminfo()
            st, io = proc_stat()
            s = {"ts": time.time(),
                 "mem_avail_mib": m.get("MemAvailable", 0) / 1024,
                 "cached_mib": m.get("Cached", 0) / 1024,
                 "swap_used_mib": (m.get("SwapTotal", 0) - m.get("SwapFree", 0)) / 1024,
                 "rss_mib": st.get("VmRSS", 0) / 1024,
                 "proc_swap_mib": st.get("VmSwap", 0) / 1024,
                 "read_bytes": io.get("read_bytes", 0),
                 "cpu_pkg": cpu_pkg_temp(),
                 "load1": float(rd("/proc/loadavg").split()[0])}
            s.update(gpu())
            s.update(cgmem())
            SAMPLES.append(s)
            time.sleep(1.0)


def post(path, payload, timeout=1800):
    req = urllib.request.Request(BASE + path, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def tokenize(text):
    return post("/tokenize", {"content": text})["tokens"]


def run_case(name, text, n_predict=128):
    toks = tokenize(text)
    SAMPLES.clear()
    samp = Sampler(); samp.start()
    t0 = time.time()
    r = post("/completion", {"prompt": text, "n_predict": n_predict, "temperature": 0.0,
                             "top_k": 1, "cache_prompt": False, "seed": 42,
                             "ignore_eos": True})
    wall = time.time() - t0
    time.sleep(1.2)
    samp.stop_flag = True
    tm = r.get("timings", {})
    reads = [s["read_bytes"] for s in SAMPLES]
    row = {
        "case": name, "prompt_n": len(toks), "pred_n": tm.get("predicted_n"),
        "prefill_tps": round(tm.get("prompt_per_second", 0), 2),
        "decode_tps": round(tm.get("predicted_per_second", 0), 2),
        "ttft_s": round(tm.get("prompt_ms", 0) / 1000, 2),
        "wall_s": round(wall, 2),
        "read_gib": round((reads[-1] - reads[0]) / 2**30, 3) if len(reads) > 1 else None,
        "read_mibs_avg": round((reads[-1] - reads[0]) / 2**20 / max(1e-9, wall), 1) if len(reads) > 1 else None,
        "cpu_pkg_max": round(max(s["cpu_pkg"] for s in SAMPLES), 1),
        "gpu_temp_max": round(max(s.get("gpu_temp", 0) for s in SAMPLES), 1),
        "gpu_power_max": round(max(s.get("gpu_power", 0) for s in SAMPLES), 1),
        "vram_used_max": round(max(s.get("vram_used", 0) for s in SAMPLES)),
        "vram_free_min": round(min(s.get("vram_free", 9999) for s in SAMPLES)),
        "rss_max_mib": round(max(s["rss_mib"] for s in SAMPLES)),
        "cgroup_cur_max_mib": round(max(s.get("memory_current", 0) for s in SAMPLES) / 2**20),
        "cgroup_file_max_mib": round(max(s.get("file") or 0 for s in SAMPLES) / 2**20),
        "memavail_min_mib": round(min(s["mem_avail_mib"] for s in SAMPLES)),
        "swap_used_max_mib": round(max(s["swap_used_mib"] for s in SAMPLES)),
        "load1_max": round(max(s["load1"] for s in SAMPLES), 2),
        "majfault_delta": (SAMPLES[-1]["pgmajfault"] - SAMPLES[0]["pgmajfault"]) if len(SAMPLES) > 1 else None,
    }
    print(json.dumps(row, ensure_ascii=False), flush=True)
    return row


if __name__ == "__main__":
    text_short = ("Опиши кратко, для чего нужен рубанок в столярной мастерской. "
                  "Ответь тремя предложениями по-русски.")
    filler = ("Столярная мастерская требует аккуратной организации рабочего места, "
              "исправного инструмента и продуманного порядка операций. ")
    rows = []
    rows.append(run_case("C1_short_128", text_short, 128))
    time.sleep(4)
    long_text = "# Отчёт о мастерской\n" + ("\n" + filler * 8) * 8 + \
        "\n\nВопрос: перечисли три главных правила безопасности при работе с электроинструментом."
    rows.append(run_case("C2_long_128", long_text, 128))
    with open("/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio/reports/qwen_perf_measure_20261128.json", "w") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
