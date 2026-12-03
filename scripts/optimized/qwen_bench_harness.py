#!/usr/bin/env python3
"""Измерительный стенд для llama-server (b12383), профиль Hermes 64k.

Один прогон = 1 прогревочный + N измеряемых запросов. Сэмплер 1 Гц пишет
GPU/CPU/память/swap; при нарушении порогов прогон прерывается (abort=1).

Использование:
  python3 qwen_bench_harness.py --label t4 --reps 3 --out results.csv
"""
import argparse, csv, json, os, subprocess, sys, threading, time, urllib.request

API = "http://127.0.0.1:8089"
COOLDOWN_C = 50.0


def http_json(path, payload=None, timeout=600):
    url = API + path
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


class AbortError(RuntimeError):
    pass


def stream_chat(payload, timeout=900, abort_event=None):
    """Стриминговый запрос: возвращает (content, ttft_s, wall_s, timings).

    abort_event — при установке соединение обрывается (llama.cpp отменяет генерацию).
    """
    url = API + "/v1/chat/completions"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    ttft = None
    parts = []
    timings = {}
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            if abort_event is not None and abort_event.is_set():
                err = AbortError("thermal/memory abort")
                err.partial_tokens = len(parts)
                err.wall_s = time.time() - t0
                err.ttft_s = ttft
                raise err
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data: "):
                continue
            chunk = line[6:]
            if chunk == "[DONE]":
                break
            try:
                obj = json.loads(chunk)
            except json.JSONDecodeError:
                continue
            if obj.get("timings"):
                timings = obj["timings"]
            for ch in obj.get("choices", []):
                txt = (ch.get("delta") or {}).get("content") or ""
                if txt:
                    if ttft is None:
                        ttft = time.time() - t0
                    parts.append(txt)
    return "".join(parts), ttft, time.time() - t0, timings


def cpu_pkg_temp():
    try:
        out = subprocess.run(["sensors", "-j"], capture_output=True, text=True, timeout=5).stdout
        d = json.loads(out)
        for chip, vals in d.items():
            if not isinstance(vals, dict):
                continue
            for sensor, sub in vals.items():
                if isinstance(sub, dict) and sensor in ("Package id 0", "Tctl"):
                    for k, v in sub.items():
                        if k.endswith("_input"):
                            return float(v)
    except Exception:
        pass
    return None


def gpu_stats():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.free,temperature.gpu,utilization.gpu,power.draw,clocks.sm",
             "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout.strip()
        p = [x.strip() for x in out.split(",")]
        return dict(vram_used=float(p[0]), vram_free=float(p[1]), gpu_temp=float(p[2]),
                    gpu_util=float(p[3]), gpu_power=float(p[4]), gpu_clk=float(p[5]))
    except Exception:
        return {}


def mem_stats():
    d = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":", 1)
            d[k] = int(v.strip().split()[0]) / 1024 / 1024
    st = {}
    try:
        with open("/proc/vmstat") as f:
            for line in f:
                k, v = line.split()
                if k in ("pswpin", "pswpout"):
                    st[k] = int(v)
    except Exception:
        pass
    return d, st


def proc_mem(pid):
    d = {}
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith(("VmRSS", "RssAnon", "RssFile", "VmSwap")):
                    k, v = line.split(":", 1)
                    d[k] = int(v.strip().split()[0]) / 1024 / 1024
    except Exception:
        pass
    return d


def cpu_freq():
    try:
        out = subprocess.run(["grep", "-h", "cpu MHz", "/proc/cpuinfo"], capture_output=True, text=True).stdout
        vals = [float(x.split(":")[1]) for x in out.strip().splitlines()]
        return max(vals) / 1000.0, sum(vals) / len(vals) / 1000.0
    except Exception:
        return None, None


