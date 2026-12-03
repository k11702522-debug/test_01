# -*- coding: utf-8 -*-
"""
Финальная демонстрация: открывает тестовую панель, переключает вкладку,
ставит изометрию командой Std_ViewIsometric + ViewFit (в отличие от
view.fitAll(), команда гарантированно перерисовывает сцену), показывает
консоль Python.

Запуск: DISPLAY=:0 ./FreeCAD.AppImage scripts/fc_gui_present.py
"""
import json
import os

import FreeCAD as App
import FreeCADGui as Gui
from PySide6 import QtWidgets
from PySide6.QtCore import QTimer

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
DOC = os.path.join(BASE, "projects", "_freecad_smoke_test", "panel_300x200x18.FCStd")
OUT = os.path.join(BASE, "temp", "gui_present.json")
info = {}


def step():
    mw = Gui.getMainWindow()
    mdi = mw.findChild(QtWidgets.QMdiArea)
    for w in mdi.subWindowList():
        if "panel_300" in w.windowTitle():
            mdi.setActiveSubWindow(w)
    Gui.ActiveDocument = Gui.getDocument("panel_300x200x18")
    panel = App.ActiveDocument.getObject("Panel")
    panel.ViewObject.Visibility = True
    panel.ViewObject.ShapeColor = (0.78, 0.60, 0.38)
    App.ActiveDocument.recompute()

    Gui.runCommand("Std_ViewIsometric", 0)
    Gui.SendMsgToActiveView("ViewFit")
    Gui.SendMsgToActiveView("ViewFit")

    for d in mw.findChildren(QtWidgets.QDockWidget):
        key = (d.objectName() + " " + d.windowTitle()).lower()
        if "python" in key or "консол" in key:
            d.show()
            d.raise_()
            info["console"] = d.objectName()

    view = Gui.ActiveDocument.ActiveView
    info["view"] = type(view).__name__
    info["direction"] = [round(x, 3) for x in view.getViewDirection()]
    info["bbox"] = [round(v, 3) for v in (panel.Shape.BoundBox.XLength,
                                          panel.Shape.BoundBox.YLength,
                                          panel.Shape.BoundBox.ZLength)]
    info["volume"] = round(panel.Shape.Volume, 3)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=2)


doc = App.openDocument(DOC)
QTimer.singleShot(5000, step)
