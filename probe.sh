#!/bin/bash
# probe: does GL load push the dGPU out of P8 when vsync is disabled?
cd /home/konstantin/Hermes_Workspace || exit 1
export __NV_PRIME_RENDER_OFFLOAD=1
export __GLX_VENDOR_LIBRARY_NAME=nvidia
export __GL_SYNC_TO_VBLANK=0
export vblank_mode=0
echo "probe start $(date +%H:%M:%S.%3N)"
glxgears -geometry 1600x900 > probe_fps.txt 2>&1 &
G=$!
for ((i=0;i<15;i++)); do
  echo "$(date +%H:%M:%S.%3N) $(nvidia-smi --query-gpu=enforced.power.limit,power.draw.average,pstate,clocks.gr,clocks.mem,temperature.gpu,utilization.gpu --format=csv,noheader,nounits | tr -d ' ')"
  sleep 1
done
kill $G 2>/dev/null
echo "probe end $(date +%H:%M:%S.%3N)"
head -5 probe_fps.txt
