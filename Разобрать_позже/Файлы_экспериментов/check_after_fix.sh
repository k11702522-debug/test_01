#!/bin/bash
# Проверка после ремонта: зажат ли CPU внешним PROCHOT.
# Запуск: sudo bash check_after_fix.sh   (чтение MSR + нагрузка 8 потоков, 8 секунд)
set -u
[ "$(id -u)" -ne 0 ] && { echo "Нужен root: sudo bash $0"; exit 1; }

python3 - <<'PY'
import os, subprocess, time

def rd(cpu, addr):
    fd = os.open(f"/dev/cpu/{cpu}/msr", os.O_RDONLY)
    try:
        return int.from_bytes(os.pread(fd, 8, addr), "little")
    finally:
        os.close(fd)

def temp():
    try:
        d = subprocess.run(["sensors"], capture_output=True, text=True).stdout
        for line in d.splitlines():
            if "Package id 0" in line:
                return line.split("+")[1].split("°")[0]
    except Exception:
        pass
    return "?"

print("Нагрузка 8 потоков, 8 секунд. Критерий: множитель > 20 и PROCHOT = 0.")
print(" sec | множитель cpu0 | множитель cpu8 | PROCHOT | T,°C")
procs = [subprocess.Popen(["timeout", "10", "bash", "-c", "while :; do :; done"]) for _ in range(8)]
time.sleep(1.2)
best = 0
for i in range(8):
    r0 = (rd(0, 0x198) & 0xffff) / 256.0
    r8 = (rd(8, 0x198) & 0xffff) / 256.0
    reasons = rd(0, 0x64F) & 0xffff
    prochot = "ДА " if reasons & 1 else "нет"
    best = max(best, r0, r8)
    print(f"{i+1:4d} | {r0:14.0f} | {r8:14.0f} | {prochot:7s} | {temp()}")
    time.sleep(1)
for p in procs:
    try: p.wait(timeout=2)
    except Exception: pass

print()
if best >= 20:
    print(f"ВЕРДИКТ: ИСПРАВЛЕНО — процессор уходит на {best:.0f}x (~{best*100:.0f} МГц). Ограничение снято.")
elif best > 8:
    print(f"ВЕРДИКТ: частично — максимум {best:.0f}x (~{best*100:.0f} МГц). Ограничение ещё действует.")
else:
    print(f"ВЕРДИКТ: ВСЁ ЕЩЁ ЗАЖАТО — максимум {best:.0f}x (~{best*100:.0f} МГц), внешний PROCHOT активен.")
PY
