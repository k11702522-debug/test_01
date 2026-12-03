#!/usr/bin/env python3
"""Минимальный тест FreeCAD headless."""
import os, sys
print("Python:", sys.version, flush=True)
print("FC_PATH:", os.environ.get("FC_PATH", "not set"), flush=True)
try:
    import FreeCAD
    print("FreeCAD OK, Version:", FreeCAD.Version(), flush=True)
except Exception as e:
    print("FreeCAD import FAILED:", e, flush=True)
