#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка укороченного промпта (~1200 токенов) из tests/long_prompt.txt целыми абзацами."""
import os

BASE = os.path.expanduser("~/Hermes_Workspace/AI_Woodworking_Studio")
src = open(os.path.join(BASE, "tests/long_prompt.txt"), encoding="utf-8").read()
cut = 0
for para in src.split("\n\n"):
    if cut + len(para) > 4700 and cut > 1500:
        break
    cut += len(para) + 2
out = src[:cut]
with open(os.path.join(BASE, "tests/mid_prompt.txt"), "w", encoding="utf-8") as f:
    f.write(out)
print("mid_prompt bytes:", len(out.encode()), "chars:", len(out))
