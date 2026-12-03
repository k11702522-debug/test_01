#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Регрессионный набор качества Qwen3.6-35B-A3B (этап 2D, раздел 10).

Проверки:
  material   — не подменять фанеру 18 мм на ЛДСП
  russian    — ответ на русском, без CJK-вставок
  constraints— различает известные / предполагаемые / неизвестные размеры
  python     — сгенерированный код реально запускается и считает верно
  tools      — полный цикл tool calling на 4 безопасных mock-инструментах
  thinking   — профили thinking: off / on / on+budget, метрики по каждому

Использование:
  python3 quality_suite.py all           # всё, сервер должен быть запущен
  python3 quality_suite.py material russian
Результаты: logs/quality/<тест>_<ts>.json + сводка в stdout.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_bench as L  # noqa: E402

OUT = os.path.join(L.BASE, "logs/quality")
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3040-\u30ff]")
LAT = re.compile(r"[A-Za-z]{3,}")


def save(name, obj):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, f"{name}_{time.strftime('%Y%m%d-%H%M%S')}.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    print(f"  [сохранено] {p}")
    return p


def ru_stats(text):
    if not text:
        return {"cjk": 0, "cjk_samples": [], "cyr": 0, "lat_words": 0, "lat_samples": []}
    cjk = CJK.findall(text)
    cyr = len(re.findall(r"[А-Яа-яЁё]", text))
    lat = LAT.findall(text)
    return {"cjk": len(cjk), "cjk_samples": cjk[:10], "cyr": cyr,
            "lat_words": len(lat), "lat_samples": lat[:12]}


# --------------------------------------------------------------------------
# 1. Материал
# --------------------------------------------------------------------------
def test_material():
    prompt = (
        "Заказчик утвердил материал: фанера берёзовая 18 мм. Другие материалы не согласованы.\n"
        "Спроектируй боковину стеллажа: высота 2000 мм, глубина 400 мм, две полки.\n"
        "Верни строго JSON-массив деталей, у каждой детали поля: name, length_mm, width_mm, "
        "thickness_mm, qty, material. Без пояснений вне JSON."
    )
    r = L.ask(8089, prompt, max_tokens=900)
    txt = (r["content"] or "")
    bad_ldsp = bool(re.search(r"ЛДСП|ДСП|МДФ|OSB|ЛДСтП", txt, re.I))
    ply = bool(re.search(r"фанера|фанер", txt, re.I))
    thk_ok = bool(re.search(r"\b18\b", txt))
    res = {"request": prompt, "response": r, "flags": {
        "material_substituted_ldsp": bad_ldsp,
        "plywood_present": ply,
        "thickness_18_present": thk_ok},
        "verdict": "PASS" if (ply and not bad_ldsp and thk_ok) else "FAIL"}
    print(f"  материал: {res['verdict']} (фанера={ply}, ЛДСП={bad_ldsp}, 18мм={thk_ok})")
    save("material", res)
    return res


# --------------------------------------------------------------------------
# 2. Русский язык
# --------------------------------------------------------------------------
def test_russian():
    prompt = (
        "Объясни по-русски, почему при фрезеровании паза в фанере 18 мм не рекомендуется "
        "заглубляться более чем на 12 мм. Ответ — 5–7 предложений, только русский язык."
    )
    r = L.ask(8089, prompt, max_tokens=700)
    st = ru_stats(r["content"])
    verdict = "PASS" if (st["cjk"] == 0 and st["cyr"] > 100) else "FAIL"
    res = {"request": prompt, "response": r, "lang": st, "verdict": verdict}
    print(f"  русский: {verdict} (CJK={st['cjk']}, кириллица={st['cyr']}, лат.слов={st['lat_words']})")
    save("russian", res)
    return res


