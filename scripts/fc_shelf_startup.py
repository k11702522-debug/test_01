import FreeCAD as App
import Part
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
    log("Importing FreeCAD...")
    import FreeCAD
    log("FreeCAD OK, Version: " + str(FreeCAD.Version()))
except Exception as e:
    log("FreeCAD import FAILED: " + repr(e))
    sys.exit(1)

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
PROJ = os.path.join(BASE, "projects", "first_parametric_shelf")
os.makedirs(PROJ, exist_ok=True)
log("Project dir: " + PROJ)

doc = FreeCAD.newDocument("Parametric_Shelf")
log("Document: " + doc.Name)

# Spreadsheet
sheet = doc.addObject("Spreadsheet::Sheet", "Params")
sheet.set("A1", "Параметр"); sheet.set("B1", "Значение")
sheet.set("A2", "Width");     sheet.set("B2", "600 mm"); sheet.setAlias("B2", "Width")
sheet.set("A3", "Height");    sheet.set("B3", "800 mm"); sheet.setAlias("B3", "Height")
sheet.set("A4", "Depth");     sheet.set("B4", "300 mm"); sheet.setAlias("B4", "Depth")
sheet.set("A5", "Thickness"); sheet.set("B5", "18 mm");  sheet.setAlias("B5", "Thickness")
sheet.set("A6", "BackThickness"); sheet.set("B6", "18 mm"); sheet.setAlias("B6", "BackThickness")
sheet.set("A7", "ShelfPosition"); sheet.set("B7", "400 mm"); sheet.setAlias("B7", "ShelfPosition")
sheet.set("A8", "Material"); sheet.set("B8", "Фанера");  sheet.setAlias("B8", "Material")
log("Spreadsheet created")

assembly = doc.addObject("App::DocumentObjectGroup", "Сборка")

L  = doc.addObject("Part::Box", "Левая_боковина")
L.setExpression("Height","Params.Height"); L.setExpression("Width","Params.Thickness")
L.setExpression("Length","Params.Depth");  L.setExpression("PositionX","0 mm")
log("Left created")

R  = doc.addObject("Part::Box", "Правая_боковина")
R.setExpression("Height","Params.Height"); R.setExpression("Width","Params.Thickness")
R.setExpression("Length","Params.Depth");  R.setExpression("PositionX","Params.Width - Params.Thickness")
log("Right created")

T  = doc.addObject("Part::Box", "Верхняя_панель")
T.setExpression("Height","Params.Thickness"); T.setExpression("Width","Params.Width - 2*Params.Thickness")
T.setExpression("Length","Params.Depth"); T.setExpression("PositionX","Params.Thickness")
T.setExpression("PositionZ","Params.Height - Params.Thickness")
log("Top created")

B  = doc.addObject("Part::Box", "Нижняя_панель")
B.setExpression("Height","Params.Thickness"); B.setExpression("Width","Params.Width - 2*Params.Thickness")
B.setExpression("Length","Params.Depth"); B.setExpression("PositionX","Params.Thickness")
log("Bottom created")

S  = doc.addObject("Part::Box", "Полка")
S.setExpression("Height","Params.Thickness"); S.setExpression("Width","Params.Width - 2*Params.Thickness")
S.setExpression("Length","Params.Depth"); S.setExpression("PositionX","Params.Thickness")
S.setExpression("PositionZ","Params.ShelfPosition")
log("Shelf created")

K  = doc.addObject("Part::Box", "Задняя_стенка")
K.setExpression("Height","Params.Height - Params.Thickness")
K.setExpression("Width","Params.Width - 2*Params.Thickness")
K.setExpression("Length","Params.BackThickness")
K.setExpression("PositionX","Params.Thickness")
K.setExpression("PositionY","Params.Depth - Params.BackThickness")
K.setExpression("PositionZ","Params.Thickness")
log("Back created")

doc.recompute()
log("Recompute done")

for obj in (L,R,T,B,S,K):
    assembly.addObject(obj)
    log("  Added: " + obj.Name)

report = {"freecad_version": ".".join(str(v) for v in FreeCAD.Version()[:3]), "details": []}
for nm, obj in [("Левая_боковина",L),("Правая_боковина",R),("Верхняя_панель",T),("Нижняя_панель",B),("Полка",S),("Задняя_стенка",K)]:
    sh = obj.Shape; bb = sh.BoundBox
    report["details"].append({"name": nm, "valid": bool(sh.isValid()), "solids": len(sh.Solids), "bbox": [round(bb.XLength,1),round(bb.YLength,1),round(bb.ZLength,1)], "volume": round(sh.Volume,1)})
    log(f"  {nm}: valid={sh.isValid()}, solids={len(sh.Solids)}, vol={sh.Volume}")

FCSTD = os.path.join(PROJ, "Parametric_Shelf.FCStd")
STEP  = os.path.join(PROJ, "Parametric_Shelf.step")
BOM   = os.path.join(PROJ, "Parametric_Shelf_BOM.csv")
PARAMS_CSV = os.path.join(PROJ, "Parametric_Shelf_Parameters.csv")

doc.saveAs(FCSTD)
report["fcstd"] = FCSTD
report["fcstd_size"] = os.path.getsize(FCSTD)
log(f"FCStd saved: {report['fcstd_size']} bytes")

import Import
Import.export([L,R,T,B,S,K], STEP)
report["step"] = STEP
report["step_size"] = os.path.getsize(STEP)
log(f"STEP exported: {report['step_size']} bytes")

# BOM CSV
with open(BOM, "w", encoding="utf-8") as f:
    f.write("Деталь;Количество;Длина X;Ширина Y;Толщина Z;Объем (мм3);Площадь (мм2);Материал\n")
    for d in report["details"]:
        qty = 2 if "боковина" in d["name"].lower() else 1
        f.write(f"{d['name']};{qty};{d['bbox'][0]};{d['bbox'][1]};{d['bbox'][2]};{d['volume']};{d['name']};Фанера\n")
log("BOM written")

# Parameters CSV
with open(PARAMS_CSV, "w", encoding="utf-8") as f:
    f.write("Параметр;Значение;Ед.\n")
    for row in range(2, 9):
        f.write(f"{sheet.get('A'+str(row),'')};{sheet.get('B'+str(row),'')};{sheet.get('C'+str(row),'')}\n")
log("Parameters CSV written")

log("=== SHELF GENERATED ===")
log(json.dumps(report, indent=2))

# Close and quit
App = FreeCAD
App.closeDocument(doc.Name)
App.quit()
log("=== QUIT ===")
