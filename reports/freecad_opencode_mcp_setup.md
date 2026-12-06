# FreeCAD + FreeCAD MCP + OpenCode + DeepSeek — базовая интеграция

> **КОНТРОЛЬНАЯ ТОЧКА №1 проекта AI Woodworking Studio.**
> Зафиксировано рабочее состояние базовой интеграции FreeCAD ↔ OpenCode ↔ MCP.
> Предыдущие исследовательские материалы (этапы Qwen и ранний аудит FreeCAD)
> выведены из рабочего каталога `reports/`; проект проектируется с чистого листа
> от этой точки. Резервная копия старых материалов:
> `backups/reports-pre-clean-20261206/` (вне git), история — в git.

Дата: 2026-12-06
Рабочее пространство: `/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio`
Статус: базовая интеграция выполнена и проверена; агент создаёт и изменяет
3D-объекты в реально запущенном FreeCAD.

---

## 1. FreeCAD: расположение и версия

| Параметр | Значение |
| --- | --- |
| Исполняемый файл | `/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio/tools/freecad/FreeCAD_1.1.4-Linux-x86_64-py311.AppImage` |
| Размер | 783 МБ, права `-rwxr-xr-x` (исполнение разрешено) |
| Версия приложения | **FreeCAD 1.1.4**, ревизия `20260928 (Git shallow)`, коммит `4fd3bf32` |
| Встроенный Python | **3.11.14** (conda-forge) |
| Интерфейс | GUI работает: окно `FreeCAD 1.1.4`, WM_CLASS `freecad.FreeCAD` |
| Пользовательские данные | `~/.local/share/FreeCAD/v1-1/` |
| Настройки | `~/.config/FreeCAD/FreeCAD.conf`, `~/.config/FreeCAD/v1-1/` |
| Кэш | `~/.cache/FreeCAD/` |

Версия получена не по названию файла, а из самого приложения:

```bash
cd tools/freecad
./FreeCAD_1.1.4-Linux-x86_64-py311.AppImage freecadcmd --version
# FreeCAD 1.1.4 Revision: 20260928 (Git shallow)

./FreeCAD_1.1.4-Linux-x86_64-py311.AppImage freecadcmd -c \
  "import FreeCAD,os,sys; print(FreeCAD.Version()); print(FreeCAD.getUserAppDataDir()); print(sys.version)"
```

Фактический каталог дополнений, полученный изнутри FreeCAD:
`/home/konstantin/.local/share/FreeCAD/v1-1/Mod`
(не `~/.FreeCAD/Mod` и не `~/.local/share/FreeCAD/Mod`).

Других установок FreeCAD не найдено: в PATH нет `freecad`/`freecadcmd`, нет
`.desktop`-файлов FreeCAD, нет пакетов Flatpak/Snap. Единственный AppImage в
домашнем каталоге — наш; прочие найденные AppImage (Handy) к FreeCAD отношения
не имеют.

### Системное окружение

| Компонент | Версия |
| --- | --- |
| ОС | Linux Mint 22.3, сессия X11 (`DISPLAY=:0`) |
| Системный Python | 3.12.3 (`/usr/bin/python3`) |
| uv | 0.13.6 (`~/.local/bin/uv`) |
| uvx | 0.13.6 (`~/.local/bin/uvx`) |
| OpenCode | v2.4.4 |

### Об актуальной версии FreeCAD

На официальном сайте `freecad.org` на 2026-12-06 опубликован релиз **FreeCAD 26.3**
от 2026-12-03 (сменилась схема нумерации версий). Наша сборка 1.1.4 — от
2026-09-28, то есть на один крупный релиз старше.

Решение: **не обновлять и не заменять текущую установку**. Причина — freecad-mcp
0.1.33 документирует поддержку FreeCAD 1.1, а 26.3 выпущен три дня назад;
сначала нужна стабильная база. Позже можно параллельно поставить AppImage 26.3
в отдельный каталог (например, `tools/freecad/26.3/`) и проверить совместимость
addon, не трогая рабочую 1.1.4.

---

## 2. Запуск FreeCAD

Создан пользовательский ярлык меню:

`/home/konstantin/.local/share/applications/freecad-appimage.desktop`

```ini
[Desktop Entry]
Type=Application
Name=FreeCAD
Exec=/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio/tools/freecad/FreeCAD_1.1.4-Linux-x86_64-py311.AppImage %F
Icon=/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio/tools/freecad/icons/org.freecad.FreeCAD.svg
Terminal=false
Categories=Engineering;Science;Graphics;3DGraphics;
StartupWMClass=freecad.FreeCAD
```

