# -*- coding: utf-8 -*-
"""
AI Woodworking Studio — Параметрический открытый стеллаж, v5.
Запуск: DISPLAY=:0 FreeCAD_1.1.4.AppImage scripts/fc_shelf_v5.py
"""
import FreeCAD as App
import Part, Import
import json, os, sys

LOG = "/home/konstantin/Hermes_Workspace/fc_shelf_v5.txt"
def log(m):
    with open(LOG, "a") as f:
        f.write(m + "\n"); f.flush()

log("=== V5 START ===")
log("Python: " + sys.version)

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
PROJ = os.path.join(BASE, "projects", "first_parametric_shelf")
os.makedirs(PROJ, exist_ok=True)

# Clean stale files
for fn in ["Parametric_Shelf.FCStd", "Parametric_Shelf.step",
           "Parametric_Shelf_BOM.csv", "Parametric_Shelf_Parameters.csv"]:
    p = os.path.join(PROJ, fn)
    if os.path.exists(p):
        os.remove(p)

doc = App.newDocument("Parametric_Shelf_v5")
log("Doc: " + doc.Name)

# ============================================================
# 1. SPREADSHEET — параметры
# ============================================================
sheet = doc.addObject("Spreadsheet::Sheet", "Params")
sheet.set("A1", "Параметр"); sheet.set("B1", "Значение")
sheet.set("A2", "Width");     sheet.set("B2", "600 mm");    sheet.setAlias("B2", "Width")
sheet.set("A3", "Height");    sheet.set("B3", "800 mm");    sheet.setAlias("B3", "Height")
sheet.set("A4", "Depth");     sheet.set("B4", "300 mm");    sheet.setAlias("B4", "Depth")
sheet.set("A5", "Thickness"); sheet.set("B5", "18 mm");     sheet.setAlias("B5", "Thickness")
sheet.set("A6", "BackThickness"); sheet.set("B6", "18 mm"); sheet.setAlias("B6", "BackThickness")
sheet.set("A7", "ShelfPosition"); sheet.set("B7", "400 mm"); sheet.setAlias("B7", "ShelfPosition")
sheet.set("A8", "Material");  sheet.set("B8", "Фанера");    sheet.setAlias("B8", "Material")
log("Spreadsheet: 7 параметров")

# ============================================================
# 2. СЧИТЫВАЕМ ЗНАЧЕНИЯ
# ============================================================
def parse_mm(val):
    return float(str(val).replace("mm", "").strip())

W  = parse_mm(sheet.get("B2", "600 mm"))
H  = parse_mm(sheet.get("B3", "800 mm"))
D  = parse_mm(sheet.get("B4", "300 mm"))
T  = parse_mm(sheet.get("B5", "18 mm"))
BT = parse_mm(sheet.get("B6", "18 mm"))
SP = parse_mm(sheet.get("B7", "400 mm"))
log(f"Параметры: W={W} H={H} D={D} T={T} BT={BT} SP={SP}")

# ============================================================
# 3. CREATE PART::BOX — размеры через выражения
# ============================================================
parts = {}

# Левая боковина: T × D × H
p = doc.addObject("Part::Box", "Левая_боковина")
p.setExpression("Width",  "Params.Thickness")
p.setExpression("Length", "Params.Depth")
p.setExpression("Height", "Params.Height")
# Центр: (T/2, D/2, H/2)
p.Placement = App.Placement(App.Vector(T/2, D/2, H/2), App.Rotation(0, 0, 0))
parts["Левая_боковина"] = p
log("  Левая_боковина OK")

# Правая боковина: T × D × H
p = doc.addObject("Part::Box", "Правая_боковина")
p.setExpression("Width",  "Params.Thickness")
p.setExpression("Length", "Params.Depth")
p.setExpression("Height", "Params.Height")
# Центр: (W - T/2, D/2, H/2)
p.Placement = App.Placement(App.Vector(W - T/2, D/2, H/2), App.Rotation(0, 0, 0))
parts["Правая_боковина"] = p
log("  Правая_боковина OK")

# Верхняя панель: (W-2T) × D × T
p = doc.addObject("Part::Box", "Верхняя_панель")
p.setExpression("Width",  "Params.Width - 2*Params.Thickness")
p.setExpression("Length", "Params.Depth")
p.setExpression("Height", "Params.Thickness")
# Центр: (W/2, D/2, H - T/2)
p.Placement = App.Placement(App.Vector(W/2, D/2, H - T/2), App.Rotation(0, 0, 0))
parts["Верхняя_панель"] = p
log("  Верхняя_панель OK")

# Нижняя панель: (W-2T) × D × T
p = doc.addObject("Part::Box", "Нижняя_панель")
p.setExpression("Width",  "Params.Width - 2*Params.Thickness")
p.setExpression("Length", "Params.Depth")
p.setExpression("Height", "Params.Thickness")
# Центр: (W/2, D/2, T/2)
p.Placement = App.Placement(App.Vector(W/2, D/2, T/2), App.Rotation(0, 0, 0))
parts["Нижняя_панель"] = p
log("  Нижняя_панель OK")

