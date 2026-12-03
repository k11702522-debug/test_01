#!/bin/bash
# READ-ONLY проверка MSR, шаг 2. Запуск: sudo bash msr_check2.sh
set -u
OUT=/home/konstantin/Hermes_Workspace/msr_dump2.txt
[ "$(id -u)" -ne 0 ] && { echo "Нужен root: sudo bash $0"; exit 1; }

{
  echo "=== MSR probe #2 $(date --iso-8601=seconds) ==="
  python3 - <<'PY'
import os, time

def rd(cpu, addr, n=8):
    fd = os.open(f"/dev/cpu/{cpu}/msr", os.O_RDONLY)
    try:
        return int.from_bytes(os.pread(fd, n, addr), "little")
    finally:
        os.close(fd)

names = {
 0x198: "IA32_PERF_STATUS (current ratio)",
 0x199: "IA32_PERF_CTL",
 0x19A: "IA32_CLOCK_MODULATION",
 0x19B: "IA32_THERM_INTERRUPT",
 0x1A0: "IA32_MISC_ENABLE",
 0x1B0: "IA32_ENERGY_PERF_BIAS",
 0x1FC: "MSR_POWER_CTL",
 0x610: "PKG_POWER_LIMIT",
 0x606: "RAPL_POWER_LIMIT",
 0x774: "HWP_REQUEST",
 0x775: "HWP_REQUEST_PACKAGE",
 0x771: "HWP_CAPABILITIES",
 0x64F: "CORE_PERF_LIMIT_REASONS",
 0x6B1: "PKG_PERF_LIMIT_REASONS",
}

print("--- статический снимок (простой) ---")
for cpu in (0, 1, 8, 9):
    for a, n in names.items():
        try:
            v = rd(cpu, a)
            extra = ""
            if a == 0x198:
                extra = f"  ratio={(v & 0xffff) / 256.0:.2f}  -> ~{(v & 0xffff) / 256.0 * 100:.0f} MHz"
            if a == 0x19A:
                duty = v & 0xf
                extra = f"  duty_code={duty} ({100 - duty * 6.25:.2f}% duty)  modulation_enabled={(v >> 4) & 1}"
            if a == 0x775:
                extra = f"  min={v & 0xff} max={(v >> 8) & 0xff} desired={(v >> 16) & 0xff} epp={(v >> 24) & 0xff}"
            if a == 0x774:
                extra = f"  min={v & 0xff} max={(v >> 8) & 0xff} desired={(v >> 16) & 0xff} epp={(v >> 24) & 0xff}"
            print(f"cpu{cpu} 0x{a:03X} {n:32s} = 0x{v:016x}{extra}")
        except OSError as e:
            print(f"cpu{cpu} 0x{a:03X} {n:32s} = ERR {e.strerror}")
    print()

print("--- динамика под нагрузкой: ratio / modulation / hwp_max / limit_reasons, 1 Гц ---")
import subprocess
procs = [subprocess.Popen(["timeout", "10", "bash", "-c", "while :; do :; done"]) for _ in range(8)]
time.sleep(1.5)
for i in range(6):
    r0 = rd(0, 0x198); r8 = rd(8, 0x198)
    m0 = rd(0, 0x19A); m8 = rd(8, 0x19A)
    h0 = rd(0, 0x774); h8 = rd(8, 0x774)
    cr = rd(0, 0x64F); pk = rd(0, 0x6B1)
    print(f"t={i}s  cpu0 ratio={(r0 & 0xffff) / 256.0:7.2f} (~{(r0 & 0xffff) / 256.0 * 100:5.0f} MHz)  "
          f"cpu8 ratio={(r8 & 0xffff) / 256.0:7.2f}  "
          f"mod0=0x{m0 & 0x1f:02x} mod8=0x{m8 & 0x1f:02x}  "
          f"hwpmax0={(h0 >> 8) & 0xff} hwpmax8={(h8 >> 8) & 0xff}  "
          f"core_reasons=0x{cr & 0xffff:04x} pkg_reasons=0x{pk & 0xffff:04x}")
    time.sleep(1)
for p in procs:
    try: p.wait(timeout=2)
    except Exception: pass
PY
} > "$OUT" 2>&1

chown konstantin:konstantin "$OUT"
echo "Готово. Результат: $OUT"
