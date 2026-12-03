# -*- coding: utf-8 -*-
"""
AI Woodworking Studio — проверка редактируемости: меняем размеры панели
в Spreadsheet (300x200 -> 350x250), пересчитываем, проверяем, сохраняем
вторую версию документа и экспортируем STEP.

Запуск: freecadcmd fc_resize_panel.py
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
PROJ = os.path.join(BASE, "projects", "_freecad_smoke_test")
SRC = os.path.join(PROJ, "panel_300x200x18.FCStd")
DST = os.path.join(PROJ, "panel_350x250x18.FCStd")
STEP = os.path.join(BASE, "exports", "step", "panel_350x250x18.step")

report = {"src": SRC, "dst": DST, "step": STEP}

doc = App.openDocument(SRC)
panel = doc.getObject("Panel")
sheet = doc.getObject("Params")

def num(v):
    """Приводит PropertyLength/Quantity/float к float без зависимости от версии API."""
    try:
        return float(getattr(v, "Value", v))
    except Exception:  # noqa: BLE001
        return None


before = {
    "length": num(panel.Length),
    "width": num(panel.Width),
    "thickness": num(panel.Height),
    "bbox": [round(v, 6) for v in (panel.Shape.BoundBox.XLength,
                                   panel.Shape.BoundBox.YLength,
                                   panel.Shape.BoundBox.ZLength)],
    "volume": round(panel.Shape.Volume, 3),
}
report["before"] = before

# --- Правка параметров так, как это сделал бы человек в таблице ---
sheet.set("B2", "350 mm")
sheet.set("B3", "250 mm")
doc.recompute()

shape = panel.Shape
bb = shape.BoundBox
after = {
    "bbox": [round(bb.XLength, 6), round(bb.YLength, 6), round(bb.ZLength, 6)],
    "volume": round(shape.Volume, 3),
    "valid": bool(shape.isValid()),
    "faces": len(shape.Faces),
    "sheet_values": [str(sheet.get("B2")), str(sheet.get("B3")), str(sheet.get("B4"))],
    "length_prop": num(panel.Length),
}
report["after"] = after

expected = 350.0 * 250.0 * 18.0
checks = {
    "bbox_x_350": abs(bb.XLength - 350.0) < 1e-6,
    "bbox_y_250": abs(bb.YLength - 250.0) < 1e-6,
    "bbox_z_18": abs(bb.ZLength - 18.0) < 1e-6,
    "volume_expected": abs(shape.Volume - expected) < 1e-3,
    "changed_from_before": abs(bb.XLength - before["bbox"][0]) > 1.0,
    "still_valid": shape.isValid(),
}
report["expected_volume_mm3"] = expected
report["checks"] = checks
report["checks_all_ok"] = all(checks.values())

saved = doc.saveAs(DST)
report["saveAs_return"] = saved
report["saved"] = bool(os.path.exists(DST) and os.path.getsize(DST) > 0)
report["fcstd_size"] = os.path.getsize(DST) if os.path.exists(DST) else 0

steps = []
if HAVE_IMPORT:
    try:
        Import.export([panel], STEP)
        steps.append("Import.export")
    except Exception as exc:  # noqa: BLE001
        report["import_export_error"] = repr(exc)
if not os.path.exists(STEP) or os.path.getsize(STEP) == 0:
    try:
        Part.export([panel], STEP)
        steps.append("Part.export")
    except Exception as exc:  # noqa: BLE001
        report["part_export_error"] = repr(exc)
report["step_exporter"] = steps
report["step_size"] = os.path.getsize(STEP) if os.path.exists(STEP) else 0

print("RESIZE_TEST_JSON_BEGIN")
print(json.dumps(report, ensure_ascii=False, indent=2))
print("RESIZE_TEST_JSON_END")
