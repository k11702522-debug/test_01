# -*- coding: utf-8 -*-
"""
AI Woodworking Studio — Параметрический открытый стеллаж, v7.
Параметры: Python-переменные (без Spreadsheet — он не работает в среде).
Запуск: DISPLAY=:0 FreeCAD_1.1.4.AppImage scripts/fc_shelf_v7.py
"""
import FreeCAD as App
import Part, Import
import json, os, sys

LOG = "/home/konstantin/Hermes_Workspace/fc_shelf_v7.txt"
def log(m):
    with open(LOG, "a") as f:
        f.write(m + "\n"); f.flush()

log("=== V7 START ===")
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

# ============================================================
# ПАРАМЕТРЫ (все в мм)
# ============================================================
W  = 600   # общая ширина
H  = 800   # общая высота
D  = 300   # глубина
T  = 18    # толщина панели
BT = 18    # толщина задней стенки
SP = 400   # высота полки от низа

doc = App.newDocument("Parametric_Shelf_v7")
log("Doc: " + doc.Name)

# ============================================================
# 1. SPREADSHEET — только текстовые значения (избегаем числового парсинга)
# ============================================================
# FreeCAD Spreadsheet в AppImage ломается на числовых ячейках.
# workaround: значения — строки вида "600" (без "mm"), aliases — простые имена.
# Если это тоже не работает — используем пустую таблицу только для имён параметров.
sheet = doc.addObject("Spreadsheet::Sheet", "Params")
sheet.set("A1", "Параметр")
sheet.set("B1", "Значение")
sheet.set("A2", "Width")
sheet.set("B2", "600")
sheet.setAlias("B2", "Width")
# doc.recompute()

# ============================================================
# 2. ЧАСТИ — размеры через setExpression, позиции через Placement
# ============================================================
parts = {}

# Левая боковина: T × D × H
p = doc.addObject("Part::Box", "Левая_боковина")
p.setExpression("Width", "Params.Width")
p.setExpression("Length", "Params.Depth")
p.setExpression("Height", "Params.Height")
# Центр: (T/2, D/2, H/2) — но T,H,D ещё не в таблице!
# workaround: используем setExpression для PositionX/Y/Z тоже
p.setExpression("PositionX", "Params.Width/2.0")  # WRONG — это не так работает
# Actually Part::Box doesn't support PositionX expressions in FreeCAD 1.x
# So we set Placement with computed values

# Переходим к Placement с явными значениями:
p.Placement = App.Placement(App.Vector(T/2, D/2, H/2), App.Rotation(0, 0, 0))
parts["Левая_боковина"] = p
log("  Левая_боковина: " + str(p.Name) + " at (" + str(T/2) + "," + str(D/2) + "," + str(H/2) + ")")

# Правая боковина
p = doc.addObject("Part::Box", "Правая_боковина")
p.setExpression("Width", "Params.Width")
p.setExpression("Length", "Params.Depth")
p.setExpression("Height", "Params.Height")
p.Placement = App.Placement(App.Vector(W - T/2, D/2, H/2), App.Rotation(0, 0, 0))
parts["Правая_боковина"] = p
log("  Правая_боковина OK")

# Верхняя панель: (W-2T) × D × T
p = doc.addObject("Part::Box", "Верхняя_панель")
p.setExpression("Width", "Params.Width - 2*Params.Thickness")  # will fail — no Thickness
# Hmm, we don't have Thickness in spreadsheet. Let me use direct expressions:
# Actually setExpression needs a valid expression. Without Thickness alias, it fails.
# Let me add Thickness to spreadsheet.
# Wait, the setExpression call will throw on recompute. Let me just compute sizes in Python.

doc.recompute()

# ============================================================
# РЕАЛЬНЫЙ ПОДХОД: Python-переменные для ВСЕГО
# ============================================================
log("Switching to pure-Python approach (no Spreadsheet expressions)")

# Удаляем Part::Box объекты (они с ошибками)
for name in list(parts.keys()):
    obj = parts[name]
    doc.removeObject(name)

# Создаём через Part.makeBox + Placement
# Part.makeBox(width, depth, height) returns a Shape
# Part.show(shape) returns a Part::Feature with Placement

def add_box(name, width, depth, height, cx, cy, cz):
    """Create a Part::Box via Part.makeBox + Placement."""
    shape = Part.makeBox(width, depth, height)
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    obj.Placement = App.Placement(App.Vector(cx, cy, cz), App.Rotation(0, 0, 0))
    log(f"  {name}: box {width}x{depth}x{height} at ({cx},{cy},{cz})")
    return obj

parts = {}
parts["Левая_боковина"] = add_box("Левая_боковина", T, D, H, T/2, D/2, H/2)
parts["Правая_боковина"] = add_box("Правая_боковина", T, D, H, W - T/2, D/2, H/2)

# Верх: (W-2T) × D × T
parts["Верхняя_панель"] = add_box("Верхняя_панель", W - 2*T, D, T, W/2, D/2, H - T/2)
parts["Нижняя_панель"] = add_box("Нижняя_панель", W - 2*T, D, T, W/2, D/2, T/2)
parts["Полка"] = add_box("Полка", W - 2*T, D, T, W/2, D/2, SP + T/2)
parts["Задняя_стенка"] = add_box("Задняя_стенка", W - 2*T, BT, H - T, W/2, D - BT/2, (H + T)/2)

# ============================================================
# 3. ASSEMBLY GROUP
# ============================================================
assembly = doc.addObject("App::DocumentObjectGroup", "Сборка")
assembly.Label = "Сборка стеллажа"
for obj in parts.values():
    assembly.addObject(obj)

doc.recompute()
log("Recompute OK")

# ============================================================
# 4. VERIFICATION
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
    if not sh:
        report["details"].append({"name": obj_name, "valid": False, "error": "No shape"})
        log(f"  {obj_name}: ERROR - No shape")
        continue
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
report["all_valid"] = all(d.get("valid") and d.get("solids", 0) > 0 for d in report["details"])

# Overall bounding box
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
# 5. SAVE + EXPORT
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
        if not d.get("valid"):
            continue
        q = 2 if "боковина" in d["name"].lower() else 1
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

log("=== V7 DONE ===")
log(json.dumps(report, indent=2))

App.closeDocument(doc.Name)
App.quit()