class Sampler(threading.Thread):
    def __init__(self, pid, interval=0.5):
        super().__init__(daemon=True)
        self.pid = pid
        self.interval = interval
        self.stop_flag = threading.Event()
        self.abort_event = threading.Event()
        self.samples = []
        self.abort_reason = None

    def run(self):
        _, sw0 = mem_stats()
        hot_since = None
        while not self.stop_flag.is_set():
            s = {"t": time.time()}
            s["cpu_pkg"] = cpu_pkg_temp()
            s.update(gpu_stats())
            m, sw = mem_stats()
            s["mem_avail"] = m.get("MemAvailable")
            s["swap_used"] = m.get("SwapTotal", 0) - m.get("SwapFree", 0)
            s["swapout"] = sw.get("pswpout", 0) - sw0.get("pswpout", 0)
            s["swpin"] = sw.get("pswpin", 0) - sw0.get("pswpin", 0)
            s.update(proc_mem(self.pid))
            hi, avg = cpu_freq()
            s["cpu_mhz_max"] = hi
            s["cpu_mhz_avg"] = avg
            self.samples.append(s)
            now = time.time()
            t = s["cpu_pkg"]
            if t is not None and t >= 95:
                self.abort_reason = f"CPU {t}C >= 95"
                self.abort_event.set()
            elif t is not None and t >= 90:
                if hot_since is None:
                    hot_since = now
                elif now - hot_since > 15:
                    self.abort_reason = f"CPU {t}C >= 90 longer than 15s"
                    self.abort_event.set()
            else:
                hot_since = None
            if s.get("gpu_temp", 0) >= 85:
                self.abort_reason = f"GPU {s['gpu_temp']}C >= 85"
                self.abort_event.set()
            if s.get("mem_avail", 99) < 6.0:
                self.abort_reason = f"MemAvailable {s['mem_avail']:.1f} GiB < 6"
                self.abort_event.set()
            if s["swapout"] > 64:
                self.abort_reason = f"swapout {s['swapout']} MiB growing"
                self.abort_event.set()
            time.sleep(self.interval)

    def summary(self):
        if not self.samples:
            return {}
        def mx(k):
            vals = [s[k] for s in self.samples if s.get(k) is not None]
            return max(vals) if vals else None
        def mn(k):
            vals = [s[k] for s in self.samples if s.get(k) is not None]
            return min(vals) if vals else None
        def med(k):
            vals = sorted(s[k] for s in self.samples if s.get(k) is not None)
            return vals[len(vals) // 2] if vals else None
        return dict(cpu_pkg_max=mx("cpu_pkg"), cpu_pkg_med=med("cpu_pkg"),
                    gpu_temp_max=mx("gpu_temp"), gpu_util_max=mx("gpu_util"),
                    gpu_power_max=mx("gpu_power"), vram_used_max=mx("vram_used"),
                    vram_free_min=mn("vram_free"), mem_avail_min=mn("mem_avail"),
                    swap_used_max=mx("swap_used"), swapout_total=self.samples[-1]["swapout"],
                    swpin_total=self.samples[-1]["swpin"], rss_max=mx("VmRSS"),
                    rss_anon_max=mx("RssAnon"), cpu_mhz_max=max(
                        (s["cpu_mhz_max"] for s in self.samples if s.get("cpu_mhz_max")), default=None),
                    cpu_mhz_med=med("cpu_mhz_avg"))


def wait_cooldown(limit=COOLDOWN_C, timeout=600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        t = cpu_pkg_temp()
        if t is None or t < limit:
            return t
        time.sleep(5)
    return cpu_pkg_temp()


def throttle_counters():
    vals = {}
    base = "/sys/devices/system/cpu/cpu0/thermal_throttle"
    for k in ("core_throttle_count", "package_throttle_count",
              "core_throttle_total_time_ms", "package_throttle_total_time_ms"):
        try:
            vals[k] = int(open(f"{base}/{k}").read().strip())
        except Exception:
            vals[k] = None
    return vals


def build_prompt(nonce, paragraphs=9):
    base = (
        "Ты — старший инженер проекта AI Woodworking Studio. Ниже — техническая документация "
        "по производственному участку деревообработки: станки, режимы резания, допуски, "
        "схемы раскроя, требования к сушке пиломатериала и правила приёмки готовых изделий. "
        "Документация на русском языке, содержит табличные значения и ссылки на ГОСТ.\n\n"
    )
    body = []
    for i in range(paragraphs):
        body.append(
            f"Раздел {i+1}. Участок раскроя: пила форматно-раскроечная Altendorf WA80, диск 300 мм, "
            f"скорость подачи {8+i} м/мин, толщина пропила 3,2 мм. Допуск на длину заготовки ±0,5 мм, "
            f"на диагональ ±1,0 мм. Влажность массива перед склейкой 8±2 %. Клей PVAc D3, давление "
            f"пресса 0,6 Н/мм², выдержка {15+i} минут. После шлифования контролируется шероховатость "
            f"Rz 32 мкм по ГОСТ 7016. Приёмка партии — по ГОСТ 2140, выборка {5+i} % от объёма. "
            f"Себестоимость операции рассчитывается по нормативу {120+i*7} рублей на погонный метр "
            f"с учётом амортизации, электроэнергии и оплаты труда оператора третьего разряда.\n"
        )
    tail = (
        f"\nКонтрольная метка партии: {nonce}.\n\n"
        "Задача: составь сводку по участку раскроя — перечисли ключевые режимы и допуски, "
        "укажи два наиболее вероятных источника брака и предложи по одному мероприятию на каждый. "
        "Ответ дай структурированно, по-русски."
    )
    return base + "".join(body) + tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--out", default="qwen_bench_results.csv")
    ap.add_argument("--fresh-prefix", action="store_true", default=True)
    ap.add_argument("--shared-prefix", dest="fresh_prefix", action="store_false")
    ap.add_argument("--no-warmup", action="store_true")
    ap.add_argument("--think", action="store_true", help="не отключать thinking")
    ap.add_argument("--dump-samples", default=None, help="CSV с 1 Гц рядом температур")
    ap.add_argument("--task-dir", default=os.path.expanduser(
        "~/Hermes_Workspace/AI_Woodworking_Studio/reports"))
    args = ap.parse_args()

    pid = subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True, text=True).stdout.strip()
    if not pid:
        sys.exit("llama-server не запущен")
    pid = int(pid.split()[0])

    t_ready = wait_cooldown()
    if t_ready is None:
        sys.exit("ОТКАЗ: датчик Package temperature не читается — тепловой контроль невозможен")
    print(f"cooldown: {t_ready} C, pid={pid}", flush=True)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    fields = ["phase", "config", "rep", "pset", "load_s", "ttft_s", "wall_s", "prefill_tps",
              "decode_tps", "prompt_n", "pred_n", "cached_n", "finish", "vram_peak",
              "vram_free_min", "gpu_temp_max", "gpu_power_max", "cpu_pkg_max", "cpu_pkg_med",
              "mem_avail_min", "swap_used_max", "swapout_kib", "rss_max", "rss_anon_max",
              "cpu_mhz_max", "cpu_mhz_med", "pkg_throttle_delta", "pkg_throttle_ms_delta",
              "abort", "notes"]
    new_file = not os.path.exists(args.out)
    with open(args.out, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new_file:
            w.writeheader()

        def run_one(rep, tag):
            nonce = f"{args.label}-{tag}-{int(time.time())}" if args.fresh_prefix else "fixed-prefix"
            msgs = [{"role": "user", "content": build_prompt(nonce)}]
            payload = {
                "model": "qwen3.6-35b-a3b-64k",
                "messages": msgs,
                "max_tokens": args.max_tokens,
                "temperature": 0.0,
                "stream": True,
                "stream_options": {"include_usage": True},
                "cache_prompt": True,
            }
            if not args.think:
                payload["chat_template_kwargs"] = {"enable_thinking": False}
            s = Sampler(pid)
            s.start()
            thrott0 = throttle_counters()
            aborted = False
            partial_n = 0
            try:
                content, ttft, wall, timings = stream_chat(payload, abort_event=s.abort_event)
            except AbortError as e:
                aborted = True
                content, ttft, wall, timings = "", getattr(e, "ttft_s", None), getattr(e, "wall_s", 0.0), {}
                partial_n = getattr(e, "partial_tokens", 0)
                print(f"  rep {rep}: ОБРЫВ после ~{partial_n} токенов за {wall:.1f}s", flush=True)
            except Exception as e:
                s.stop_flag.set(); s.join(timeout=5)
                print(f"  rep {rep}: ОШИБКА {e}", flush=True)
                return None
            s.stop_flag.set(); s.join(timeout=5)
            thrott1 = throttle_counters()
            summ = s.summary()
            if args.dump_samples:
                tag = f"{args.label}-rep{rep}"
                with open(args.dump_samples, "a") as sf:
                    for row_s in s.samples:
                        sf.write(f"{tag},{row_s['t'] - (s.samples[0]['t'] if s.samples else 0):.1f},"
                                 f"{row_s.get('cpu_pkg')},{row_s.get('gpu_temp')},{row_s.get('vram_free')},"
                                 f"{row_s.get('cpu_mhz_avg')},{row_s.get('gpu_util')}\n")
            row = dict(phase="", config=args.label, rep=rep, pset="screening",
                       ttft_s=round(ttft, 3) if ttft else None,
                       wall_s=round(wall, 2), prompt_n=timings.get("prompt_n"),
                       pred_n=timings.get("predicted_n") or (partial_n if aborted else None),
                       cached_n=timings.get("cache_n"),
                       prefill_tps=round(timings.get("prompt_per_second") or 0, 1),
                       decode_tps=round(timings.get("predicted_per_second") or 0, 1),
                       abort=1 if (s.abort_reason or aborted) else 0,
                       notes=(s.abort_reason or ("aborted mid-request" if aborted else "")))
            row.update({k: (round(v, 2) if isinstance(v, float) else v) for k, v in summ.items()
                        if k in fields})
            row["pkg_throttle_delta"] = (
                (thrott1.get("package_throttle_count") or 0) - (thrott0.get("package_throttle_count") or 0)
                if thrott0.get("package_throttle_count") is not None else None)
            row["pkg_throttle_ms_delta"] = (
                (thrott1.get("package_throttle_total_time_ms") or 0) -
                (thrott0.get("package_throttle_total_time_ms") or 0)
                if thrott0.get("package_throttle_total_time_ms") is not None else None)
            print(f"  rep {rep}: ttft={row['ttft_s']} wall={row['wall_s']} "
                  f"prompt_n={row['prompt_n']} pred_n={row['pred_n']} cached={row['cached_n']} "
                  f"prefill={row['prefill_tps']} tok/s decode={row['decode_tps']} tok/s "
                  f"cpu_max={row.get('cpu_pkg_max')} gpu_max={row.get('gpu_temp_max')} "
                  f"throttle_d={row['pkg_throttle_delta']} abort={row['abort']}", flush=True)
            return row

        # прогревочный запрос (не записывается)
        if not args.no_warmup:
            print("warmup...", flush=True)
            run_one(0, "warm")
            time.sleep(2)

        for rep in range(1, args.reps + 1):
            t_start = wait_cooldown()
            print(f"measuring rep {rep}/{args.reps} (start {t_start} C)", flush=True)
            row = run_one(rep, f"m{rep}")
            if row:
                row["pset"] = "screening"
                w.writerow(row)
                f.flush()
            else:
                w.writerow(dict(config=args.label, rep=rep, abort=1, notes="request failed"))
                f.flush()
            time.sleep(2)


if __name__ == "__main__":
    main()
