#!/bin/bash
# Stage C: idle GPU observation, 1 Hz, N seconds
N=${1:-90}
OUT=${2:-/home/konstantin/Hermes_Workspace/gpu_idle.csv}
echo "ts,power_draw_W,power_limit_W,default_limit_W,max_limit_W,pstate,gpu_clk_MHz,mem_clk_MHz,temp_C,util_gpu_pct,util_mem_pct,sw_pcap_us,sw_tslow_us" > "$OUT"
for ((i=0; i<N; i++)); do
  TS=$(date +%H:%M:%S.%3N)
  LINE=$(nvidia-smi --query-gpu=power.draw,power.limit,power.default_limit,power.max_limit,pstate,clocks.gr,clocks.mem,temperature.gpu,utilization.gpu,utilization.memory,clocks_event_reasons_counters.sw_power_cap,clocks_event_reasons_counters.sw_thermal_slowdown --format=csv,noheader,nounits 2>&1 | tr -d ' ')
  echo "$TS,$LINE" >> "$OUT"
  sleep 1
done
echo "DONE rows=$(wc -l < "$OUT")"
