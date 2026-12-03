#!/bin/bash
# Stage D: short GPU load test on the discrete GPU via PRIME offload.
# glmark2 is NOT installed (must not be installed), so use the already-present
# glxgears (mesa-utils) with vsync disabled. Hard caps: 30 s duration,
# GPU 80 C, CPU 90 C -> stop immediately.
cd /home/konstantin/Hermes_Workspace || exit 1
OUT=gpu_load.csv
echo "ts,label,enforced_limit_W,draw_avg_W,draw_inst_W,pstate,gpu_clk_MHz,mem_clk_MHz,temp_C,util_gpu_pct,util_mem_pct,swpcap_us,swtslow_us,cpu_avg_MHz,cpu_temp_C" > "$OUT"

sample() { # $1=label $2=count
  for ((i=0; i<$2; i++)); do
    TS=$(date +%H:%M:%S.%3N)
    LINE=$(nvidia-smi --query-gpu=enforced.power.limit,power.draw.average,power.draw.instant,pstate,clocks.gr,clocks.mem,temperature.gpu,utilization.gpu,utilization.memory,clocks_event_reasons_counters.sw_power_cap,clocks_event_reasons_counters.sw_thermal_slowdown --format=csv,noheader,nounits 2>&1 | tr -d ' ')
    CF=$(awk '{s+=$1; n++} END{printf "%d", s/n}' /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq)
    CT=$(cat /sys/class/thermal/thermal_zone4/temp)
    echo "$TS,$1,$LINE,$((CF/1000)),$((CT/1000))" >> "$OUT"
    sleep 1
  done
}

echo "== load start $(date +%H:%M:%S.%3N) =="
# 62 s of sampling: 30 s under load + ~32 s after
sample load 31 &
SAMP=$!

# GPU load: 30 s, offload to NVIDIA, vsync off
( __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia \
  vblank_mode=0 glxgears -geometry 1600x900 > glxgears_fps.txt 2>&1 ) &
LOAD=$!

# watchdog: stop at 30 s or on thermal limits
for ((t=0; t<35; t++)); do
  GT=$(nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits 2>/dev/null | tr -d ' ')
  CT=$(( $(cat /sys/class/thermal/thermal_zone4/temp) / 1000 ))
  if [ -n "$GT" ] && [ "$GT" -ge 80 ]; then echo "!! STOP: GPU ${GT}C >= 80C"; pkill -f glxgears; break; fi
  if [ "$CT" -ge 90 ]; then echo "!! STOP: CPU ${CT}C >= 90C"; pkill -f glxgears; break; fi
  if ! kill -0 $LOAD 2>/dev/null; then break; fi
  sleep 1
done
pkill -f glxgears 2>/dev/null
echo "== load stop $(date +%H:%M:%S.%3N) =="
wait $LOAD 2>/dev/null
# post-load sampling
sample post 32
wait $SAMP
echo "== done $(date +%H:%M:%S.%3N) rows=$(($(wc -l < "$OUT")-1)) =="
