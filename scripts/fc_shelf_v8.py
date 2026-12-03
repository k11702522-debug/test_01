# -*- coding: utf-8 -*-
"""
AI Woodworking Studio — Параметрический открытый стеллаж, v8.
Чистый Python: Part.makeBox + Placement. Без Spreadsheet.
Запуск: DISPLAY=:0 FreeCAD_1.1.4.AppImage scripts/fc_shelf_v8.py
"""
import FreeCAD as App
import Part, Import
import json, os, sys

LOG = "/home/konstantin/Hermes_Workspace/fc_shelf_v8.txt"
def log(m):
    with open(LOG, "a") as f:
        f.write(m + "\n"); f.flush()

log("=== V8 START ===")
log("FreeCAD: " + ".".join(str(v) for v in App.Version()[:3]))
log("Python: " + sys.version.split()[0])

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
PROJ = os.path.join(BASE, "projects", "first_parametric_shelf")
os.makedirs(PROJ, exist_ok=True)

# Clean
for fn in ["Parametric_Shelf.FCStd", "Parametric_Shelf.step",
           "Parametric_Shelf_BOM.csv", "Parametric_Shelf_Parameters.csv"]:
    p = os.path.join(PROJ, fn)
    if os.path.exists(p):
        os.remove(p)

doc = App.newDocument("Parametric_Shelf_v8")
log("Doc: " + doc.Name)

# ============================================================
# ПАРАМЕТРЫ (мм)
# ============================================================
W  = 600
H  = 800
D  = 300
T  = 18
BT = 18
SP = 400

def box(name, width, depth, height, cx, cy, cz):
    """Create a Part::Box via Part.makeBox + Placement."""
    shape = Part.makeBox(width, depth, height)
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    obj.Placement = App.Placement(App.Vector(cx, cy, cz), App.Rotation(0, 0, 0))
    log(f"  {name}: {width}x{depth}x{height} at ({cx},{cy},{cz})")
    return obj

# ============================================================
# ЧАСТИ
# ============================================================
parts = {}

# Левая боковина: T × D × H, центр (T/2, D/2, H/2)
parts["Левая_боковина"] = box("Левая_боковина", T, D, H, T/2, D/2, H/2)

# Правая боковина: T × D × H, центр (W-T/2, D/2, H/2)
parts["Правая_боковина"] = box("Правая_боковина", T, D, H, W - T/2, D/2, H/2)

# Верхняя панель: (W-2T) × D × T, центр (W/2, D/2, H-T/2)
parts["Верхняя_панель"] = box("Верхняя_панель", W - 2*T, D, T, W/2, D/2, H - T/2)

# Нижняя панель: (W-2T) × D × T, центр (W/2, D/2, T/2)
parts["Нижняя_панель"] = box("Нижняя_панель", W - 2*T, D, T, W/2, D/2, T/2)

# Полка: (W-2T) × D × T, центр (W/2, D/2, SP+T/2)
parts["Полка"] = box("Полка", W - 2*T, D, T, W/2, D/2, SP + T/2)

# Задняя стенка: (W-2T) × BT × (H-T), центр (W/2, D-BT/2, T+(H-T)/2)
parts["Задняя_стенка"] = box("Задняя_стенка", W - 2*T, BT, H - T, W/2, D - BT/2, (H + T)/2)

# ============================================================
# 2. ГРУППА СБОРКИ
# ============================================================
assembly = doc.addObject("App::DocumentObjectGroup", "Сборка")
assembly.Label = "Сборка стеллажа"
for obj in parts.values():
    assembly.addObject(obj)

doc.recompute()
log("Recompute OK")

# ============================================================
# 3. ПРОВЕРКА ГЕОМЕТРИИ
# ============================================================
report = {
    "version": ".".join(str(v) for v in App.Version()[:3]),
    "params": {"W": W, "H": H, "D": D, "T": T, "BT": BT, "SP": SP},
    "details": [],
}

for name in ["Левая_боковина", "Правая_боковина", "Верхняя_панель",
             "Нижняя_панель", "Полка", "Задняя_стенка"]:
    obj = parts[name]
    sh = obj.Shape
    if not sh or not sh.isValid():
        report["details"].append({"name": name, "valid": False, "error": "Invalid shape"})
        log(f"  {name}: ERROR - invalid")
        continue
    bb = sh.BoundBox
    d = {
        "name": name,
        "valid": True,
        "solids": len(sh.Solids),
        "faces": len(sh.Faces),
        "bbox": [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)],
        "pos_min": [round(bb.XMin, 1), round(bb.YMin, 1), round(bb.ZMin, 1)],
        "pos_max": [round(bb.XMax, 1), round(bb.YMax, 1), round(bb.ZMax, 1)],
        "volume": round(sh.Volume, 1),
    }
    report["details"].append(d)
    log(f"  {name}: valid, solids={d['solids']}, bbox={d['bbox']}, vol={d['volume']}")

report["details_count"] = len(report["details"])
report["all_valid"] = all(d.get("valid") and d.get("solids", 0) > 0 for d in report["details"])

# Общий bounding box
all_bb = None
for obj in parts.values():
    sh = obj.Shape
    if not sh or not sh.isValid():
        continue
    bb = sh.BoundBox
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
# 4. СОХРАНЕНИЕ + ЭКСПОРТ
# ============================================================
FCSTD = os.path.join(PROJ, "Parametric_Shelf.FCStd")
STEP  = os.path.join(PROJ, "Parametric_Shelf.step")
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
        if not d.get("valid"):
            continue
        q = 2 if "боковина" in d["name"] else 1
        f.write(f'{d["name"]};{q};{d["bbox"][0]};{d["bbox"][1]};{d["bbox"][2]};{d["volume"]};{d["volume"]};Фанера\n')
log("BOM written")

# Parameters CSV
with open(PARAMS_CSV, "w") as f:
    f.write("Параметр;Значение;Ед.\n")
    f.write(f"Width;{W};мм\n")
    f.write(f"Height;{H};мм\n")
    f.write(f"Depth;{D};мм\n")
    f.write(f"Thickness;{T};мм\n")
    f.write(f"BackThickness;{BT};мм\n")
    f.write(f"ShelfPosition;{SP};мм\n")
    f.write(f"Material;Фанера;\n")
log("Parameters CSV written")

log("=== V8 DONE ===")
log(json.dumps(report, indent=2))

App.closeDocument(doc.Name)
App.quit()
