import FreeCAD as App
import Part, Import
import json, os, sys

LOG = "/home/konstantin/Hermes_Workspace/fc_shelf_v3.txt"
def log(m):
    with open(LOG, "a") as f:
        f.write(m + "\n"); f.flush()

log("V3 START")
log("Python: " + sys.version)

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
PROJ = os.path.join(BASE, "projects", "first_parametric_shelf")
os.makedirs(PROJ, exist_ok=True)

try:
    doc = App.newDocument("Parametric_Shelf_v3")
    log("Doc: " + doc.Name)
except Exception as e:
    log("Doc FAIL: " + repr(e))
    sys.exit(1)

# Spreadsheet
sheet = doc.addObject("Spreadsheet::Sheet", "Params")
sheet.set("A1", "Параметр"); sheet.set("B1", "Значение")

# Width
sheet.set("A2", "Width"); sheet.set("B2", "600 mm"); sheet.setAlias("B2", "Width")
log("  Width param OK")
# Height
sheet.set("A3", "Height"); sheet.set("B3", "800 mm"); sheet.setAlias("B3", "Height")
# Depth
sheet.set("A4", "Depth"); sheet.set("B4", "300 mm"); sheet.setAlias("B4", "Depth")
# Thickness
sheet.set("A5", "Thickness"); sheet.set("B5", "18 mm"); sheet.setAlias("B5", "Thickness")
# BackThickness
sheet.set("A6", "BackThickness"); sheet.set("B6", "18 mm"); sheet.setAlias("B6", "BackThickness")
# ShelfPosition
sheet.set("A7", "ShelfPosition"); sheet.set("B7", "400 mm"); sheet.setAlias("B7", "ShelfPosition")
# Material
sheet.set("A8", "Material"); sheet.set("B8", "Фанера"); sheet.setAlias("B8", "Material")

log("Spreadsheet OK")

assembly = doc.addObject("App::DocumentObjectGroup", "Сборка")

# Left side: thickness x depth x height, at X=0
L = doc.addObject("Part::Box", "Левая_боковина")
L.setExpression("Width",  "Params.Thickness")
L.setExpression("Length", "Params.Depth")
L.setExpression("Height", "Params.Height")
L.setExpression("PositionX", "0 mm")
L.setExpression("PositionY", "0 mm")
L.setExpression("PositionZ", "0 mm")
assembly.addObject(L)
log("  Left OK")

# Right side
R = doc.addObject("Part::Box", "Правая_боковина")
R.setExpression("Width",  "Params.Thickness")
R.setExpression("Length", "Params.Depth")
R.setExpression("Height", "Params.Height")
R.setExpression("PositionX", "Params.Width - Params.Thickness")
R.setExpression("PositionY", "0 mm")
R.setExpression("PositionZ", "0 mm")
assembly.addObject(R)
log("  Right OK")

# Top (between sides): width=Width-2*Thickness, depth, thickness; at top
T = doc.addObject("Part::Box", "Верхняя_панель")
T.setExpression("Width",  "Params.Width - 2*Params.Thickness")
T.setExpression("Length", "Params.Depth")
T.setExpression("Height", "Params.Thickness")
T.setExpression("PositionX", "Params.Thickness")
T.setExpression("PositionY", "0 mm")
T.setExpression("PositionZ", "Params.Height - Params.Thickness")
assembly.addObject(T)
log("  Top OK")

# Bottom
B = doc.addObject("Part::Box", "Нижняя_панель")
B.setExpression("Width",  "Params.Width - 2*Params.Thickness")
B.setExpression("Length", "Params.Depth")
B.setExpression("Height", "Params.Thickness")
B.setExpression("PositionX", "Params.Thickness")
B.setExpression("PositionY", "0 mm")
B.setExpression("PositionZ", "0 mm")
assembly.addObject(B)
log("  Bottom OK")

# Shelf
S = doc.addObject("Part::Box", "Полка")
S.setExpression("Width",  "Params.Width - 2*Params.Thickness")
S.setExpression("Length", "Params.Depth")
S.setExpression("Height", "Params.Thickness")
S.setExpression("PositionX", "Params.Thickness")
S.setExpression("PositionY", "0 mm")
S.setExpression("PositionZ", "Params.ShelfPosition")
assembly.addObject(S)
log("  Shelf OK")

# Back (between sides): width=Width-2*Thickness, depth=BackThickness, height=Height-Thickness
K = doc.addObject("Part::Box", "Задняя_стенка")
K.setExpression("Width",  "Params.Width - 2*Params.Thickness")
K.setExpression("Length", "Params.BackThickness")
K.setExpression("Height", "Params.Height - Params.Thickness")
K.setExpression("PositionX", "Params.Thickness")
K.setExpression("PositionY", "Params.Depth - Params.BackThickness")
K.setExpression("PositionZ", "Params.Thickness")
assembly.addObject(K)
log("  Back OK")

doc.recompute()
log("Recompute OK")

# Verify
report = {"version": ".".join(str(v) for v in App.Version()[:3]), "details": []}
for obj in assembly.Objects:
    sh = obj.Shape; bb = sh.BoundBox
    report["details"].append({
        "name": obj.Name, "valid": bool(sh.isValid()), "solids": len(sh.Solids),
        "bbox": [round(bb.XLength,1), round(bb.YLength,1), round(bb.ZLength,1)],
        "volume": round(sh.Volume, 1), "area": round(sh.Area, 1)
    })
    log(f"  {obj.Name}: valid={sh.isValid()}, solids={len(sh.Solids)}, vol={sh.Volume:.0f}")

report["details_count"] = len(assembly.Objects)
report["all_valid"] = all(d["valid"] and d["solids"] > 0 for d in report["details"])

# Save
FCSTD = os.path.join(PROJ, "Parametric_Shelf.FCStd")
STEP = os.path.join(PROJ, "Parametric_Shelf.step")
BOM = os.path.join(PROJ, "Parametric_Shelf_BOM.csv")
PARAMS_CSV = os.path.join(PROJ, "Parametric_Shelf_Parameters.csv")

doc.saveAs(FCSTD)
report["fcstd"] = FCSTD
report["fcstd_size"] = os.path.getsize(FCSTD)
log(f"FCStd: {report['fcstd_size']} bytes")

# Export STEP
Import.export(list(assembly.Objects), STEP)
report["step"] = STEP
report["step_size"] = os.path.getsize(STEP)
log(f"STEP: {report['step_size']} bytes")

# BOM CSV
with open(BOM, "w") as f:
    f.write("Деталь;Количество;Длина X;Ширина Y;Толщина Z;Объем (мм3);Площадь (мм2);Материал\n")
    for d in report["details"]:
        q = 2 if "боковина" in d["name"].lower() else 1
        f.write(f'{d["name"]};{q};{d["bbox"][0]};{d["bbox"][1]};{d["bbox"][2]};{d["volume"]};{d["area"]};Фанера\n')
log("BOM OK")

# Parameters CSV
with open(PARAMS_CSV, "w") as f:
    f.write("Параметр;Значение;Ед.\n")
    for r in range(2, 9):
        f.write(f'{sheet.get("A"+str(r),"")};{sheet.get("B"+str(r),"")};{sheet.get("C"+str(r),"")}\n')
log("Parameters CSV OK")

log("V3 DONE")
log(json.dumps(report, indent=2))

# Close and quit
App.closeDocument(doc.Name)
App.quit()
