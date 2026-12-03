import FreeCAD as App
import Part, Import
import json, os, sys

LOG = "/home/konstantin/Hermes_Workspace/fc_shelf_v2.txt"
def log(m):
    with open(LOG, "a") as f:
        f.write(m + "\n"); f.flush()

log("V2 START")
log("Python: " + sys.version)

try:
    doc = App.newDocument("Parametric_Shelf")
    log("Doc created: " + doc.Name)
except Exception as e:
    log("FAIL: " + repr(e))
    sys.exit(1)

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
PROJ = os.path.join(BASE, "projects", "first_parametric_shelf")
os.makedirs(PROJ, exist_ok=True)

# Spreadsheet
sheet = doc.addObject("Spreadsheet::Sheet", "Params")
sheet.set("A1", "Параметр"); sheet.set("B1", "Значение")
for k,v,a in [("A2","Width","B2,600 mm,Width"),("A3","Height","B3,800 mm,Height"),
               ("A4","Depth","B4,300 mm,Depth"),("A5","Thickness","B5,18 mm,Thickness"),
               ("A6","BackThickness","B6,18 mm,BackThickness"),("A7","ShelfPosition","B7,400 mm,ShelfPosition"),
               ("A8","Material","B8,Фанера,Material")]:
    sheet.set(k,v)
    parts = a.split(",")
    sheet.setAlias(parts[1], parts[2])

log("Sheet OK")
assembly = doc.addObject("App::DocumentObjectGroup", "Сборка")

# 6 деталей
defs = [
    ("Левая_боковина", "Params.Thickness","Params.Depth","Params.Height","0 mm","0 mm","0 mm"),
    ("Правая_боковина", "Params.Thickness","Params.Depth","Params.Height","Params.Width - Params.Thickness","0 mm","0 mm"),
    ("Верхняя_панель", "Params.Thickness","Params.Depth","Params.Width - 2*Params.Thickness","Params.Thickness","0 mm","Params.Height - Params.Thickness"),
    ("Нижняя_панель", "Params.Thickness","Params.Depth","Params.Width - 2*Params.Thickness","Params.Thickness","0 mm","0 mm"),
    ("Полка","Params.Thickness","Params.Depth","Params.Width - 2*Params.Thickness","Params.Thickness","0 mm","Params.ShelfPosition"),
    ("Задняя_стенка","Params.BackThickness","Params.Width - 2*Params.Thickness","Params.Height - Params.Thickness","Params.Thickness","Params.Depth - Params.BackThickness","Params.Thickness"),
]

for name, w, l, h, px, py, pz in defs:
    obj = doc.addObject("Part::Box", name)
    obj.setExpression("Width", w)
    obj.setExpression("Length", l)
    obj.setExpression("Height", h)
    obj.setExpression("PositionX", px)
    obj.setExpression("PositionY", py)
    obj.setExpression("PositionZ", pz)
    assembly.addObject(obj)
    log(f"  Created: {name}")

doc.recompute()
log("Recompute OK")

report = {"version": ".".join(str(v) for v in App.Version()[:3]), "details": []}
for obj in assembly.Objects:
    sh = obj.Shape; bb = sh.BoundBox
    report["details"].append({"name": obj.Name, "valid": bool(sh.isValid()), "solids": len(sh.Solids),
        "bbox": [round(bb.XLength,1),round(bb.YLength,1),round(bb.ZLength,1)], "vol": round(sh.Volume,1)})

FCSTD = os.path.join(PROJ, "Parametric_Shelf.FCStd")
STEP = os.path.join(PROJ, "Parametric_Shelf.step")
BOM = os.path.join(PROJ, "Parametric_Shelf_BOM.csv")
PARAMS_CSV = os.path.join(PROJ, "Parametric_Shelf_Parameters.csv")

doc.saveAs(FCSTD)
report["fcstd_size"] = os.path.getsize(FCSTD)
log(f"FCStd: {report['fcstd_size']}")

Import.export(list(assembly.Objects), STEP)
report["step_size"] = os.path.getsize(STEP)
log(f"STEP: {report['step_size']}")

with open(BOM, "w") as f:
    f.write("Деталь;Кол-во;X;Y;Z;Объем;Площадь;Материал\n")
    for d in report["details"]:
        q = 2 if "боковина" in d["name"].lower() else 1
        f.write(f'{d["name"]};{q};{d["bbox"][0]};{d["bbox"][1]};{d["bbox"][2]};{d["vol"]};{d["name"]};Фанера\n')

with open(PARAMS_CSV, "w") as f:
    f.write("Параметр;Значение;Ед.\n")
    for r in range(2,9):
        f.write(f'{sheet.get("A"+str(r),"")};{sheet.get("B"+str(r),"")};{sheet.get("C"+str(r),"")}\n')

log("BOM + PARAMS OK")
log(json.dumps(report, indent=2))
log("V2 DONE")

App.closeDocument(doc.Name)
App.quit()