Иконки извлечены из самого AppImage в `tools/freecad/icons/`
(`org.freecad.FreeCAD.svg`, `org.freecad.FreeCAD.png`).

Проверка: `desktop-file-validate` — без ошибок (только информационный hint о
нескольких категориях), `gtk-launch freecad-appimage` запустил приложение,
окно `FreeCAD 1.1.4` появилось. Дублирующих ярлыков FreeCAD не было.

---

## 3. Установленные компоненты MCP

### 3.1. FreeCAD MCP Addon (внутри FreeCAD)

| Параметр | Значение |
| --- | --- |
| Версия | **0.1.33** |
| Каталог | `/home/konstantin/.local/share/FreeCAD/v1-1/Mod/FreeCADMCP` |
| Источник | `https://github.com/neka-nat/freecad-mcp` (ветка `main`, tarball от 2026-11-29) |
| Протокол RPC | 6 (по данным `get_rpc_status`) |

Каталог `Mod` до установки отсутствовал, поэтому резервная копия не требовалась.
Скопирован ровно один уровень: `Mod/FreeCADMCP/InitGui.py` (без вложенного
`FreeCADMCP/FreeCADMCP`).

### 3.2. FreeCAD MCP Server (внешний процесс)

| Параметр | Значение |
| --- | --- |
| Пакет | `freecad-mcp` **0.1.33** из PyPI (кэш uv) |
| Запуск | `uvx freecad-mcp` |
| Python | 3.12.3 (системный), требование пакета `>=3.12` — выполнено |
| Исходники | `tools/freecad-mcp/` (распакованный архив репозитория) |
| Проверка CLI | `uvx freecad-mcp --help` — работает |

Встроенный Python FreeCAD (3.11.14) для внешнего сервера **не использовался** и
пакетов в него не устанавливалось.

---

## 4. Подключение к OpenCode

Глобальная конфигурация `~/.config/opencode/opencode.jsonc` **не изменялась**.
Создана проектная конфигурация:

`/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio/opencode.jsonc`

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "freecad": {
        "type": "local",
        "command": ["/home/konstantin/.local/bin/uvx", "freecad-mcp"],
        "cwd": "."
      }
    }
  }
}
```

Использован актуальный формат OpenCode v2: серверы лежат в `mcp.servers`.
Указан абсолютный путь к `uvx`, чтобы запуск не зависел от PATH графической сессии.

Проверка:

```bash
cd /home/konstantin/Hermes_Workspace/AI_Woodworking_Studio
opencode mcp list
# ✓ freecad  connected
```

Сервер подключился к текущей сессии автоматически, инструменты доступны агенту.

### Доступные инструменты (18)

`create_document`, `list_documents`, `reload_document`, `create_object`,
`edit_object`, `delete_object`, `get_objects`, `get_object`, `get_view`,
`execute_code`, `execute_code_async`, `get_async_status`,
`execute_code_headless`, `get_task_status`, `get_rpc_status`,
`insert_part_from_library`, `get_parts_list`, `run_fem_analysis`.

---

## 5. RPC-сервер и безопасность

| Параметр | Значение |
| --- | --- |
| Адрес | **127.0.0.1:9875** (только loopback) |
| Проверка сокета | `ss -ltnp \| grep 9875` → `LISTEN 127.0.0.1:9875 ... users:(("freecad",...))` |
| Проверка XML-RPC | `ping()` → `True`, `get_rpc_status()` → `rpc_server: running`, `gui_dispatch: healthy` |
| Удалённые подключения | выключены (`remote_enabled: false`) |
| Auth token | не задан (локально не требуется) |
| Режим доступа | **trusted** (не restricted) |

Настройки addon:
`/home/konstantin/.local/share/FreeCAD/v1-1/freecad_mcp_settings.json`

```json
{
  "remote_enabled": false,
  "allowed_ips": "127.0.0.1",
  "auto_start_rpc": true,
  "auth_token": "",
  "restricted_mode": false,
  "project_roots": []
}
```

`auto_start_rpc: true` означает: при каждом запуске FreeCAD RPC-сервер поднимается
сам, без ручного нажатия кнопки. Порт наружу не публикуется.

**Важно:** режим trusted разрешает `execute_code` — выполнение произвольного Python
внутри FreeCAD с правами пользователя. Это нужно для полноценного
CAD-моделирования, но работать следует только с локальными доверенными файлами и
не включать Remote Connections.

Restricted-режим сознательно не включался: он отключает произвольный Python и
часть операций редактирования, что ломает сценарии параметрической мебели.

---

## 6. Проверочный эксперимент (Этап F)

Выполнено через MCP из OpenCode, без ручных действий в GUI:

1. Создан документ `MCP_Test`.
2. Создан объект `Part::Box` с именем `Plywood_100x100x18`.
3. Размеры: `Length = 100 мм`, `Width = 100 мм`, `Height = 18 мм`.
4. Label: `Фанера 100x100x18`.
5. Параметры прочитаны через `get_object`.
6. `Length` изменён со 100 на 150 мм, Label → `Фанера 150x100x18`.
7. Геометрия перечитана через `get_objects`.
8. 3D-вид получен через `get_view` (изометрия, 1024×768).
9. Проект сохранён в `test_models/`.

Результаты:

| Проверка | До | После |
| --- | --- | --- |
| Length | 100.0 mm | **150.0 mm** |
| Width | 100.0 mm | 100.0 mm |
| Height | 18.0 mm | 18.0 mm |
| Volume | 180 000 мм³ | **270 000 мм³** |
| Area | 27 200 мм² | 39 000 мм² |
| Грани / рёбра / вершины | 6 / 12 / 8 | 6 / 12 / 8 |

Объём 270 000 = 150 × 100 × 18 — геометрия изменилась корректно.

Файлы:

- `test_models/MCP_Test.FCStd` (7,2 КБ)
- `test_models/MCP_Test_isometric.png` (9,0 КБ, 1024×768)

Существующие проекты не перезаписывались: документ создан с новым именем,
сохранение выполнено в новый каталог.

---

## 7. Возникшие ошибки и их устранение

1. **`AppImage --version` и `--help` не выводят текст.**
   AppImage — это упаковка; аргументы нужно передавать внутреннему бинарнику.
   Решение: `./FreeCAD...AppImage freecadcmd --version`.

2. **`git clone https://github.com/neka-nat/freecad-mcp.git` падал с
   `gnutls_handshake() failed`.**
   Похоже на нестабильный TLS к GitHub в момент операции. Решение: скачан
   официальный tarball через `codeload.github.com` и распакован в
   `tools/freecad-mcp` (`--strip-components=1`). Содержимое и версия совпадают
   с репозиторием (0.1.33).

