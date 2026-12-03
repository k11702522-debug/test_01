import FreeCAD as App
import Part
import json
import os

print("FC_VERSION", App.Version())

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
PROJ = os.path.join(BASE, "projects", "first_parametric_shelf")
os.makedirs(PROJ, exist_ok=True)

doc = App.newDocument("Parametric_Shelf")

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

# Assembly
assembly = doc.addObject("App::DocumentObjectGroup", "Сборка")

# Left side
L = doc.addObject("Part::Box", "Левая_боковина")
L.setExpression("Height","Params.Height"); L.setExpression("Width","Params.Thickness")
L.setExpression("Length","Params.Depth");  L.setExpression("PositionX","0 mm")

# Right side
R = doc.addObject("Part::Box", "Правая_боковина")
R.setExpression("Height","Params.Height"); R.setExpression("Width","Params.Thickness")
R.setExpression("Length","Params.Depth");  R.setExpression("PositionX","Params.Width - Params.Thickness")

# Top
T = doc.addObject("Part::Box", "Верхняя_панель")
T.setExpression("Height","Params.Thickness"); T.setExpression("Width","Params.Width - 2*Params.Thickness")
T.setExpression("Length","Params.Depth"); T.setExpression("PositionX","Params.Thickness")
T.setExpression("PositionZ","Params.Height - Params.Thickness")

# Bottom
B = doc.addObject("Part::Box", "Нижняя_панель")
B.setExpression("Height","Params.Thickness"); B.setExpression("Width","Params.Width - 2*Params.Thickness")
B.setExpression("Length","Params.Depth"); B.setExpression("PositionX","Params.Thickness")

# Shelf
S = doc.addObject("Part::Box", "Полка")
S.setExpression("Height","Params.Thickness"); S.setExpression("Width","Params.Width - 2*Params.Thickness")
S.setExpression("Length","Params.Depth"); S.setExpression("PositionX","Params.Thickness")
S.setExpression("PositionZ","Params.ShelfPosition")

# Back
K = doc.addObject("Part::Box", "Задняя_стенка")
K.setExpression("Height","Params.Height - Params.Thickness")
K.setExpression("Width","Params.Width - 2*Params.Thickness")
K.setExpression("Length","Params.BackThickness")
K.setExpression("PositionX","Params.Thickness")
K.setExpression("PositionY","Params.Depth - Params.BackThickness")
K.setExpression("PositionZ","Params.Thickness")

doc.recompute()

report = {"freecad_version": ".".join(str(v) for v in App.Version()[:3]), "doc": doc.Name, "details": []}
for nm, obj in [("Левая_боковина",L),("Правая_боковина",R),("Верхняя_панель",T),("Нижняя_панель",B),("Полка",S),("Задняя_стенка",K)]:
    sh = obj.Shape; bb = sh.BoundBox
    report["details"].append({"name": nm, "valid": bool(sh.isValid()), "solids": len(sh.Solids), "bbox": [round(bb.XLength,1),round(bb.YLength,1),round(bb.ZLength,1)], "volume": round(sh.Volume,1)})
    assembly.addObject(obj)

FCSTD = os.path.join(PROJ, "Parametric_Shelf.FCStd")
STEP = os.path.join(PROJ, "Parametric_Shelf.step")
doc.saveAs(FCSTD)
report["fcstd"] = FCSTD
report["fcstd_size"] = os.path.getsize(FCSTD)

import Import
Import.export([L,R,T,B,S,K], STEP)
report["step"] = STEP
report["step_size"] = os.path.getsize(STEP)

# BOM
with open(os.path.join(PROJ, "Parametric_Shelf_BOM.csv"), "w") as f:
    f.write("Деталь;Количество;Длина X;Ширина Y;Толщина Z;Объем (мм3);Площадь (мм2);Материал\n")
    for d in report["details"]:
        nm = d["name"]
        qty = 2 if "боковина" in nm.lower() else 1
        f.write(f"{nm};{qty};{d['bbox'][0]};{d['bbox'][1]};{d['bbox'][2]};{d['volume']};{nm};Фанера\n")

print("SHELF_JSON")
print(json.dumps(report, indent=2))
print("END")

App.closeDocument(doc.Name)
App.quit()
