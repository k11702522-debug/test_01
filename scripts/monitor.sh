#!/usr/bin/env bash
# Сэмплер ресурсов: RAM, MemAvailable, кэш, swap, VRAM, температуры CPU/GPU.
# Использование: monitor.sh <файл.csv> &   затем kill по PID.
OUT="${1:-$HOME/Hermes_Workspace/AI_Woodworking_Studio/logs/monitor.csv}"
echo "ts,mem_used_gib,mem_avail_gib,cached_gib,swap_used_mib,vram_used_mib,vram_free_mib,gpu_temp,cpu_temp,cpu_pkg_w" > "$OUT"
while true; do
  ts=$(date +%s)
  read -r mu ma ca <<<"$(awk '/^MemTotal:/{t=$2}/^MemAvailable:/{a=$2}/^Cached:/{c=$2}END{printf "%.2f %.2f %.2f", (t-a)/1048576, a/1048576, c/1048576}' /proc/meminfo)"
  sw=$(awk '/^SwapTotal:/{t=$2}/^SwapFree:/{f=$2}END{printf "%.0f", (t-f)/1024}' /proc/meminfo)
  vram=$(nvidia-smi --query-gpu=memory.used,memory.free,temperature.gpu,power.draw --format=csv,noheader,nounits | tr -d ' ')
  cput=$(sensors 2>/dev/null | awk '/^Package id 0:/{gsub("[+°C]","",$4); print $4}' | head -1)
  vram_used=$(echo "$vram" | cut -d, -f1); vram_free=$(echo "$vram" | cut -d, -f2)
  gput=$(echo "$vram" | cut -d, -f3); gpuw=$(echo "$vram" | cut -d, -f4)
  echo "$ts,$mu,$ma,$ca,$sw,$vram_used,$vram_free,$gput,${cput:-NA},$gpuw" >> "$OUT"
  sleep 2
done
