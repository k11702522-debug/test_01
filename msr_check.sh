#!/bin/bash
# READ-ONLY проверка MSR. Ничего не записывает. Запускать: sudo bash msr_check.sh
set -u
OUT=/home/konstantin/Hermes_Workspace/msr_dump.txt
[ "$(id -u)" -ne 0 ] && { echo "Нужен root: sudo bash $0"; exit 1; }

{
  echo "=== MSR probe $(date --iso-8601=seconds) ==="
  echo "--- kernel: $(uname -r)"
  echo
  python3 - <<'PY'
import os
msrs = {
 0x774: "HWP_REQUEST",
 0x771: "HWP_CAPABILITIES",
 0x610: "PKG_POWER_LIMIT",
 0x19C: "IA32_THERM_STATUS",
 0x1B1: "PKG_THERM_STATUS",
 0x1A2: "MISC_PWR_MGMT",
 0x770: "PM_ENABLE",
 0x1FC: "POWER_CTL",
 0x606: "RAPL_POWER_LIMIT",
 0x64F: "CORE_PERF_LIMIT_REASONS",
 0x6B1: "PKG_PERF_LIMIT_REASONS",
}
for cpu in (0, 8):
    for a, n in msrs.items():
        p = f"/dev/cpu/{cpu}/msr"
        try:
            fd = os.open(p, os.O_RDONLY)
        except OSError as e:
            print(f"cpu{cpu}: cannot open {p}: {e}")
            break
        try:
            v = int.from_bytes(os.pread(fd, 8, a), "little")
            print(f"cpu{cpu}  0x{a:03X}  {n:22s} = 0x{v:016x}")
        except OSError as e:
            print(f"cpu{cpu}  0x{a:03X}  {n:22s} = ERR {e.strerror}")
        finally:
            os.close(fd)
    print()
PY
  echo
  echo "=== turbostat под нагрузкой (8 busy-threads, 6 секунд) ==="
  for i in 1 2 3 4 5 6 7 8; do (timeout 9 bash -c 'while :; do :; done' &) ; done
  sleep 1
  turbostat --quiet --show CPU,Busy%,Bzy_MHz,PkgTmp,PkgWatt --interval 1 --num_iterations 6 2>&1
  echo
  echo "=== то же без нагрузки ==="
  turbostat --quiet --show CPU,Busy%,Bzy_MHz,PkgTmp,PkgWatt --interval 1 --num_iterations 3 2>&1
} > "$OUT" 2>&1

chown konstantin:konstantin "$OUT"
echo "Готово. Результат: $OUT"
echo "Покажите его агенту (он прочитает файл сам)."