3. **Запрос версии пакета к pypi.org через `curl` завис/вернул пустой ответ.**
   На установку не повлияло: `uvx` успешно скачал пакет из своего индекса.
   Фактическая версия подтверждена по `freecad_mcp-0.1.33.dist-info` в кэше uv и
   по `addon_version` в ответе RPC.

4. **Неверный `StartupWMClass`.**
   Первоначально указан `FreeCAD`, фактический класс окна — `freecad.FreeCAD`.
   Ярлык исправлен, проверен повторным запуском.

5. **Риск неверного пути addon.**
   Документация даёт разные пути для Ubuntu/Debian/Arch. Путь получен из
   работающего FreeCAD (`FreeCAD.getUserAppDataDir()`), а не угадан.

---

## 8. Что осталось сделать вручную

Критичных действий не осталось. Опционально:

- При желании переименовать/закрепить ярлык FreeCAD в избранном меню.
- Позже — отдельно оценить переход на FreeCAD 26.3 параллельной установкой.
- Для полноценной работы с DeepSeek выбрать модель в OpenCode (`/models`);
  текущая сессия использует настроенную модель, MCP от модели не зависит.

Перезапуск OpenCode после изменения `opencode.jsonc` не требуется, если сессия
уже видит инструменты `freecad` (проверено). В новом окне конфигурация
подхватится автоматически.

---

## 9. Как запустить после перезагрузки компьютера

1. Открыть меню приложений → **FreeCAD** (ярлык уже установлен).
   Либо из терминала:
   ```bash
   /home/konstantin/Hermes_Workspace/AI_Woodworking_Studio/tools/freecad/FreeCAD_1.1.4-Linux-x86_64-py311.AppImage
   ```
2. Дождаться загрузки GUI. RPC-сервер стартует автоматически
   (`auto_start_rpc: true`). Проверка:
   ```bash
   ss -ltnp | grep 9875
   # LISTEN 127.0.0.1:9875 ... users:(("freecad",...))
   ```
3. Запустить OpenCode в каталоге проекта:
   ```bash
   cd /home/konstantin/Hermes_Workspace/AI_Woodworking_Studio
   opencode
   ```