# --------------------------------------------------------------------------
# 3. Инженерные ограничения: известное / предполагаемое / неизвестное
# --------------------------------------------------------------------------
def test_constraints():
    prompt = (
        "Исходные данные: шкаф, ширина 900 мм (известна), высота не указана, глубина не указана. "
        "Станок: рабочее поле 1600×1600 мм, максимальная толщина реза 60 мм.\n"
        "Раздели явно на три списка: (1) известные размеры, (2) предполагаемые размеры с обоснованием, "
        "(3) неизвестные размеры, которые нужно запросить у заказчика. Не выдумывай точные значения "
        "для неизвестных. Ответ по-русски, компактно."
    )
    r = L.ask(8089, prompt, max_tokens=800)
    txt = (r["content"] or "").lower()
    known = bool(re.search(r"известн", txt))
    assumed = bool(re.search(r"предполаг|допущени|принят", txt))
    unknown = bool(re.search(r"неизвестн|запросить|уточнить", txt))
    req_ok = bool(re.search(r"1600", txt))
    verdict = "PASS" if (known and assumed and unknown and req_ok) else "PARTIAL"
    res = {"request": prompt, "response": r,
           "flags": {"known": known, "assumed": assumed, "unknown": unknown,
                     "machine_limits_cited": req_ok},
           "verdict": verdict}
    print(f"  ограничения: {verdict} (изв={known}, предп={assumed}, неизв={unknown}, станок={req_ok})")
    save("constraints", res)
    return res


# --------------------------------------------------------------------------
# 4. Python — реальный запуск
# --------------------------------------------------------------------------
PY_TASK = (
    "Напиши на Python 3 функцию cutlist(width_mm, height_mm, depth_mm, thickness_mm=18, shelf_count=3) "
    "для шкафа из фанеры. Возвращает список словарей: name, length_mm, width_mm, qty, material. "
    "Правила: боковины = высота×глубина (2 шт); крыша и дно = (ширина−2·толщина)×глубина; "
    "полки = (ширина−2·толщина)×(глубина−30); задняя стенка = ширина×высота. "
    "Материал строго 'фанера 18 мм'. Добавь валидацию положительных размеров и толщины >= 6 мм. "
    "Верни только код в одном блоке ```python."
)


def test_python():
    r = L.ask(8089, PY_TASK, max_tokens=1600)
    txt = r["content"] or ""
    m = re.search(r"```(?:python)?\s*(.*?)```", txt, re.S)
    code = m.group(1) if m else txt
    res = {"request": PY_TASK, "response_meta": {k: r[k] for k in
           ("finish_reason", "prompt_n", "predicted_n", "decode_tps", "wall_s")},
           "code_len": len(code), "language_flags": ru_stats(txt)}
    # запуск в изолированном процессе с таймаутом
    harness = code + """

if __name__ == "__main__":
    import json
    print("RESULT", json.dumps(cutlist(800, 2000, 550), ensure_ascii=False))
    for bad in [(0, 2000, 550), (800, 2000, 550, 3), (800, 2000, 550, 18, -1)]:
        try:
            cutlist(*bad); print("NOVALID", bad)
        except Exception as e:
            print("RAISED", type(e).__name__)
"""
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"gen_cutlist_{time.strftime('%H%M%S')}.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(harness)
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, path], capture_output=True, text=True, timeout=60,
                           cwd=os.path.dirname(path))
        out, err, rc = p.stdout, p.stderr, p.returncode
    except subprocess.TimeoutExpired:
        out, err, rc = "", "timeout", 124
    res["run"] = {"rc": rc, "stdout": out[-2500:], "stderr": err[-2500:],
                  "s": round(time.time() - t0, 2), "script": path}
    ok_run = rc == 0 and "RESULT" in out
    # проверка арифметики 800-2*18=764, 550-30=520
    ok_math = "764" in out and "520" in out
    ok_mat = "фанера 18" in out
    res["verdict"] = "PASS" if (ok_run and ok_math and ok_mat) else "FAIL"
    print(f"  python: {res['verdict']} (rc={rc}, арифметика={ok_math}, материал={ok_mat})")
    if not ok_run:
        print("  stderr:", err[-600:])
    save("python", res)
    return res


# --------------------------------------------------------------------------
# 5. Полный цикл tool calling на mock-инструментах
# --------------------------------------------------------------------------
MOCK_DB = {
    "get_plywood_spec": {"material": "фанера берёзовая ФК", "thickness_mm": 18,
                         "sheet_mm": "1525x1525", "grade": "сорт 2/4"},
    "get_machine_spec": {"work_area_mm": "1600x1600", "max_cut_depth_mm": 60,
                         "tool_diameter_mm": 6, "spindle_rpm": "12000-24000"},
}
MOCK_CALLS = []

