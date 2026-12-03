#!/bin/bash
# One-shot cutover: free the host gateway lock held by the CLI-auto-started
# gateway so the systemd user service can start the Telegram adapter.
set -u
LOG=/home/konstantin/Hermes_Workspace/tg-cutover.log
exec >>"$LOG" 2>&1
echo "=== $(date -Is) cutover start ==="

PID=$(grep -o '"pid"[[:space:]]*:[[:space:]]*[0-9]*' /home/konstantin/.hermes/gateway.pid 2>/dev/null | head -1 | grep -o '[0-9]*$')
echo "gateway pid: ${PID:-none}"

if [ -n "${PID:-}" ] && kill -0 "$PID" 2>/dev/null; then
  kill -TERM "$PID" || true
  for i in $(seq 1 40); do
    kill -0 "$PID" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$PID" 2>/dev/null; then echo "still alive -> KILL"; kill -KILL "$PID" || true; sleep 1; fi
  echo "old gateway stopped"
else
  echo "no live manual gateway"
fi

systemctl --user reset-failed hermes-gateway >/dev/null 2>&1 || true
systemctl --user start hermes-gateway
echo "service start issued"
sleep 30
echo "--- unit state ---"
systemctl --user is-active hermes-gateway
echo "--- gateway.log (adapters) ---"
grep -iE "telegram|adapter|platform|No messaging" /home/konstantin/.hermes/logs/gateway.log | tail -25
echo "=== $(date -Is) cutover done ==="