# Полка: (W-2T) × D × T
p = doc.addObject("Part::Box", "Полка")
p.setExpression("Width",  "Params.Width - 2*Params.Thickness")
p.setExpression("Length", "Params.Depth")
p.setExpression("Height", "Params.Thickness")
# Центр: (W/2, D/2, SP + T/2)
p.Placement = App.Placement(App.Vector(W/2, D/2, SP + T/2), App.Rotation(0, 0, 0))
parts["Полка"] = p
log("  Полка OK")

# Задняя стенка: (W-2T) × BT × (H-T)
p = doc.addObject("Part::Box", "Задняя_стенка")
p.setExpression("Width",  "Params.Width - 2*Params.Thickness")
p.setExpression("Length", "Params.BackThickness")
p.setExpression("Height", "Params.Height - Params.Thickness")
# Центр: (W/2, D - BT/2, T + (H-T)/2) = (W/2, D - BT/2, (H+T)/2)
p.Placement = App.Placement(App.Vector(W/2, D - BT/2, (H + T)/2), App.Rotation(0, 0, 0))
parts["Задняя_стенка"] = p
log("  Задняя_стенка OK")

# ============================================================
# 4. ASSEMBLY GROUP
# ============================================================
assembly = doc.addObject("App::DocumentObjectGroup", "Сборка")
assembly.Label = "Сборка стеллажа"
for obj in parts.values():
    assembly.addObject(obj)

doc.recompute()
log("Recompute OK")

# ============================================================
# 5. VERIFICATION
# ============================================================
report = {
    "version": ".".join(str(v) for v in App.Version()[:3]),
    "params": {"W": W, "H": H, "D": D, "T": T, "BT": BT, "SP": SP},
    "details": [],
}

for obj_name in ["Левая_боковина", "Правая_боковина", "Верхняя_панель",
                  "Нижняя_панель", "Полка", "Задняя_стенка"]:
    obj = parts[obj_name]
    sh = obj.Shape
    bb = sh.BoundBox
    d = {
        "name": obj_name,
        "valid": bool(sh.isValid()),
        "solids": len(sh.Solids),
        "faces": len(sh.Faces),
        "bbox": [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)],
        "pos_min": [round(bb.XMin, 1), round(bb.YMin, 1), round(bb.ZMin, 1)],
        "pos_max": [round(bb.XMax, 1), round(bb.YMax, 1), round(bb.ZMax, 1)],
        "volume": round(sh.Volume, 1),
    }
    report["details"].append(d)
    log(f"  {obj_name}: valid={d['valid']}, solids={d['solids']}, bbox={d['bbox']}, vol={d['volume']}")

report["details_count"] = len(report["details"])
report["all_valid"] = all(d["valid"] and d["solids"] > 0 for d in report["details"])

# Overall bounding box
all_bb = None
for obj in parts.values():
    bb = obj.Shape.BoundBox
    if all_bb is None:
        all_bb = bb
    else:
        all_bb.XMin = min(all_bb.XMin, bb.XMin)
        all_bb.YMin = min(all_bb.YMin, bb.YMin)
        all_bb.ZMin = min(all_bb.ZMin, bb.ZMin)
        all_bb.XMax = max(all_bb.XMax, bb.XMax)
        all_bb.YMax = max(all_bb.YMax, bb.YMax)
        all_bb.ZMax = max(all_bb.ZMax, bb.ZMax)

report["overall_bbox"] = {
    "min": [round(all_bb.XMin, 1), round(all_bb.YMin, 1), round(all_bb.ZMin, 1)],
    "max": [round(all_bb.XMax, 1), round(all_bb.YMax, 1), round(all_bb.ZMax, 1)],
    "size": [round(all_bb.XLength, 1), round(all_bb.YLength, 1), round(all_bb.ZLength, 1)],
}
log(f"Общий бокс: {report['overall_bbox']}")

# ============================================================
# 6. SAVE + EXPORT
# ============================================================
FCSTD = os.path.join(PROJ, "Parametric_Shelf.FCStd")
STEP = os.path.join(PROJ, "Parametric_Shelf.step")
BOM   = os.path.join(PROJ, "Parametric_Shelf_BOM.csv")
PARAMS_CSV = os.path.join(PROJ, "Parametric_Shelf_Parameters.csv")

doc.saveAs(FCSTD)
report["fcstd_size"] = os.path.getsize(FCSTD)
log(f"FCStd saved: {report['fcstd_size']} bytes")

Import.export(list(parts.values()), STEP)
report["step_size"] = os.path.getsize(STEP)
log(f"STEP exported: {report['step_size']} bytes")

# BOM
with open(BOM, "w") as f:
    f.write("Деталь;Количество;Длина X;Ширина Y;Толщина Z;Объем (мм3);Площадь (мм2);Материал\n")
    for d in report["details"]:
        q = 2 if "боковина" in d["name"].lower() else 1
        f.write(f'{d["name"]};{q};{d["bbox"][0]};{d["bbox"][1]};{d["bbox"][2]};{d["volume"]};{d["volume"]};Фанера\n')
log("BOM written")

# Parameters CSV
with open(PARAMS_CSV, "w") as f:
    f.write("Параметр;Значение;Ед.\n")
    for r in range(2, 9):
        f.write(f'{sheet.get("A"+str(r),"")};{sheet.get("B"+str(r),"")};{sheet.get("C"+str(r),"")}\n')
log("Parameters CSV written")

log("=== V5 DONE ===")
log(json.dumps(report, indent=2))

App.closeDocument(doc.Name)
App.quit()
