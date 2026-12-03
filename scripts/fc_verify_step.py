# -*- coding: utf-8 -*-
"""
Проверка экспортированных STEP-файлов: импорт в новый документ и
измерение габаритов/объёма импортированной геометрии.

Запуск: freecadcmd fc_verify_step.py
"""
import json
import os

import FreeCAD as App
import Part

try:
    import Import
    HAVE_IMPORT = True
except Exception:
    HAVE_IMPORT = False

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
FILES = [
    (os.path.join(BASE, "exports", "step", "panel_300x200x18.step"), 300, 200, 18),
    (os.path.join(BASE, "exports", "step", "panel_350x250x18.step"), 350, 250, 18),
]

out = []
for path, ex, ey, ez in FILES:
    item = {"file": path, "exists": os.path.exists(path)}
    if not item["exists"]:
        item["error"] = "file missing"
        out.append(item)
        continue
    item["size_bytes"] = os.path.getsize(path)
    with open(path, "r", errors="replace") as fh:
        head = fh.read(400)
    item["header_has_iso10303"] = "ISO-10303-21" in head

    doc = App.newDocument("verify")
    try:
        if HAVE_IMPORT:
            objs = Import.insert(path, doc.Name)
        else:
            objs = []
            Part.insert(path, doc.Name)
            objs = list(doc.Objects)
        doc.recompute()
        shapes = [o.Shape for o in doc.Objects if hasattr(o, "Shape") and not o.Shape.isNull()]
        item["imported_objects"] = len(doc.Objects)
        item["shapes"] = len(shapes)
        if shapes:
            comp = Part.makeCompound(shapes)
            bb = comp.BoundBox
            item["bbox"] = [round(bb.XLength, 4), round(bb.YLength, 4), round(bb.ZLength, 4)]
            item["volume_mm3"] = round(sum(s.Volume for s in shapes), 3)
            item["valid"] = all(s.isValid() for s in shapes)
            item["dimensions_ok"] = (
                abs(bb.XLength - ex) < 0.01
                and abs(bb.YLength - ey) < 0.01
                and abs(bb.ZLength - ez) < 0.01
            )
            item["volume_ok"] = abs(sum(s.Volume for s in shapes) - ex * ey * ez) < 1.0
    except Exception as exc:  # noqa: BLE001
        item["error"] = repr(exc)
    finally:
        App.closeDocument(doc.Name)
    out.append(item)

print("STEP_VERIFY_JSON_BEGIN")
print(json.dumps(out, ensure_ascii=False, indent=2))
print("STEP_VERIFY_JSON_END")
