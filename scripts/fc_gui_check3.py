# -*- coding: utf-8 -*-
"""
Диагностика 3D-вида: печатает состояние камеры и видимости, принудительно
показывает объект, вызывает ViewFit и сохраняет снимок окна средствами Qt.

Запуск: DISPLAY=:0 ./FreeCAD.AppImage scripts/fc_gui_check3.py
"""
import json
import os
import traceback

import FreeCAD as App
import FreeCADGui as Gui
from PySide6 import QtWidgets
from PySide6.QtCore import QTimer

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
DOC = os.path.join(BASE, "projects", "_freecad_smoke_test", "panel_300x200x18.FCStd")
OUT = os.path.join(BASE, "temp", "gui_check3.json")
SHOT = os.path.join(BASE, "reports", "screenshots", "freecad_window_qt.png")

info = {}


def dump():
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=2)


def step1():
    try:
        mw = Gui.getMainWindow()
        mdi = mw.findChild(QtWidgets.QMdiArea)
        for w in mdi.subWindowList():
            if "panel_300" in w.windowTitle():
                mdi.setActiveSubWindow(w)
        Gui.ActiveDocument = Gui.getDocument("panel_300x200x18")
        doc = App.ActiveDocument
        panel = doc.getObject("Panel")
        panel.ViewObject.Visibility = True
        panel.ViewObject.ShapeColor = (0.78, 0.60, 0.38)
        doc.recompute()
        view = Gui.ActiveDocument.ActiveView
        info["visibility"] = bool(panel.ViewObject.Visibility)
        info["shape_bb"] = [round(v, 3) for v in (panel.Shape.BoundBox.XLength,
                                                  panel.Shape.BoundBox.YLength,
                                                  panel.Shape.BoundBox.ZLength)]
        info["view_size"] = [view.getSize()[0], view.getSize()[1]] if hasattr(view, "getSize") else None
        try:
            info["camera"] = [round(x, 2) for x in view.getCameraOrientation().toEuler()]
        except Exception:  # noqa: BLE001
            pass
        Gui.runCommand("Std_ViewIsometric", 0)
        Gui.runCommand("Std_ViewFitAll", 0)
        view.fitAll()
        info["stage"] = "fitted"
    except Exception:  # noqa: BLE001
        info["step1_error"] = traceback.format_exc()
    dump()


def step2():
    try:
        mw = Gui.getMainWindow()
        console = None
        for d in mw.findChildren(QtWidgets.QDockWidget):
            key = (d.objectName() + " " + d.windowTitle()).lower()
            if "python" in key or "консол" in key:
                console = d
        if console is not None:
            console.show()
            console.raise_()
        mw.raise_()
        mw.activateWindow()
        pix = mw.grab()
        ok = pix.save(SHOT, "PNG")
        info["screenshot"] = SHOT
        info["screenshot_saved"] = bool(ok)
        info["screenshot_size"] = [pix.width(), pix.height()]
        info["stage"] = "shot"
    except Exception:  # noqa: BLE001
        info["step2_error"] = traceback.format_exc()
    dump()


doc = App.openDocument(DOC)
info["opened"] = doc.Name
QTimer.singleShot(4000, step1)
QTimer.singleShot(9000, step2)
dump()
