#!/bin/bash
# Stage C2/E2: 60 s idle + 20 s vkcube load, per-core CPU frequency capture
cd /home/konstantin/Hermes_Workspace || exit 1
OUT=phase2.csv
CORES="0 1 2 3 4 5 6 7 8 9 10 11"
echo "ts,label,limit_W,draw_avg_W,draw_inst_W,pstate,gr_MHz,mem_MHz,gpu_C,util_pct,memutil_pct,cpu0,cpu1,cpu2,cpu3,cpu4,cpu5,cpu6,cpu7,cpu8,cpu9,cpu10,cpu11,pkg_C,tcpu_C" > "$OUT"

row() {
  TS=$(date +%H:%M:%S.%3N)
  G=$(nvidia-smi --query-gpu=enforced.power.limit,power.draw.average,power.draw.instant,pstate,clocks.gr,clocks.mem,temperature.gpu,utilization.gpu,utilization.memory --format=csv,noheader,nounits | tr -d ' ')
  C=""
  for c in $CORES; do
    f=$(cat /sys/devices/system/cpu/cpu$c/cpufreq/scaling_cur_freq 2>/dev/null)
    C="$C,$((f/1000))"
  done
  echo "$TS,$1,$G$C,$(( $(cat /sys/class/thermal/thermal_zone4/temp)/1000 )),$(( $(cat /sys/class/thermal/thermal_zone2/temp)/1000 ))" >> "$OUT"
}

echo "== idle 60 s $(date +%H:%M:%S) =="
for ((i=0;i<60;i++)); do row idle; sleep 1; done

echo "== vkcube 20 s $(date +%H:%M:%S) =="
export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.json
vkcube --present_mode 0 --width 1600 --height 900 > /dev/null 2>&1 &
G=$!
for ((i=0;i<20;i++)); do
  row load
  GT=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits | tr -d ' ')
  CT=$(( $(cat /sys/class/thermal/thermal_zone4/temp)/1000 ))
  [ -n "$GT" ] && [ "$GT" -ge 80 ] && { echo "!! GPU $GT C"; break; }
  [ "$CT" -ge 90 ] && { echo "!! CPU $CT C"; break; }
  sleep 1
done
kill $G 2>/dev/null; wait $G 2>/dev/null
echo "== done $(date +%H:%M:%S) rows=$(($(wc -l < $OUT)-1)) =="
nvidia-smi -q -d POWER,PERFORMANCE > nvsmi_power_final.txt 2>&1
