# -*- coding: utf-8 -*-
"""
AI Woodworking Studio — Параметрический открытый стеллаж, версия 1.
Запуск: freecadcmd fc_generate_shelf.py
Все логи и JSON-отчёт пишутся в файл.
"""
import json
import os
import sys

LOG = "/home/konstantin/Hermes_Workspace/fc_shelf_log.txt"

def log(msg):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(msg + "\n")
        fh.flush()

log("=== SHELF SCRIPT START ===")
log("Python: " + sys.version)

try:
    import FreeCAD as App
    log("FreeCAD imported. Version: " + str(App.Version()))
except Exception as e:
    log("FreeCAD import FAILED: " + repr(e))
    sys.exit(1)

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
PROJ = os.path.join(BASE, "projects", "first_parametric_shelf")
os.makedirs(PROJ, exist_ok=True)
log("Project dir: " + PROJ)

FCSTD = os.path.join(PROJ, "Parametric_Shelf.FCStd")
STEP  = os.path.join(PROJ, "Parametric_Shelf.step")
BOM   = os.path.join(PROJ, "Parametric_Shelf_BOM.csv")
PARAMS_CSV = os.path.join(PROJ, "Parametric_Shelf_Parameters.csv")

log("Creating document...")
doc = App.newDocument("Parametric_Shelf")
log("Document created: " + doc.Name)

# ============================================================
# SPREADSHEET
# ============================================================
log("Creating spreadsheet...")
sheet = doc.addObject("Spreadsheet::Sheet", "Params")
sheet.Label = "Параметры стеллажа"

params = [
    ("A2", "Ширина (Width)",    "B2", "600 mm",  "Width"),
    ("A3", "Высота (Height)",   "B3", "800 mm",  "Height"),
    ("A4", "Глубина (Depth)",   "B4", "300 mm",  "Depth"),
    ("A5", "Толщина (Thickness)","B5", "18 mm",  "Thickness"),
    ("A6", "Толщина задней",    "B6", "18 mm",  "BackThickness"),
    ("A7", "Позиция полки",     "B7", "400 mm",  "ShelfPosition"),
    ("A8", "Материал",          "B8", "Фанера",  "Material"),
]

for a_cell, a_label, b_cell, b_val, alias in params:
    sheet.set(a_cell, a_label)
    sheet.set(b_cell, b_val)
    sheet.setAlias(b_cell, alias)

log("Spreadsheet created with 7 parameters")

# ============================================================
# ASSEMBLY GROUP
# ============================================================
log("Creating assembly group...")
assembly = doc.addObject("App::DocumentObjectGroup", "Сборка")
assembly.Label = "Сборка стеллажа"

# ============================================================
# DETAIL 1 & 2: БОКОВИНЫ
# ============================================================
log("Creating left side panel...")
left = doc.addObject("Part::Box", "Левая_боковина")
left.AssemblyControl = True
left.setExpression("Height", "Params.Height")
left.setExpression("Width",  "Params.Thickness")
left.setExpression("Length", "Params.Depth")
left.setExpression("PositionX", "0 mm")
left.setExpression("PositionY", "0 mm")

log("Creating right side panel...")
right = doc.addObject("Part::Box", "Правая_боковина")
right.AssemblyControl = True
right.setExpression("Height", "Params.Height")
right.setExpression("Width",  "Params.Thickness")
right.setExpression("Length", "Params.Depth")
right.setExpression("PositionX", "Params.Width - Params.Thickness")
right.setExpression("PositionY", "0 mm")

# ============================================================
# DETAIL 3: ВЕРХ
# ============================================================
log("Creating top panel...")
top = doc.addObject("Part::Box", "Верхняя_панель")
top.AssemblyControl = True
top.setExpression("Height", "Params.Thickness")
top.setExpression("Width",  "Params.Width - 2*Params.Thickness")
top.setExpression("Length", "Params.Depth")
top.setExpression("PositionX", "Params.Thickness")
top.setExpression("PositionY", "0 mm")
top.setExpression("PositionZ", "Params.Height - Params.Thickness")

# ============================================================
# DETAIL 4: НИЗ
# ============================================================
log("Creating bottom panel...")
bottom = doc.addObject("Part::Box", "Нижняя_панель")
bottom.AssemblyControl = True
bottom.setExpression("Height", "Params.Thickness")
bottom.setExpression("Width",  "Params.Width - 2*Params.Thickness")
bottom.setExpression("Length", "Params.Depth")
bottom.setExpression("PositionX", "Params.Thickness")
bottom.setExpression("PositionY", "0 mm")
bottom.setExpression("PositionZ", "0 mm")

# ============================================================
# DETAIL 5: ПОЛКА
# ============================================================
log("Creating shelf...")
shelf = doc.addObject("Part::Box", "Полка")
shelf.AssemblyControl = True
shelf.setExpression("Height", "Params.Thickness")
shelf.setExpression("Width",  "Params.Width - 2*Params.Thickness")
shelf.setExpression("Length", "Params.Depth")
shelf.setExpression("PositionX", "Params.Thickness")
shelf.setExpression("PositionY", "0 mm")
shelf.setExpression("PositionZ", "Params.ShelfPosition")

