#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Тестовый клиент к локальному llama-server (127.0.0.1:8089).

Подкоманды:
  health                     GET /health, /props
  models                     GET /v1/models
  ask --prompt-file F        обычный chat-запрос с замером времени
  tools                      проверка function calling (get_plywood_spec)
  vision --image F           запрос с изображением (data URL, base64)

Все результаты дополнительно складываются в logs/api_<команда>_<ts>.json
"""
import argparse
import base64
import json
import os
import time
import urllib.error
import urllib.request

BASE_URL = "http://127.0.0.1:8089"
BASE = os.path.expanduser("~/Hermes_Workspace/AI_Woodworking_Studio")
LOGS = os.path.join(BASE, "logs")


def post(path, payload, timeout=1800):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(BASE_URL + path, data=data,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = json.loads(r.read())
    return body, time.time() - t0


def get(path, timeout=30):
    with urllib.request.urlopen(BASE_URL + path, timeout=timeout) as r:
        return json.loads(r.read())


def save(name, obj):
    os.makedirs(LOGS, exist_ok=True)
    p = os.path.join(LOGS, f"api_{name}_{time.strftime('%Y%m%d-%H%M%S')}.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    print(f"[сохранено] {p}")


def summarize(body, wall):
    msg = (body.get("choices") or [{}])[0].get("message", {})
    tim = body.get("timings") or {}
    out = {
        "wall_s": round(wall, 2),
        "content": msg.get("content"),
        "reasoning": msg.get("reasoning_content"),
        "finish_reason": (body.get("choices") or [{}])[0].get("finish_reason"),
        "usage": body.get("usage"),
        "timings": {k: (round(v, 2) if isinstance(v, (int, float)) else v) for k, v in tim.items()},
        "tool_calls": msg.get("tool_calls"),
    }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["health", "models", "ask", "tools", "vision"])
    ap.add_argument("--prompt-file")
    ap.add_argument("--image")
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--no-thinking", action="store_true")
    ap.add_argument("--system", default=None)
    args = ap.parse_args()

    if args.cmd == "health":
        h = get("/health")
        p = get("/props")
        print("health:", h)
        print("model_path:", p.get("model_path"))
        print("n_ctx:", p.get("default_generation_settings", {}).get("n_ctx"))
        print("chat_template:", (p.get("chat_template") or "")[:120].replace("\n", " "))
        save("health", {"health": h, "props_keys": sorted(p.keys()),
                        "n_ctx": p.get("default_generation_settings", {}).get("n_ctx"),
                        "model_path": p.get("model_path")})
        return

    if args.cmd == "models":
        m = get("/v1/models")
        print(json.dumps(m, ensure_ascii=False, indent=2)[:800])
        save("models", m)
        return

    messages = []
    if args.system:
        messages.append({"role": "system", "content": args.system})

    if args.cmd == "vision":
        with open(args.image, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        prompt = open(args.prompt_file, encoding="utf-8").read() if args.prompt_file else "Опиши изображение."
        messages.append({"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
        ]})
    elif args.cmd == "tools":
        prompt = open(args.prompt_file, encoding="utf-8").read() if args.prompt_file else \
            "Какие размеры листа фанеры у нас на складе? Используй инструмент."
        messages.append({"role": "user", "content": prompt})
    else:
        messages.append({"role": "user", "content": open(args.prompt_file, encoding="utf-8").read()})

    payload = {
        "model": "qwen3.6-35b-a3b",
        "messages": messages,
        "max_tokens": args.max_tokens,
        "temperature": args.temperature,
        "stream": False,
    }
    if args.no_thinking:
        payload["chat_template_kwargs"] = {"enable_thinking": False}

    if args.cmd == "tools":
        payload["tools"] = [{
            "type": "function",
            "function": {
                "name": "get_plywood_spec",
                "description": "Возвращает характеристики фанеры на складе мастерской",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "thickness_mm": {"type": "number", "description": "Толщина листа в мм"}
                    },
                    "required": [],
                },
            },
        }]
        payload["tool_choice"] = "auto"
        payload["temperature"] = 0.2

    body, wall = post("/v1/chat/completions", payload)
    res = summarize(body, wall)
    print(json.dumps(res, ensure_ascii=False, indent=2)[:4000])
    save(args.cmd, {"request_prompt": messages[-1].get("content") if isinstance(messages[-1].get("content"), str) else "<image>",
                    "result": res})


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.read()[:1000])
        raise