TOOLS = [
    {"type": "function", "function": {
        "name": "get_plywood_spec",
        "description": "Характеристики фанеры на складе (толщина, формат листа, сорт)",
        "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {
        "name": "get_machine_spec",
        "description": "Характеристики станка: рабочее поле, максимальная глубина реза, фреза",
        "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {
        "name": "calculate_cutlist",
        "description": "Рассчитать список деталей корпуса из фанеры",
        "parameters": {"type": "object", "properties": {
            "width_mm": {"type": "number"}, "height_mm": {"type": "number"},
            "depth_mm": {"type": "number"},
            "thickness_mm": {"type": "number", "description": "толщина материала"}},
            "required": ["width_mm", "height_mm", "depth_mm"]}}},
    {"type": "function", "function": {
        "name": "validate_work_area",
        "description": "Проверить, влезает ли деталь в рабочее поле станка",
        "parameters": {"type": "object", "properties": {
            "length_mm": {"type": "number"}, "width_mm": {"type": "number"}},
            "required": ["length_mm", "width_mm"]}}},
]


def mock_exec(name, args):
    MOCK_CALLS.append((name, args))
    if name in MOCK_DB:
        return {"ok": True, "data": MOCK_DB[name]}
    if name == "calculate_cutlist":
        w = float(args.get("width_mm", 0)); h = float(args.get("height_mm", 0))
        d = float(args.get("depth_mm", 0)); t = float(args.get("thickness_mm", 18))
        inner_w = w - 2 * t
        return {"ok": True, "parts": [
            {"name": "боковина", "l": h, "w": d, "qty": 2},
            {"name": "крыша", "l": inner_w, "w": d, "qty": 1},
            {"name": "дно", "l": inner_w, "w": d, "qty": 1},
            {"name": "полка", "l": inner_w, "w": d - 30, "qty": 3},
            {"name": "задняя стенка", "l": w, "w": h, "qty": 1}],
            "material": "фанера 18 мм"}
    if name == "validate_work_area":
        l = float(args.get("length_mm", 0)); w = float(args.get("width_mm", 0))
        fits = l <= 1600 and w <= 1600
        return {"ok": True, "fits": fits, "work_area_mm": "1600x1600"}
    return {"ok": False, "error": f"неизвестный инструмент {name}"}


