#!/usr/bin/env bash
# claude-task.sh — headless-канал к Claude Code (аналог `codex exec`).
#
# Claude Code на этой машине не имеет своего OAuth-логина и работает только
# через локальный fcc-прокси (127.0.0.1:8082), который обслуживает и
# интерактивную сессию пользователя. Скрипт ничего в fcc не меняет:
# если прокси не поднят, fcc-claude поднимает его сам.
#
# Использование:
#   ./claude-task.sh "задача"                    # 10 turns, текущий каталог
#   ./claude-task.sh "задача" 5                  # 5 turns
#   ./claude-task.sh "задача" 10 /path/to/repo   # явный workdir
#   CLAUDE_JSON=1 ./claude-task.sh "задача"      # JSON с session_id и стоимостью
#
# Продолжить разговор:
#   fcc-claude -p "продолжай" --resume <session_id> --max-turns 5

set -uo pipefail

if [ $# -lt 1 ]; then
    echo "usage: $0 \"задача\" [max-turns] [workdir]" >&2
    exit 2
fi

TASK=$1
MAX_TURNS=${2:-10}
WORKDIR=${3:-$PWD}
LOG_DIR=$HOME/.hermes/cache/scratch/claude-tasks
LOG=$LOG_DIR/$(date +%Y%m%d-%H%M%S)-$$.log

mkdir -p "$LOG_DIR"

command -v fcc-claude >/dev/null 2>&1 || { echo "fcc-claude не найден в PATH" >&2; exit 127; }
[ -d "$WORKDIR" ] || { echo "нет такого каталога: $WORKDIR" >&2; exit 2; }

# git-репозиторий не обязателен для claude (в отличие от codex), но полезен
# для последующей проверки через git diff — предупреждаем, не блокируем.
if ! git -C "$WORKDIR" rev-parse --git-dir >/dev/null 2>&1; then
    echo "[warn] $WORKDIR не git-репозиторий: изменения не проверить через git diff" >&2
fi

if ! ss -ltn 2>/dev/null | grep -q '127.0.0.1:8082\|0.0.0.0:8082'; then
    echo "[info] fcc-прокси не слушает 8082 — fcc-claude поднимет его сам" >&2
fi

EXTRA=()
[ "${CLAUDE_JSON:-0}" = "1" ] && EXTRA+=(--output-format json)

cd "$WORKDIR" || exit 2
fcc-claude -p "$TASK" --max-turns "$MAX_TURNS" "${EXTRA[@]}" 2>&1 | tee "$LOG"
status=${PIPESTATUS[0]}
echo "[log] $LOG" >&2
exit "$status"
