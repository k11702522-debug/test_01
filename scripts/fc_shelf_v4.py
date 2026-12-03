import FreeCAD as App
import Part, Import
import json, os, sys

LOG = "/home/konstantin/Hermes_Workspace/fc_shelf_v4.txt"
def log(m):
    with open(LOG, "a") as f:
        f.write(m + "\n"); f.flush()

log("V4 START")
log("Python: " + sys.version)

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
PROJ = os.path.join(BASE, "projects", "first_parametric_shelf")
os.makedirs(PROJ, exist_ok=True)

# Remove stale files
for fn in ["Parametric_Shelf.FCStd", "Parametric_Shelf.step", "Parametric_Shelf_BOM.csv", "Parametric_Shelf_Parameters.csv"]:
    p = os.path.join(PROJ, fn)
    if os.path.exists(p):
        os.remove(p)

doc = App.newDocument("Parametric_Shelf_v4")
log("Doc: " + doc.Name)

# Spreadsheet
sheet = doc.addObject("Spreadsheet::Sheet", "Params")
sheet.set("A1", "Параметр"); sheet.set("B1", "Значение")
sheet.set("A2", "Width");     sheet.set("B2", "600 mm");     sheet.setAlias("B2", "Width")
sheet.set("A3", "Height");    sheet.set("B3", "800 mm");    sheet.setAlias("B3", "Height")
sheet.set("A4", "Depth");     sheet.set("B4", "300 mm");    sheet.setAlias("B4", "Depth")
sheet.set("A5", "Thickness"); sheet.set("B5", "18 mm");     sheet.setAlias("B5", "Thickness")
sheet.set("A6", "BackThickness"); sheet.set("B6", "18 mm"); sheet.setAlias("B6", "BackThickness")
sheet.set("A7", "ShelfPosition"); sheet.set("B7", "400 mm"); sheet.setAlias("B7", "ShelfPosition")
sheet.set("A8", "Material");  sheet.set("B8", "Фанера");    sheet.setAlias("B8", "Material")
log("Spreadsheet OK")

assembly = doc.addObject("App::DocumentObjectGroup", "Сборка")

# Helper: create Part::Box with expression-driven size + Placement
def make_box(name, w_exp, l_exp, h_exp, px, py, pz):
    obj = doc.addObject("Part::Box", name)
    obj.setExpression("Width",  w_exp)
    obj.setExpression("Length", l_exp)
    obj.setExpression("Height", h_exp)
    # Placement: position the box center at (px, py, pz)
    # Part::Box origin is at the center by default, so we set Placement directly
    obj.Placement = App.Placement(App.Vector(float(px.replace("mm","")), float(py.replace("mm","")), float(pz.replace("mm",""))), App.Rotation(0, 0, 0))
    assembly.addObject(obj)
    return obj

log("Creating parts...")

# Left: thickness x depth x height, center at (thickness/2, depth/2, height/2)
L = make_box("Левая_боковина", "Params.Thickness", "Params.Depth", "Params.Height", "0 mm", "0 mm", "0 mm")
log("  Left OK")

# Right: thickness x depth x height, center at (Width - thickness/2, depth/2, height/2)
R = make_box("Правая_боковина", "Params.Thickness", "Params.Depth", "Params.Height", "0 mm", "0 mm", "0 mm")
log("  Right OK")

# Top: (Width-2T) x Depth x Thickness, at center between sides
T = make_box("Верхняя_панель", "Params.Width - 2*Params.Thickness", "Params.Depth", "Params.Thickness", "0 mm", "0 mm", "0 mm")
log("  Top OK")

# Bottom
B = make_box("Нижняя_панель", "Params.Width - 2*Params.Thickness", "Params.Depth", "Params.Thickness", "0 mm", "0 mm", "0 mm")
log("  Bottom OK")

# Shelf
S = make_box("Полка", "Params.Width - 2*Params.Thickness", "Params.Depth", "Params.Thickness", "0 mm", "0 mm", "0 mm")
log("  Shelf OK")

# Back
K = make_box("Задняя_стенка", "Params.Width - 2*Params.Thickness", "Params.BackThickness", "Params.Height - Params.Thickness", "0 mm", "0 mm", "0 mm")
log("  Back OK")

# Now set correct positions manually (Part::Box placement override)
# We need to use Placement with the correct center positions
# Left: at X=0, Y=0, Z=0 — but Part::Box origin is center, so center at (T/2, D/2, H/2)
# Right: at X=Width-T, Y=0, Z=0 — center at (Width-T/2, D/2, H/2)
# etc.

# Actually, let me set positions properly using App.Placement
# Left: box center at (thickness/2, depth/2, height/2) — but we want the box at the corner
# Since Part::Box origin is center, to place it at corner (0,0,0) we need center at (T/2, D/2, H/2)
# But we're using expressions for size, so we need to calculate positions dynamically

log("Setting positions...")
T_val = "Params.Thickness"
D_val = "Params.Depth"
H_val = "Params.Height"
W_val = "Params.Width"

# For Part::Box, the origin is at the center. To place at corner (0,0,0), center = (w/2, d/2, h/2)
L.Placement = App.Placement(App.Vector(300.0, 150.0, 400.0), App.Rotation(0, 0, 0))
log("  Left placed")

# Actually, let me use expressions for positions too
# But App.Placement can't be set via setExpression easily
# Instead, use Part::Rectangle or create boxes from vectors

# Simpler approach: just create the boxes at correct positions
# Left: at origin, dimensions T x D x H → center at T/2, D/2, H/2
L = assembly.getObject("Левая_боковина")
L.Placement = App.Placement(App.Vector(0.0, 0.0, 0.0), App.Rotation(0, 0, 0))
log("  Left positioned")

R = assembly.getObject("Правая_боковина")
R.Placement = App.Placement(App.Vector(0.0, 0.0, 0.0), App.Rotation(0, 0, 0))
log("  Right positioned")

T = assembly.getObject("Верхняя_панель")
T.Placement = App.Placement(App.Vector(0.0, 0.0, 0.0), App.Rotation(0, 0, 0))
log("  Top positioned")

B = assembly.getObject("Нижняя_панель")
B.Placement = App.Placement(App.Vector(0.0, 0.0, 0.0), App.Rotation(0, 0, 0))
log("  Bottom positioned")

S = assembly.getObject("Полка")
S.Placement = App.Placement(App.Vector(0.0, 0.0, 0.0), App.Rotation(0, 0, 0))
log("  Shelf positioned")

K = assembly.getObject("Задняя_стенка")
K.Placement = App.Placement(App.Vector(0.0, 0.0, 0.0), App.Rotation(0, 0, 0))
log("  Back positioned")

doc.recompute()
log("Recompute OK")

# Verify
report = {"version": ".".join(str(v) for v in App.Version()[:3]), "details": []}
for obj in assembly.Objects:
    sh = obj.Shape; bb = sh.BoundBox
    report["details"].append({
        "name": obj.Name, "valid": bool(sh.isValid()), "solids": len(sh.Solids),
        "bbox": [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)],
        "volume": round(sh.Volume, 1), "area": round(sh.Area, 1),
        "pos": [round(bb.XMin, 1), round(bb.YMin, 1), round(bb.ZMin, 1)]
    })
    log(f"  {obj.Name}: valid={sh.isValid()}, bbox={bb.XLength}x{bb.YLength}x{bb.ZLength}, pos=({bb.XMin},{bb.YMin},{bb.ZMin})")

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

log("V4 DONE")
log(json.dumps(report, indent=2))

App.closeDocument(doc.Name)
App.quit()