# ============================================================
# DETAIL 6: ЗАДНЯЯ СТЕНКА
# ============================================================
log("Creating back panel...")
back = doc.addObject("Part::Box", "Задняя_стенка")
back.AssemblyControl = True
back.setExpression("Height", "Params.Height - Params.Thickness")
back.setExpression("Width",  "Params.Width - 2*Params.Thickness")
back.setExpression("Length", "Params.BackThickness")
back.setExpression("PositionX", "Params.Thickness")
back.setExpression("PositionY", "Params.Depth - Params.BackThickness")
back.setExpression("PositionZ", "Params.Thickness")

# ============================================================
# RECOMPUTE
# ============================================================
log("Recomputing document...")
try:
    doc.recompute()
    log("Recompute OK")
except Exception as e:
    log("Recompute FAILED: " + repr(e))
    sys.exit(1)

# Move to assembly group
log("Adding objects to assembly...")
for obj in (left, right, top, bottom, shelf, back):
    assembly.addObject(obj)
    log("  Added: " + obj.Name)

# ============================================================
# VERIFICATION
# ============================================================
log("Verifying geometry...")
report = {
    "freecad_version": ".".join(str(v) for v in App.Version()[:3]),
    "python": sys.version.split()[0],
    "doc_name": doc.Name,
    "fcstd_path": FCSTD,
    "step_path": STEP,
    "bom_path": BOM,
    "params_csv_path": PARAMS_CSV,
}

details = []
for obj_name, obj in [
    ("Левая_боковина", left),
    ("Правая_боковина", right),
    ("Верхняя_панель", top),
    ("Нижняя_панель", bottom),
    ("Полка", shelf),
    ("Задняя_стенка", back),
]:
    shape = obj.Shape
    bb = shape.BoundBox
    d = {
        "name": obj_name,
        "null": bool(shape.isNull()),
        "valid": bool(shape.isValid()),
        "solids": len(shape.Solids),
        "faces": len(shape.Faces),
        "edges": len(shape.Edges),
        "vertices": len(shape.Vertexes),
        "bbox_x_mm": round(bb.XLength, 3),
        "bbox_y_mm": round(bb.YLength, 3),
        "bbox_z_mm": round(bb.ZLength, 3),
        "volume_mm3": round(shape.Volume, 3),
        "area_mm2": round(shape.Area, 3),
    }
    details.append(d)
    report["detail_" + obj_name] = d
    log(f"  {obj_name}: valid={d['valid']}, solids={d['solids']}, vol={d['volume_mm3']}mm3, bbox={bb.XLength}x{bb.YLength}x{bb.ZLength}")

report["details_count"] = len(details)
report["all_valid"] = all(d["valid"] and d["solids"] > 0 for d in details)
log(f"All valid: {report['all_valid']}")

# ============================================================
# SAVE
# ============================================================
log("Saving FCStd...")
saved = doc.saveAs(FCSTD)
report["saveAs_return"] = saved
report["fcstd_exists"] = os.path.exists(FCSTD)
report["fcstd_size"] = os.path.getsize(FCSTD) if os.path.exists(FCSTD) else 0
log(f"FCStd: exists={report['fcstd_exists']}, size={report['fcstd_size']}")

# ============================================================
# STEP EXPORT
# ============================================================
log("Exporting STEP...")
HAVE_IMPORT = False
try:
    import Import
    HAVE_IMPORT = True
except Exception:
    pass

steps = []
if HAVE_IMPORT:
    try:
        Import.export([left, right, top, bottom, shelf, back], STEP)
        steps.append("Import.export")
        log("  Import.export OK")
    except Exception as exc:
        report["import_export_error"] = repr(exc)
        log(f"  Import.export FAILED: {exc}")

if not os.path.exists(STEP) or os.path.getsize(STEP) == 0:
    try:
        Part.export([left, right, top, bottom, shelf, back], STEP)
        steps.append("Part.export")
        log("  Part.export OK")
    except Exception as exc:
        report["part_export_error"] = repr(exc)
        log(f"  Part.export FAILED: {exc}")

report["step_exporter"] = steps
report["step_exists"] = os.path.exists(STEP)
report["step_size"] = os.path.getsize(STEP) if os.path.exists(STEP) else 0
log(f"STEP: exists={report['step_exists']}, size={report['step_size']}")

# ============================================================
# CSV: Parameters
# ============================================================
log("Writing parameters CSV...")
with open(PARAMS_CSV, "w", encoding="utf-8") as fh:
    fh.write("Параметр;Значение;Ед.\n")
    cells = sheet.getContentsDict()
    for row_num in range(2, 9):
        a_val = sheet.get("A" + str(row_num), "")
        b_val = sheet.get("B" + str(row_num), "")
        c_val = sheet.get("C" + str(row_num), "")
        fh.write(f"{a_val};{b_val};{c_val}\n")
log("Parameters CSV written")

# ============================================================
# CSV: BOM
# ============================================================
log("Writing BOM CSV...")
with open(BOM, "w", encoding="utf-8") as fh:
    fh.write("Деталь;Количество;Длина X;Ширина Y;Толщина Z;Объем (мм3);Площадь (мм2);Материал\n")
    for d in details:
        name = d["name"]
        qty = 2 if "боковина" in name.lower() else 1
        fh.write(f"{name};{qty};{d['bbox_x_mm']};{d['bbox_y_mm']};{d['bbox_z_mm']};{d['volume_mm3']};{d['area_mm2']};Фанера\n")
log("BOM CSV written")

# ============================================================
# FINAL LOG
# ============================================================
log("=== SHELF GENERATED OK ===")
log(json.dumps(report, ensure_ascii=False, indent=2))
log("=== END ===")
