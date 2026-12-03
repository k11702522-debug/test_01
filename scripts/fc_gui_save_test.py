# -*- coding: utf-8 -*-
"""
Проверка GUI-сохранения и параметрического редактора:
 1. копирует тестовый документ в temp/,
 2. открывает копию в GUI и раскрывает Spreadsheet (редактор параметров),
 3. меняет длину 300 -> 320 через ячейку таблицы,
 4. сохраняет документ GUI-командой Std_Save,
 5. пишет отчёт (размеры до/после, mtime файла).

Запуск: DISPLAY=:0 ./FreeCAD.AppImage scripts/fc_gui_save_test.py
"""
import json
import os
import shutil

import FreeCAD as App
import FreeCADGui as Gui
from PySide6 import QtWidgets
from PySide6.QtCore import QTimer

BASE = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio"
SRC = os.path.join(BASE, "projects", "_freecad_smoke_test", "panel_300x200x18.FCStd")
DST = os.path.join(BASE, "temp", "gui_save_test.FCStd")
OUT = os.path.join(BASE, "temp", "gui_save_test.json")

if os.path.exists(DST):
    os.remove(DST)
shutil.copy2(SRC, DST)

info = {"file": DST}


def step():
    mw = Gui.getMainWindow()
    mdi = mw.findChild(QtWidgets.QMdiArea)
    for w in mdi.subWindowList():
        if "gui_save_test" in w.windowTitle():
            mdi.setActiveSubWindow(w)

    doc = App.ActiveDocument
    panel = doc.getObject("Panel")
    sheet = doc.getObject("Params")
    info["bbox_before"] = [round(v, 2) for v in (panel.Shape.BoundBox.XLength,
                                                 panel.Shape.BoundBox.YLength,
                                                 panel.Shape.BoundBox.ZLength)]
    info["mtime_before"] = os.path.getmtime(DST)

    # Раскрыть таблицу параметров (параметрический редактор) в отдельном виде
    try:
        sheet.ViewObject.doubleClicked()
        info["spreadsheet_opened"] = True
    except Exception as exc:  # noqa: BLE001
        info["spreadsheet_error"] = repr(exc)

    # Изменить параметр и пересчитать
    sheet.set("B2", "320 mm")
    doc.recompute()
    info["bbox_after_edit"] = [round(v, 2) for v in (panel.Shape.BoundBox.XLength,
                                                     panel.Shape.BoundBox.YLength,
                                                     panel.Shape.BoundBox.ZLength)]

    # Сохранение штатной GUI-командой
    Gui.runCommand("Std_Save", 0)
    info["mtime_after"] = os.path.getmtime(DST)
    info["size_after"] = os.path.getsize(DST)
    info["saved"] = info["mtime_after"] > info["mtime_before"]

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=2)


doc = App.openDocument(DST)
QTimer.singleShot(5000, step)
