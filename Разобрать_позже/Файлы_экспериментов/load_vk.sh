#!/bin/bash
# Stage D final: short (<=30 s) real GPU load on the RTX 3050 with vkcube in
# VK_PRESENT_MODE_IMMEDIATE_KHR (no vsync) + 1 Hz nvidia-smi sampling.
# Watchdog: GPU 80 C / CPU 90 C -> stop immediately.
cd /home/konstantin/Hermes_Workspace || exit 1
export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.json
OUT=gpu_load2.csv
echo "ts,label,enforced_limit_W,draw_avg_W,draw_inst_W,pstate,gpu_clk_MHz,mem_clk_MHz,temp_C,util_gpu_pct,util_mem_pct,swpcap_us,swtslow_us,cpu_avg_MHz,cpu_temp_C" > "$OUT"

row() { # $1 label
  TS=$(date +%H:%M:%S.%3N)
  L=$(nvidia-smi --query-gpu=enforced.power.limit,power.draw.average,power.draw.instant,pstate,clocks.gr,clocks.mem,temperature.gpu,utilization.gpu,utilization.memory,clocks_event_reasons_counters.sw_power_cap,clocks_event_reasons_counters.sw_thermal_slowdown --format=csv,noheader,nounits 2>&1 | tr -d ' ')
  CF=$(awk '{s+=$1; n++} END{printf "%d", s/n}' /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq)
  CT=$(cat /sys/class/thermal/thermal_zone4/temp)
  echo "$TS,$1,$L,$((CF/1000)),$((CT/1000))" >> "$OUT"
}

echo "== 3 s pre-load baseline $(date +%H:%M:%S.%3N) =="
row pre; sleep 1; row pre; sleep 1; row pre

echo "== load start $(date +%H:%M:%S.%3N) =="
vkcube --present_mode 0 --width 1600 --height 900 > vkcube_load2.txt 2>&1 &
G=$!
STOP=""
for ((i=0;i<30;i++)); do
  row load
  if [ $i -eq 12 ]; then nvidia-smi -q -d PERFORMANCE > nvsmi_perf_load.txt 2>&1; fi
  GT=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits 2>/dev/null | tr -d ' ')
  CT=$(( $(cat /sys/class/thermal/thermal_zone4/temp) / 1000 ))
  if [ -n "$GT" ] && [ "$GT" -ge 80 ]; then STOP="GPU ${GT}C>=80C"; break; fi
  if [ "$CT" -ge 90 ]; then STOP="CPU ${CT}C>=90C"; break; fi
  kill -0 $G 2>/dev/null || { STOP="vkcube exited early"; break; }
  sleep 1
done
if [ -n "$STOP" ]; then echo "!! watchdog: $STOP"; else echo "30 s reached"; fi
kill $G 2>/dev/null; wait $G 2>/dev/null
echo "== load stop $(date +%H:%M:%S.%3N) =="
echo "--- vkcube stdout ---"; head -5 vkcube_load2.txt

echo "== 30 s post-load $(date +%H:%M:%S.%3N) =="
for ((i=0;i<30;i++)); do row post; sleep 1; done
nvidia-smi -q -d PERFORMANCE > nvsmi_perf_after.txt 2>&1
echo "== done $(date +%H:%M:%S.%3N) rows=$(($(wc -l < "$OUT")-1)) =="
