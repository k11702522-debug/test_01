#!/bin/bash
# probe 2: Vulkan load on the dGPU (vkcube, immediate/mailbox present) + NVIDIA sampling
cd /home/konstantin/Hermes_Workspace || exit 1
export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.json
export __NV_PRIME_RENDER_OFFLOAD=1
export __GLX_VENDOR_LIBRARY_NAME=nvidia
N=${1:-20}
echo "probe2 start $(date +%H:%M:%S.%3N)"
vkcube --present_mode 1 --width 1600 --height 900 > vkcube_out.txt 2>&1 &
G=$!
for ((i=0;i<N;i++)); do
  echo "$(date +%H:%M:%S.%3N) $(nvidia-smi --query-gpu=enforced.power.limit,power.draw.average,pstate,clocks.gr,clocks.mem,temperature.gpu,utilization.gpu --format=csv,noheader,nounits | tr -d ' ')"
  sleep 1
done
kill $G 2>/dev/null
wait $G 2>/dev/null
echo "probe2 end $(date +%H:%M:%S.%3N)"
echo "--- vkcube output ---"; head -20 vkcube_out.txt
echo "--- still running? ---"; pgrep -x vkcube || echo none
