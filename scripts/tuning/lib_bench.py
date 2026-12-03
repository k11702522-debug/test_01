#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Общая библиотека для контролируемых A/B замеров llama-server (b12383).

Что делает:
  - проверяет, что порт свободен и сервер не висит от прошлого прогона;
  - ждёт охлаждения CPU до порога перед стартом;
  - запускает llama-server с заданным набором аргументов;
  - ждёт /health, замеряет время загрузки;
  - во время запросов каждые 1 с пишет VRAM / температуру / MemAvailable / swap IO;
  - при нарушении порогов ТЗ немедленно убивает сервер и помечает прогон aborted;
  - корректно останавливает сервер и ждёт освобождения VRAM.

Никаких системных изменений: только subprocess, чтение /proc и nvidia-smi.
"""
import json
import os
import re
import signal
import socket
import statistics
import subprocess
import threading
import time
import urllib.error
import urllib.request

BASE = os.path.expanduser("~/Hermes_Workspace/AI_Woodworking_Studio")
LL = os.path.join(BASE, "tools/llamacpp/b12383")
BIN = os.path.join(LL, "llama-b12383")
CUDART = os.path.join(LL, "cudart-llama-b12383-bin-ubuntu-cuda-12.8-x64")
MODEL = os.path.join(BASE, "models/qwen3.6-35b-a3b/Qwen3.6-35B-A3B-Q4_K_M.gguf")
MMPROJ = os.path.join(BASE, "models/qwen3.6-35b-a3b/mmproj-Qwen3.6-35B-A3B-Q8_0.gguf")
LOGS = os.path.join(BASE, "logs")
TUNE_LOGS = os.path.join(LOGS, "tuning")

# Пороги безопасности из ТЗ (раздел 11)
LIM_CPU_ABORT = 95.0      # °C — прекратить тест
LIM_CPU_HOLD = 90.0       # °C — длительно держать нельзя
LIM_GPU_ABORT = 85.0      # °C
LIM_VRAM_FREE = 300       # MiB
LIM_MEMAVAIL = 6 * 1024   # MiB


def env():
    e = dict(os.environ)
    e["LD_LIBRARY_PATH"] = BIN + ":" + CUDART
    return e


def port_busy(port=8089):
    s = socket.socket()
    s.settimeout(0.5)
    try:
        s.connect(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def kill_servers(wait=25):
    """Убить все llama-server, дождаться исчезновения и освобождения VRAM."""
    subprocess.run(["pkill", "-x", "llama-server"], check=False)
    t0 = time.time()
    while time.time() - t0 < wait:
        r = subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True)
        if r.returncode != 0:
            break
        time.sleep(0.5)
    time.sleep(1.0)
    # ждём, пока VRAM освободится (CUDA освобождает память при выходе процесса)
    for _ in range(30):
        if vram()[1] > 3400:
            break
        time.sleep(0.5)


def _read(path, default=""):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return default


def cpu_pkg_temp():
    """(пакет °C, максимум по ядрам °C) — только *_input, без порогов max/crit."""
    out = subprocess.run(["sensors", "-j"], capture_output=True, text=True).stdout
    try:
        d = json.loads(out)
        pkg, cores = [], []
        for chip, v in d.items():
            for label, vv in v.items():
                if not isinstance(vv, dict):
                    continue
                for kk, val in vv.items():
                    if not re.fullmatch(r"temp\d+_input", kk) or not isinstance(val, (int, float)):
                        continue
                    if "Package" in label or "Tctl" in label:
                        pkg.append(float(val))
                    elif "Core" in label:
                        cores.append(float(val))
                    else:
                        cores.append(float(val))
        if pkg:
            return max(pkg), (max(cores) if cores else max(pkg))
        if cores:
            return max(cores), max(cores)
    except Exception:  # noqa: BLE001
        pass
    t = _read("/sys/class/thermal/thermal_zone0/temp")
    v = float(t) / 1000 if t else 0.0
    return v, v


def vram():
    r = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used,memory.free,temperature.gpu,power.draw,utilization.gpu",
         "--format=csv,noheader,nounits"], capture_output=True, text=True)
    try:
        used, free, t, p, u = [x.strip() for x in r.stdout.strip().split(",")]
        return int(used), int(free), int(t), float(p), int(u)
    except Exception:  # noqa: BLE001
        return -1, -1, -1, -1.0, -1


def meminfo():
    d = {}
    for line in _read("/proc/meminfo").splitlines():
        k, v = line.split(":", 1)
        d[k.strip()] = int(v.split()[0]) // 1024  # MiB
    return {
        "mem_avail_mib": d.get("MemAvailable", -1),
        "mem_free_mib": d.get("MemFree", -1),
        "cached_mib": d.get("Cached", -1),
        "swap_total_mib": d.get("SwapTotal", -1),
        "swap_free_mib": d.get("SwapFree", -1),
        "dirty_mib": d.get("Dirty", -1),
    }


def vmstat_swap():
    d = {}
    for line in _read("/proc/vmstat").splitlines():
        k, v = line.split()
        if k in ("pswpin", "pswpout", "pgmajfault"):
            d[k] = int(v)
    return d


def rss_of(pid):
    out = _read(f"/proc/{pid}/status")
    rss = pss = 0
    for line in out.splitlines():
        if line.startswith("VmRSS:"):
            rss = int(line.split()[1]) // 1024
        elif line.startswith("RssAnon:"):
            pss = int(line.split()[1]) // 1024
    return rss, pss


def wait_cooldown(target=62.0, timeout=420, quiet=False):
    t0 = time.time()
    while time.time() - t0 < timeout:
        pkg, _ = cpu_pkg_temp()
        if pkg <= target:
            return round(time.time() - t0, 1), pkg
        if not quiet:
            print(f"    охлаждение: {pkg:.0f}°C > {target:.0f}°C ...", flush=True)
        time.sleep(5)
    return round(time.time() - t0, 1), cpu_pkg_temp()[0]


class Sampler(threading.Thread):
    """Фоновый сэмплер ресурсов: 1 Гц."""

    def __init__(self, pid_holder, interval=1.0):
        super().__init__(daemon=True)
        self.pid_holder = pid_holder
        self.interval = interval
        self.samples = []
        self.stop_flag = threading.Event()
        self.abort_reason = None
        self._sw0 = vmstat_swap()

    def run(self):
        hot = 0
        while not self.stop_flag.is_set():
            used, free, gt, pw, gu = vram()
            pkg, coremax = cpu_pkg_temp()
            mi = meminfo()
            sw = vmstat_swap()
            d_out = (sw.get("pswpout", 0) - self._sw0.get("pswpout", 0)) * 4  # KiB
            self._sw0 = sw
            pid = self.pid_holder.get("pid")
            rss, anon = (rss_of(pid) if pid else (0, 0))
            rec = dict(t=round(time.time(), 2), vram_used=used, vram_free=free,
                       gpu_temp=gt, gpu_power=pw, gpu_util=gu,
                       cpu_pkg=pkg, cpu_coremax=coremax,
                       swapout_kib_s=d_out, rss_mib=rss, rss_anon_mib=anon, **mi)
            self.samples.append(rec)

            if pkg >= LIM_CPU_ABORT and not self.abort_reason:
                self.abort_reason = f"CPU {pkg:.0f}°C >= {LIM_CPU_ABORT}"
            if pkg >= LIM_CPU_HOLD:
                hot += 1
                if hot >= 20 and not self.abort_reason:
                    self.abort_reason = f"CPU держится >= {LIM_CPU_HOLD}°C 20 с"
            else:
                hot = 0
            if gt >= LIM_GPU_ABORT and not self.abort_reason:
                self.abort_reason = f"GPU {gt}°C >= {LIM_GPU_ABORT}"
            if 0 < free < LIM_VRAM_FREE and not self.abort_reason:
                self.abort_reason = f"VRAM free {free} MiB < {LIM_VRAM_FREE}"
            if 0 < mi["mem_avail_mib"] < LIM_MEMAVAIL and not self.abort_reason:
                self.abort_reason = f"MemAvailable {mi['mem_avail_mib']} MiB < {LIM_MEMAVAIL}"

            self.stop_flag.wait(self.interval)

    def summary(self):
        if not self.samples:
            return {}
        s = self.samples

        def mx(k):
            return max(x[k] for x in s if isinstance(x.get(k), (int, float)))

        def mn(k):
            return min(x[k] for x in s if isinstance(x.get(k), (int, float)))

        return {
            "vram_peak": mx("vram_used"),
            "vram_free_min": mn("vram_free"),
            "gpu_temp_max": mx("gpu_temp"),
            "gpu_power_max": round(mx("gpu_power"), 1),
            "cpu_pkg_max": mx("cpu_pkg"),
            "cpu_pkg_med": round(statistics.median(x["cpu_pkg"] for x in s), 1),
            "cpu_coremax_max": mx("cpu_coremax"),
            "mem_avail_min": mn("mem_avail_mib"),
            "cached_min": mn("cached_mib"),
            "swap_used_max": mx("swap_total_mib") - mn("swap_free_mib"),
            "swapout_kib_total": sum(x["swapout_kib_s"] for x in s),
            "rss_max": mx("rss_mib"),
            "rss_anon_max": mx("rss_anon_mib"),
            "n_samples": len(s),
            "abort_reason": self.abort_reason,
        }


def warm_page_cache(path=None, need_mib=18000):
    """Гарантировать, что файл модели лежит в page cache.

    Нужно потому, что прогоны с --load-mode none вытесняют mmap-страницы модели
    из page cache (и забивают swap): следующий прогон читает веса с NVMe прямо
    во время инференса, что занижает и prefill, и decode.
    """
    path = path or MODEL
    mi = meminfo()
    if mi["cached_mib"] >= need_mib:
        return 0.0, mi["cached_mib"]
    t0 = time.time()
    subprocess.run(["dd", f"if={path}", "of=/dev/null", "bs=8M", "iflag=fullblock"],
                   check=False, capture_output=True)
    return round(time.time() - t0, 1), meminfo()["cached_mib"]


def start_server(args, name, port=8089, extra_env=None, wait=240, prefix=None):
    """Запустить llama-server; вернуть (proc, log_path, load_s, pid_holder).
    prefix — внешняя обёртка, например ['taskset','-c','0-7'] (без sudo, без изменения планировщика).
    """
    os.makedirs(TUNE_LOGS, exist_ok=True)
    log = os.path.join(TUNE_LOGS, f"{time.strftime('%Y%m%d-%H%M%S')}_{name}.log")
    cmd = list(prefix or []) + [os.path.join(BIN, "llama-server"), "--model", MODEL,
           "--host", "127.0.0.1", "--port", str(port), "--alias", "qwen3.6-35b-a3b"] + list(args)
    e = env()
    if extra_env:
        e.update(extra_env)
    fh = open(log, "w", encoding="utf-8")
    fh.write("CMD: " + " ".join(cmd) + "\n\n")
    fh.flush()
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, env=e,
                            preexec_fn=os.setsid)
    holder = {"pid": proc.pid}
    ok = False
    while time.time() - t0 < wait:
        if proc.poll() is not None:
            break
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as r:
                if json.loads(r.read()).get("status") == "ok":
                    ok = True
                    break
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1.0)
    load_s = round(time.time() - t0, 1)
    if not ok:
        tail = tail_log(log, 60)
        stop_server(proc, fh)
        raise RuntimeError(f"сервер не поднялся за {wait}s\n{tail}")
    return proc, log, load_s, holder, fh


def tail_log(path, n=40):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        return "".join(lines[-n:])
    except OSError:
        return ""


def stop_server(proc, fh=None):
    if proc is None:
        return
    try:
        if proc.poll() is None:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                proc.wait(timeout=10)
    except ProcessLookupError:
        pass
    if fh:
        try:
            fh.close()
        except Exception:  # noqa: BLE001
            pass


def post(port, path, payload, timeout=900):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = json.loads(r.read())
    return body, time.time() - t0


def get(port, path, timeout=30):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=timeout) as r:
        return json.loads(r.read())


def ask(port, text, max_tokens=160, thinking=False, temperature=0.0, tools=None,
        seed=1234, timeout=900, system=None, extra=None):
    """Один chat-запрос. thinking=False -> enable_thinking=False в chat_template_kwargs."""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": text})
    payload = {
        "model": "qwen3.6-35b-a3b",
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "seed": seed,
        "stream": False,
    }
    if not thinking:
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    if extra:
        payload.update(extra)
    body, wall = post(port, "/v1/chat/completions", payload, timeout=timeout)
    ch = (body.get("choices") or [{}])[0]
    msg = ch.get("message", {}) or {}
    tim = body.get("timings") or {}
    use = body.get("usage") or {}
    return {
        "wall_s": round(wall, 2),
        "finish_reason": ch.get("finish_reason"),
        "content": msg.get("content"),
        "reasoning": msg.get("reasoning_content"),
        "tool_calls": msg.get("tool_calls"),
        "prompt_n": tim.get("prompt_n"),
        "predicted_n": tim.get("predicted_n"),
        "prompt_tps": round(tim.get("prompt_per_second") or 0, 2),
        "decode_tps": round(tim.get("predicted_per_second") or 0, 2),
        "ttft_s": round((tim.get("prompt_ms") or 0) / 1000.0, 2),
        "cached_n": (body.get("timings", {}) or {}).get("cache_n"),
        "usage": use,
        "raw_timings": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in tim.items()},
    }
