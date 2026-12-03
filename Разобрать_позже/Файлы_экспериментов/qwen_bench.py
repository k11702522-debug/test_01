#!/usr/bin/env python3
"""Бенчмарк для Qwen llama-server: измеряет скорость генерации, prefill, кэш."""
import subprocess, time, json, sys, re, urllib.request, urllib.error

URL = "http://127.0.0.1:8089"

def read_temp():
    """Считать температуру CPU package через sensors."""
    try:
        out = subprocess.check_output(["sensors"], text=True)
        for line in out.splitlines():
            if "Package id 0" in line:
                m = re.search(r"([\d.]+)°C", line)
                if m:
                    return float(m.group(1))
    except Exception:
        pass
    return None

def read_freq():
    """Считать среднюю частоту CPU."""
    try:
        out = subprocess.check_output(
            ["bash", "-c", "grep 'cpu MHz' /proc/cpuinfo | awk '{s+=$4; n++} END{print s/n}'"],
            text=True
        )
        return float(out.strip())
    except Exception:
        return None

def run_request(system_prompt, user_msg, max_tokens=512, temp=0.1):
    """Отправить запрос к llama-server и вернуть метрики."""
    body = json.dumps({
        "model": "qwen3.6-35b-a3b-64k",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_msg}
        ],
        "max_tokens": max_tokens,
        "temperature": temp,
        "stream": False
    }).encode()
    
    req = urllib.request.Request(
        f"{URL}/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    
    t_start = time.time()
    try:
        resp = urllib.request.urlopen(req, timeout=120)
        data = json.loads(resp.read())
        elapsed = time.time() - t_start
        return data.get("usage", {}), data.get("timings", {}), elapsed
    except Exception as e:
        elapsed = time.time() - t_start
        return None, None, elapsed, str(e)

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "warmup"
    n_runs = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    
    # Системный промпт — укороченный для бенчмарка, но репрезентативный
    system_prompt = (
        "Ты — Hermes Agent, ИИ-помощник от Nous Research. "
        "Работаешь на локальной модели Qwen3.6-35B-A3B. "
        "Отвечаешь на русском языке. "
        "Используешь доступные инструменты для выполнения задач."
    )
    
    # Тестовый запрос
    user_msg = (
        "Опиши пошагово процесс сборки простого деревянного полки: "
        "какие инструменты нужны, какие материалы, какие размеры, "
        "какие крепления использовать. Дай краткий чек-лист."
    )
    
    results = []
    
    for i in range(n_runs):
        temp = read_temp()
        freq = read_freq()
        
        print(f"\n=== Run {i+1}/{n_runs} (temp={temp}°C, freq={freq} MHz) ===", flush=True)
        
        usage, timings, elapsed = run_request(system_prompt, user_msg, max_tokens=512)
        
        if usage:
            prompt_tokens = usage.get("prompt_tokens", 0)
            completion_tokens = usage.get("completion_tokens", 0)
            cached = usage.get("prompt_tokens_details", {}).get("cached_tokens", 0)
            pps = timings.get("prompt_per_second", 0)
            dps = timings.get("predicted_per_second", 0)
            p_ms = timings.get("prompt_ms", 0)
            d_ms = timings.get("predicted_ms", 0)
            
            # Время первого токена (approx: time до начала predicted)
            ttf_approx = (p_ms / 1000.0) if p_ms else 0
            
            row = {
                "run": i+1,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cached_tokens": cached,
                "cached_pct": round(cached/prompt_tokens*100, 1) if prompt_tokens else 0,
                "prompt_per_sec": round(pps, 1),
                "decode_per_sec": round(dps, 1),
                "prompt_ms": round(p_ms, 0),
                "decode_ms": round(d_ms, 0),
                "ttf_s": round(ttf_approx, 2),
                "total_s": round(elapsed, 2),
                "temp": temp,
                "freq": freq
            }
            results.append(row)
            
            print(f"  prompt: {prompt_tokens}tok (cached: {cached}tok = {row['cached_pct']}%), "
                  f"prefill: {pps:.1f} tok/s, decode: {dps:.1f} tok/s, "
                  f"ttf: {ttf_approx:.2f}s, total: {elapsed:.2f}s", flush=True)
        else:
            print(f"  ERROR: {elapsed:.2f}s", flush=True)
        
        if mode == "warmup" and i == 0:
            print("  (warmup, результаты не учитываются)", flush=True)
            results.clear()
    
    # Агрегация
    if results:
        print("\n=== AGGREGATE ===", flush=True)
        avg_dps = sum(r["decode_per_sec"] for r in results) / len(results)
        max_dps = max(r["decode_per_sec"] for r in results)
        min_dps = min(r["decode_per_sec"] for r in results)
        avg_pps = sum(r["prompt_per_sec"] for r in results) / len(results)
        avg_cached = sum(r["cached_pct"] for r in results) / len(results)
        max_temp = max(r["temp"] for r in results if r["temp"] is not None)
        
        print(f"  Decode avg: {avg_dps:.1f} tok/s, min: {min_dps:.1f}, max: {max_dps:.1f}", flush=True)
        print(f"  Prefill avg: {avg_pps:.1f} tok/s", flush=True)
        print(f"  Avg cached: {avg_cached:.1f}%", flush=True)
        print(f"  Max temp: {max_temp}°C" if max_temp else "  Temp: N/A", flush=True)
        
        # JSON для парсинга
        print(f"\nJSON:{json.dumps(results)}", flush=True)
    
    print("\nDone.", flush=True)
