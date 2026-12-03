#!/bin/bash
# 1 Hz NVIDIA sampler. usage: ./s.sh N OUT.csv [label]
N=${1:-90}
OUT=${2:-/home/konstantin/Hermes_Workspace/gpu.csv}
LABEL=${3:-idle}
echo "ts,label,enforced_limit_W,draw_avg_W,draw_inst_W,pstate,gpu_clk_MHz,mem_clk_MHz,temp_C,util_gpu_pct,util_mem_pct,swpcap_us,swtslow_us,cpu_avg_MHz,cpu_temp_C" > "$OUT"
for ((i=0; i<N; i++)); do
  TS=$(date +%H:%M:%S.%3N)
  LINE=$(nvidia-smi --query-gpu=enforced.power.limit,power.draw.average,power.draw.instant,pstate,clocks.gr,clocks.mem,temperature.gpu,utilization.gpu,utilization.memory,clocks_event_reasons_counters.sw_power_cap,clocks_event_reasons_counters.sw_thermal_slowdown --format=csv,noheader,nounits 2>&1 | tr -d ' ')
  CF=$(awk '{s+=$1; n++} END{printf "%d", s/n}' /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq)
  CT=$(cat /sys/class/thermal/thermal_zone4/temp)
  echo "$TS,$LABEL,$LINE,$((CF/1000)),$((CT/1000))" >> "$OUT"
  sleep 1
done
echo "DONE rows=$(($(wc -l < "$OUT")-1)) $OUT"