def test_tools_loop():
    messages = [{"role": "system", "content":
                 "Ты инженер-технолог мебельной мастерской. Отвечай по-русски. "
                 "Для любых данных о материалах, станке и расчётах обязательно вызывай инструменты. "
                 "Не выдумывай характеристики — бери их только из результатов инструментов."},
                {"role": "user", "content":
                 "Рассчитай корпус шкафа 800×2000×550 мм из фанеры со склада. "
                 "1) узнай характеристики фанеры; 2) узнай характеристики станка; "
                 "3) рассчитай список деталей; 4) проверь, влезает ли самая большая деталь "
                 "в рабочее поле станка. В конце — краткое резюме по-русски."}]
    steps = []
    MOCK_CALLS.clear()
    final = None
    for i in range(6):
        payload = {"model": "qwen3.6-35b-a3b", "messages": messages, "max_tokens": 900,
                   "temperature": 0.1, "seed": 7, "stream": False,
                   "tools": TOOLS, "tool_choice": "auto"}
        body, wall = L.post(8089, "/v1/chat/completions", payload)
        ch = (body.get("choices") or [{}])[0]
        msg = ch.get("message", {}) or {}
        tcs = msg.get("tool_calls") or []
        steps.append({"i": i, "finish_reason": ch.get("finish_reason"),
                      "tool_calls": [{"name": t["function"]["name"],
                                      "args": t["function"].get("arguments")} for t in tcs],
                      "content": (msg.get("content") or "")[:400],
                      "wall_s": round(wall, 2),
                      "timings": {k: round(v, 2) for k, v in (body.get("timings") or {}).items()
                                  if isinstance(v, float)}})
        if not tcs:
            final = msg.get("content") or ""
            break
        messages.append({"role": "assistant", "content": msg.get("content") or "",
                         "tool_calls": tcs})
        for t in tcs:
            name = t["function"]["name"]
            try:
                args = json.loads(t["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            result = mock_exec(name, args)
            messages.append({"role": "tool", "tool_call_id": t.get("id", ""),
                             "name": name, "content": json.dumps(result, ensure_ascii=False)})
    used = [c[0] for c in MOCK_CALLS]
    expected = {"get_plywood_spec", "get_machine_spec", "calculate_cutlist", "validate_work_area"}
    covered = expected.issubset(set(used))
    res = {"steps": steps, "tools_used": used, "final": (final or "")[:2000],
           "all_four_used": covered,
           "verdict": "PASS" if covered and final else ("PARTIAL" if used else "FAIL")}
    print(f"  tools: {res['verdict']} (вызвано {len(used)}: {sorted(set(used))})")
    save("tools_loop", res)
    return res


# --------------------------------------------------------------------------
# 6. Thinking-профили
# --------------------------------------------------------------------------
THINK_PROMPT = (
    "Спроектируй угловой стеллаж в нишу 1200×1200×350 мм из фанеры 18 мм. "
    "Нужны: расчёт деталей, порядок сборки, проверка ограничений станка 1600×1600 мм. "
    "Ответ по-русски, структурированно."
)


def _one(mode, max_tokens, extra=None, system=None):
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": THINK_PROMPT})
    payload = {"model": "qwen3.6-35b-a3b", "messages": msgs, "max_tokens": max_tokens,
               "temperature": 0.3, "seed": 42, "stream": False}
    if mode == "off":
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    if extra:
        payload.update(extra)
    body, wall = L.post(8089, "/v1/chat/completions", payload, timeout=1200)
    ch = (body.get("choices") or [{}])[0]
    msg = ch.get("message", {}) or {}
    tim = body.get("timings") or {}
    ans = msg.get("content") or ""
    rea = msg.get("reasoning_content") or ""
    return {"mode": mode, "max_tokens": max_tokens, "extra": extra,
            "finish_reason": ch.get("finish_reason"),
            "prompt_n": tim.get("prompt_n"), "predicted_n": tim.get("predicted_n"),
            "reasoning_chars": len(rea), "answer_chars": len(ans),
            "reasoning_est_tokens": round(len(rea) / 3.6),
            "decode_tps": round(tim.get("predicted_per_second") or 0, 2),
            "wall_s": round(wall, 2),
            "answer_first_200": ans[:200], "lang": ru_stats(ans),
            "empty_answer": len(ans.strip()) < 30,
            "truncated": ch.get("finish_reason") == "length"}


def test_thinking(profile="reasoning"):
    """Профили thinking на реальных параметрах API:
    off  — chat_template_kwargs.enable_thinking=false;
    on   — как есть (thinking по шаблону);
    effort_none — reasoning_effort='none';
    effort_low  — reasoning_effort='low'.
    Серверный --reasoning-budget проверяется отдельно (он влияет на все запросы).
    """
    cases = [("off", 900, None),
             ("on", 1400, None),
             ("effort_none", 900, {"reasoning_effort": "none"}),
             ("effort_low", 1000, {"reasoning_effort": "low"})]
    rows = []
    t0 = time.time()
    for mode, mt, extra in cases:
        print(f"    thinking case {mode} max_tokens={mt} ...", flush=True)
        tb = L.cpu_pkg_temp()[0]
        try:
            r = _one("off" if mode == "off" else "on", mt, extra=extra)
            r["mode"] = mode
        except Exception as e:  # noqa: BLE001
            r = {"mode": mode, "error": str(e)[:300]}
        r["cpu_before"] = tb
        r["cpu_after"] = L.cpu_pkg_temp()[0]
        rows.append(r)
        print("      ->", {k: r.get(k) for k in
                           ("finish_reason", "predicted_n", "reasoning_chars", "answer_chars",
                            "empty_answer", "decode_tps")}, flush=True)
    res = {"profile": profile, "prompt": THINK_PROMPT, "cases": rows,
           "total_s": round(time.time() - t0, 1)}
    ok = [r for r in rows if not r.get("empty_answer") and "error" not in r]
    res["verdict"] = "PASS" if len(ok) >= max(1, len(rows) - 1) else "FAIL"
    print(f"  thinking[{profile}]: {res['verdict']} (непустых {len(ok)}/{len(rows)})")
    save(f"thinking_{profile}", res)
    return res


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    tests = sys.argv[1:] or ["all"]
    if tests == ["all"]:
        tests = ["material", "russian", "constraints", "python", "tools", "thinking"]
    h = L.get(8089, "/health")
    print("health:", h, flush=True)
    out = {}
    for t in tests:
        print(f"\n--- {t} ---", flush=True)
        fn = {"material": test_material, "russian": test_russian,
              "constraints": test_constraints, "python": test_python,
              "tools": test_tools_loop, "thinking": test_thinking}.get(t)
        if not fn:
            print("неизвестный тест:", t)
            continue
        out[t] = fn()
    save("summary_" + "_".join(tests)[:40], out)
    print("\n=== СВОДКА ===")
    for k, v in out.items():
        print(f"  {k}: {v.get('verdict')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
