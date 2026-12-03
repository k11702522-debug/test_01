#!/bin/bash
# Wrapper для запуска Python-скрипта в FreeCAD headless
APPIMAGE="$1"
shift
# Запускаем AppImage с --headless, передаём скрипт как аргумент
# Перенаправляем stdout/stderr в лог
exec "$APPIMAGE" --headless "$@" 2>&1
