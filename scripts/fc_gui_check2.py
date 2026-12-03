# -*- coding: utf-8 -*-
"""
GUI-проверка FreeCAD (этап 2): открывает тестовую панель, а затем по таймеру
(после старта цикла событий, когда стартовая страница уже отрисована)
переключает вкладку на 3D-вид, включает аксонометрию и консоль Python.

Запуск: DISPLAY=:0 ./FreeCAD.AppImage scripts/fc_gui_check2.py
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
OUT = os.path.join(BASE, "temp", "gui_check2.json")

info = {"stage": "start"}


def dump():
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=2)


def find_console(mw):
    for d in mw.findChildren(QtWidgets.QDockWidget):
        key = (d.objectName() + " " + d.windowTitle()).lower()
        if "python" in key or "консол" in key:
            return d
    return None


def fix_view():
    try:
        mw = Gui.getMainWindow()
        mdi = mw.findChild(QtWidgets.QMdiArea)
        subs = [w.windowTitle() for w in mdi.subWindowList()] if mdi else []
        info["mdi_windows_at_fix"] = subs
        target = None
        for w in (mdi.subWindowList() if mdi else []):
            if "panel_300" in w.windowTitle():
                target = w
        if target is not None:
            mdi.setActiveSubWindow(target)
            info["mdi_activated"] = target.windowTitle()

        Gui.ActiveDocument = Gui.getDocument("panel_300x200x18")
        view = Gui.ActiveDocument.ActiveView
        view.viewAxonometric()
        view.fitAll()
        info["view_after_fix"] = type(view).__name__

        console = find_console(mw)
        if console is not None:
            console.show()
            console.raise_()
            info["console_visible"] = console.isVisible()
            info["console_name"] = console.objectName()

        info["active_subwindow_after"] = mdi.activeSubWindow().windowTitle() if mdi and mdi.activeSubWindow() else None
        info["stage"] = "fixed"
    except Exception:  # noqa: BLE001
        info["fix_error"] = traceback.format_exc()
    finally:
        dump()
        print("GUI_FIX_DONE", info.get("stage"))


try:
    doc = App.openDocument(DOC)
    info["opened"] = doc.Name
    info["objects"] = [f"{o.Name}|{o.Label}|{o.TypeId}" for o in doc.Objects]
    Gui.ActiveDocument = Gui.getDocument(doc.Name)
    info["view_type"] = type(Gui.ActiveDocument.ActiveView).__name__
    QTimer.singleShot(4000, fix_view)
    QTimer.singleShot(9000, lambda: (dump(), print("GUI_STATE", json.dumps(info, ensure_ascii=False))))
    info["stage"] = "scheduled"
except Exception:  # noqa: BLE001
    info["error"] = traceback.format_exc()
finally:
    dump()
