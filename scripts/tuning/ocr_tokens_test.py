#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Проверка точности чтения мелкого текста с изображения при разных --image-max-tokens.

Вопрос к модели требует прочитать конкретные строки интерфейса (версия FreeCAD,
имя документа). Это объективный тест: либо прочитано точно, либо нет.
"""
import base64
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_bench as L  # noqa: E402

IMG = os.path.join(L.BASE, "reports/screenshots/freecad_final_iso_1280.png")
OUT = os.path.join(L.BASE, "logs/vision_seq")

Q = ("Прочитай на изображении ровно то, что написано, не додумывая:\n"
     "1) название программы и её версию в заголовке окна;\n"
     "2) имя открытого документа (файла);\n"
     "3) что написано в заголовке панели слева (дерево проекта).\n"
     "Если строка нечитаема — так и напиши. Ответ по-русски, списком, без рассуждений.")
CASES = [("imgmax512", "512"), ("imgmax768", "768"), ("nocap", None)]


def run_case(label, imgmax):
    args = ["-ngl", "99", "-ncmoe", "40", "-fa", "on", "-np", "1", "-lm", "mmap",
            "-t", "6", "-tb", "8", "-b", "3072", "-ub", "1024",
            "-ctk", "q8_0", "-ctv", "q8_0", "-c", "8192",
            "--jinja", "--reasoning-format", "deepseek", "--no-mmproj-offload"]
    if imgmax:
        args += ["--image-max-tokens", imgmax]
    L.LIM_CPU_ABORT = 99.0
    L.kill_servers()
    L.warm_page_cache()
    L.wait_cooldown(50.0)
    proc, log, load_s, holder, fh = L.start_server(args + ["--mmproj", L.MMPROJ], f"ocr_{label}")
    s = L.Sampler(holder)
    s.start()
    b64 = base64.b64encode(open(IMG, "rb").read()).decode()
    try:
        body, wall = L.post(8089, "/v1/chat/completions", {
            "model": "qwen3.6-35b-a3b",
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": Q},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}}]}],
            "max_tokens": 320, "temperature": 0.0, "seed": 3, "stream": False,
            "chat_template_kwargs": {"enable_thinking": False}}, timeout=1200)
    except Exception as e:  # noqa: BLE001
        body, wall = {"error": str(e)[:200]}, 0.0
    s.stop_flag.set()
    time.sleep(0.3)
    sm = s.summary()
    ch = (body.get("choices") or [{}])[0]
    txt = (ch.get("message", {}) or {}).get("content") or ""
    tim = body.get("timings") or {}
    found_ver = bool(re.search(r"1\.1\.4", txt))
    found_doc = bool(re.search(r"panel", txt, re.I))
    cyr = len(re.findall(r"[А-Яа-яЁё]", txt))
    cjk = len(re.findall(r"[\u4e00-\u9fff]", txt))
    rec = {"case": label, "imgmax": imgmax, "prompt_n": tim.get("prompt_n"),
           "wall_s": round(wall, 1), "prefill_tps": round(tim.get("prompt_per_second") or 0, 1),
           "version_found": found_ver, "docname_found": found_doc,
           "cyr_chars": cyr, "cjk_chars": cjk,
           "cpu_max": sm.get("cpu_pkg_max"), "cpu_med": sm.get("cpu_pkg_med"),
           "vram_free_min": sm.get("vram_free_min"), "answer": txt[:900]}
    print(json.dumps({k: rec[k] for k in rec if k != "answer"}, ensure_ascii=False), flush=True)
    print("   ", txt[:300].replace("\n", " "), flush=True)
    L.stop_server(proc, fh)
    L.kill_servers()
    return rec


def main():
    rows = [run_case(*c) for c in CASES]
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, f"ocr_tokens_{time.strftime('%Y%m%d-%H%M%S')}.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print("\nсохранено:", p)
    for r in rows:
        print(f"{r['case']:10s} tokens={r['prompt_n']:5} версия={r['version_found']} "
              f"имя_документа={r['docname_found']} CJK={r['cjk_chars']} {r['wall_s']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
