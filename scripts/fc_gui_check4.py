# -*- coding: utf-8 -*-
"""
Диагностика 3D-сцены: состояние scene graph, камера, offscreen-рендер через
ActiveView.saveImage(). Позволяет отделить проблему камеры от проблемы GL.

Запуск: DISPLAY=:0 ./FreeCAD.AppImage scripts/fc_gui_check4.py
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
OUT = os.path.join(BASE, "temp", "gui_check4.json")
SHOT1 = os.path.join(BASE, "reports", "screenshots", "freecad_render_iso.png")
SHOT2 = os.path.join(BASE, "reports", "screenshots", "freecad_render_top.png")

info = {}


def dump():
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=2)


def scene_report(view):
    out = {}
    try:
        sg = view.getSceneGraph()
        out["scene_children"] = sg.getNumChildren() if hasattr(sg, "getNumChildren") else None
    except Exception as exc:  # noqa: BLE001
        out["scene_error"] = repr(exc)
    try:
        out["camera_type"] = view.getCameraType()
        out["view_direction"] = [round(x, 3) for x in view.getViewDirection()]
        out["camera_position"] = [round(x, 3) for x in view.getCameraOrientation().multVec(
            App.Vector(0, 0, 1))] if hasattr(view, "getCameraOrientation") else None
    except Exception as exc:  # noqa: BLE001
        out["camera_error"] = repr(exc)
    return out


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
        view.setAxisCross(True)
        Gui.runCommand("Std_ViewIsometric", 0)
        Gui.SendMsgToActiveView("ViewFit")
        info["iso"] = scene_report(view)
        info["iso"]["saved"] = bool(view.saveImage(SHOT1, 1200, 800, "White"))
        info["stage"] = "iso"
    except Exception:  # noqa: BLE001
        info["step1_error"] = traceback.format_exc()
    dump()


def step2():
    try:
        view = Gui.ActiveDocument.ActiveView
        Gui.runCommand("Std_ViewTop", 0)
        Gui.SendMsgToActiveView("ViewFit")
        info["top"] = scene_report(view)
        info["top"]["saved"] = bool(view.saveImage(SHOT2, 1200, 800, "White"))
        info["stage"] = "top"
    except Exception:  # noqa: BLE001
        info["step2_error"] = traceback.format_exc()
    dump()


doc = App.openDocument(DOC)
info["opened"] = doc.Name
QTimer.singleShot(5000, step1)
QTimer.singleShot(10000, step2)
dump()
