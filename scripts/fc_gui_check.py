# -*- coding: utf-8 -*-
"""
GUI-проверка FreeCAD: открывает тестовую панель, переключает MDI-вкладку на
3D-вид, включает аксонометрию и панель Python console, пишет отчёт в JSON.

Запуск: DISPLAY=:0 ./FreeCAD.AppImage scripts/fc_gui_check.py
"""
import json
import os
import traceback

import FreeCAD as App
import FreeCADGui as Gui
from PySide6 import QtWidgets

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
DOC = os.path.join(BASE, "projects", "_freecad_smoke_test", "panel_300x200x18.FCStd")
OUT = os.path.join(BASE, "temp", "gui_check.json")

info = {"stage": "start"}


def dump():
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=2)


try:
    doc = App.openDocument(DOC)
    info["opened"] = doc.Name
    info["objects"] = [f"{o.Name}|{o.Label}|{o.TypeId}" for o in doc.Objects]
    dump()

    Gui.ActiveDocument = Gui.getDocument(doc.Name)
    view = Gui.ActiveDocument.ActiveView
    info["view_type"] = type(view).__name__
    view.viewAxonometric()
    view.fitAll()
    info["stage"] = "view_ready"

    mw = Gui.getMainWindow()
    mdi = mw.findChild(QtWidgets.QMdiArea)
    subs = []
    if mdi is not None:
        for w in mdi.subWindowList():
            subs.append(w.windowTitle())
            if "panel_300" in w.windowTitle():
                mdi.setActiveSubWindow(w)
                info["mdi_activated"] = w.windowTitle()
    info["mdi_windows"] = subs

    docks = []
    for d in mw.findChildren(QtWidgets.QDockWidget):
        docks.append({"name": d.objectName(), "title": d.windowTitle(), "visible": d.isVisible()})
    info["docks"] = docks

    shown = []
    for d in mw.findChildren(QtWidgets.QDockWidget):
        key = (d.objectName() + " " + d.windowTitle()).lower()
        if "python" in key or "консол" in key:
            d.show()
            d.raise_()
            shown.append(d.objectName() or d.windowTitle())
    info["python_console_shown"] = shown

    try:
        Gui.activateWorkbench("PartWorkbench")
        info["workbench"] = Gui.activeWorkbench().name()
    except Exception as exc:  # noqa: BLE001
        info["workbench_error"] = repr(exc)

    try:
        panel = Gui.ActiveDocument.getObject("Panel")
        panel.ShapeColor = (0.78, 0.60, 0.38)
        panel.Transparency = 0
        Gui.ActiveDocument.ActiveView.fitAll()
    except Exception as exc:  # noqa: BLE001
        info["color_error"] = repr(exc)

    info["stage"] = "done"
except Exception:  # noqa: BLE001
    info["error"] = traceback.format_exc()
finally:
    dump()
    print("GUI_CHECK_DONE", info.get("stage"), info.get("error", ""))