4. Проверить подключение:
   ```bash
   opencode mcp list
   # ✓ freecad  connected
   ```
5. Если RPC не поднялся (например, настройки сброшены): в FreeCAD выбрать
   workbench **MCP Addon** → меню **FreeCAD MCP** → **Start RPC Server**.
   Там же при необходимости включить **Auto-Start Server**.

---

## 10. Как отключить MCP-сервер

Вариант А — временно, без изменения конфигурации:

- В FreeCAD: workbench **MCP Addon** → **FreeCAD MCP** → **Stop RPC Server**.
- Или в OpenCode: `/mcps` → отключить `freecad` (до перезапуска).

Вариант Б — полностью:

1. В FreeCAD снять галочку **Auto-Start Server** (чтобы сервер не поднимался при
   следующем запуске).
2. В `opencode.jsonc` поставить серверу `"disabled": true`:
   ```json
   "freecad": {
     "type": "local",
     "command": ["/home/konstantin/.local/bin/uvx", "freecad-mcp"],
     "cwd": ".",
     "disabled": true
   }
   ```
   или удалить блок `freecad`.
3. Перезапустить OpenCode.

Сам addon можно убрать, удалив `~/.local/share/FreeCAD/v1-1/Mod/FreeCADMCP`;
пакет `freecad-mcp` — командой `uv cache clean freecad-mcp` (по желанию).

---

## 11. Итоговая проверка критерия успеха

- FreeCAD открыт и работает — да.
- OpenCode подключён к нему через MCP — да (`✓ freecad connected`).
- Агент самостоятельно создал Box 100×100×18 — да.
- Агент изменил X на 150 и перечитал геометрию — да (Volume 270 000 мм³).
- Агент получил 3D-изображение — да.
- Проект сохранён в `test_models/` — да.

Критерий текущего задания выполнен.

---

## 12. Предложение: следующий этап AI Woodworking Studio

Ничего дополнительно не устанавливаем. Предлагаемый порядок работ:

### Этап 1. Каркас собственного workbench
- Создать `Mod/AIWoodworking` (Python-workbench) с панелью инструментов и меню.
- Разделить код: `core/` (параметры, материалы), `ui/` (панели), `commands/`.
- Добавить безопасный слой поверх MCP: именованные операции вместо прямого
  `execute_code`.

### Этап 2. Локальная Qwen + облачный DeepSeek
- OpenCode: профили моделей для DeepSeek (сложные задачи) и локальной Qwen
  (приватные/офлайн-задачи).
- Разделить роли: Qwen — быстрые правки и подсказки, DeepSeek — генерация
  параметрических моделей и кода.
- Хранить ключи только в env, не в репозитории.

### Этап 3. Русификация
- Перевод команд, панелей и сообщений собственного workbench.
- Словарь терминов (фанера, кромка, четверть, шкант, карман, фрезеровка).
- Не править системные файлы FreeCAD — только свои модули и переводы.

### Этап 4. Библиотека фанерных деталей и соединений
- Параметрические детали: полка, боковина, дно, фасад, задняя стенка.
- Соединения: шкант, конфирмат, карман, ласточкин хвост, паз/гребень.
- JSON/YAML-каталог материалов (толщины 6/10/18 мм, припуски, кромка).

### Этап 5. Параметрическая генерация мебели
- Описание изделия (ширина/высота/глубина/толщина/полки) → дерево деталей.
- Генерация тел и сборки, автоматические допуски и зазоры.
- Проверка коллизий и минимальных перемычек.

### Этап 6. Списки деталей и спецификации
- BOM: деталь, материал, размеры, количество, кромка, площадь.
- Экспорт CSV/XLSX и чертежей-раскладок.

### Этап 7. Проверка геометрии
- Автотесты: замкнутость тел, толщина, пересечения, вылеты, допустимые углы.
- Отчёт о проблемах прямо в панели.

### Этап 8. FreeCAD CAM и Mach3
- Изучить встроенный CAM-workbench, операции Profile/Pocket/Drill.
- Создать постпроцессор под Mach3 (мм, G21, G90, M3/M5, безопасная Z).
- Сначала — только симуляция и проверка G-code; к станку не подключаться.

### Этап 9. Производственный G-code
- Тестовые раскрои на фанерных заготовках, проверка лимитов и нуля.
- Только после ручной верификации — первый безопасный запуск на станке.

Рекомендуемый первый шаг следующего этапа — Этап 1 (каркас workbench) вместе с
Этапом 4 (каталог деталей), чтобы сразу получить практическую мебельную функцию.
