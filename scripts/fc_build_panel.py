# -*- coding: utf-8 -*-
"""
AI Woodworking Studio — FreeCAD smoke test, версия 1.
Создаёт параметрическую панель 300 x 200 x 18 мм (фанера) через Part::Box
со значениями, привязанными к ячейкам Spreadsheet (редактируемая геометрия),
проверяет Shape, сохраняет .FCStd и экспортирует STEP.

Запуск: freecadcmd fc_build_panel.py
"""
import json
import os
import sys

import FreeCAD as App
import Part

try:
    import Import
    HAVE_IMPORT = True
except Exception:
    HAVE_IMPORT = False

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
PROJ = os.path.join(BASE, "projects", "_freecad_smoke_test")
os.makedirs(PROJ, exist_ok=True)

FCSTD = os.path.join(PROJ, "panel_300x200x18.FCStd")
STEP = os.path.join(BASE, "exports", "step", "panel_300x200x18.step")

report = {
    "freecad_version": ".".join(App.Version()[:3]),
    "version_raw": App.Version(),
    "python": sys.version.split()[0],
    "doc": FCSTD,
    "step": STEP,
}

doc = App.newDocument("Panel_300x200x18")

# --- Параметры в электронной таблице (единый источник истины) ---
sheet = doc.addObject("Spreadsheet::Sheet", "Params")
sheet.Label = "Параметры панели"
sheet.set("A1", "Параметр")
sheet.set("B1", "Значение")
sheet.set("A2", "Длина X")
sheet.set("B2", "300 mm")
sheet.setAlias("B2", "length")
sheet.set("A3", "Ширина Y")
sheet.set("B3", "200 mm")
sheet.setAlias("B3", "width")
sheet.set("A4", "Толщина Z")
sheet.set("B4", "18 mm")
sheet.setAlias("B4", "thickness")
sheet.set("A5", "Материал")
sheet.set("B5", "Фанера")

# --- Параметрическая деталь ---
panel = doc.addObject("Part::Box", "Panel")
panel.Label = "Пробная панель из фанеры"
panel.setExpression("Length", "Params.length")
panel.setExpression("Width", "Params.width")
panel.setExpression("Height", "Params.thickness")

doc.recompute()

# --- Проверки ---
shape = panel.Shape
bb = shape.BoundBox
report.update({
    "shape_is_null": bool(shape.isNull()),
    "shape_is_valid": bool(shape.isValid()),
    "solids": len(shape.Solids),
    "faces": len(shape.Faces),
    "edges": len(shape.Edges),
    "vertices": len(shape.Vertexes),
    "bbox_x": round(bb.XLength, 6),
    "bbox_y": round(bb.YLength, 6),
    "bbox_z": round(bb.ZLength, 6),
    "volume_mm3": round(shape.Volume, 3),
    "area_mm2": round(shape.Area, 3),
    "expression_length": panel.ExpressionEngine[0][1] if panel.ExpressionEngine else None,
    "expression_all": [list(e) for e in panel.ExpressionEngine],
})

expected_volume = 300.0 * 200.0 * 18.0
report["volume_expected_mm3"] = expected_volume
report["volume_delta_mm3"] = round(shape.Volume - expected_volume, 6)

checks = {
    "not_null": not shape.isNull(),
    "valid": shape.isValid(),
    "bbox_x_300": abs(bb.XLength - 300.0) < 1e-6,
    "bbox_y_200": abs(bb.YLength - 200.0) < 1e-6,
    "bbox_z_18": abs(bb.ZLength - 18.0) < 1e-6,
    "volume_1080000": abs(shape.Volume - expected_volume) < 1e-3,
    "six_faces": len(shape.Faces) == 6,
}
report["checks"] = checks
report["checks_all_ok"] = all(checks.values())

# --- Сохранение ---
saved = doc.saveAs(FCSTD)
report["saveAs_return"] = saved
report["saved"] = bool(os.path.exists(FCSTD) and os.path.getsize(FCSTD) > 0)
report["fcstd_size"] = os.path.getsize(FCSTD) if os.path.exists(FCSTD) else 0

# --- Экспорт STEP ---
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
report["step_exists"] = os.path.exists(STEP)
report["step_size"] = os.path.getsize(STEP) if os.path.exists(STEP) else 0

print("SMOKE_TEST_JSON_BEGIN")
print(json.dumps(report, ensure_ascii=False, indent=2))
print("SMOKE_TEST_JSON_END")
