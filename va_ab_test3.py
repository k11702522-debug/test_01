import os, re, shutil, signal, subprocess, time

SCRATCH = "/home/konstantin/.hermes/cache/scratch"
VIDEO = f"file://{SCRATCH}/va_test.mp4"
DEFEAT = ["--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
          "--disable-background-timer-throttling", "--disable-features=CalculateNativeWinOcclusion"]


def procs(substr):
    out = []
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            cmd = open(f"/proc/{p}/cmdline", "rb").read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if substr in cmd:
            out.append((int(p), cmd))
    return out


def cputime(pid):
    try:
        f = open(f"/proc/{pid}/stat").read().split()
        return (int(f[13]) + int(f[14])) / os.sysconf("SC_CLK_TCK")
    except (OSError, IndexError, ValueError):
        return 0.0


def maps(pid):
    try:
        return open(f"/proc/{pid}/maps").read()
    except OSError:
        return ""


def run(name, feat):
    prof = f"/tmp/chv3_{name}"
    shutil.rmtree(prof, ignore_errors=True)
    args = ["/opt/google/chrome/chrome", f"--user-data-dir={prof}", "--no-first-run",
            "--no-default-browser-check", "--autoplay-policy=no-user-gesture-required",
            "--window-position=-4000,-4000", "--window-size=800,600", *DEFEAT]
    if feat:
        args.append(feat)
    args.append(VIDEO)
    logf = f"/tmp/ch3_{name}.log"
    log = open(logf, "w")
    subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                     start_new_session=True)
    time.sleep(12)
    gp = rp = None
    for pid, cmd in procs(f"--user-data-dir={prof}"):
        if "type=gpu-process" in cmd and gp is None:
            gp = pid
        if "type=renderer" in cmd and rp is None:
            rp = pid
    c0, g0 = cputime(rp), cputime(gp)
    time.sleep(8)
    c1, g1 = cputime(rp), cputime(gp)
    gm, rm = maps(gp), maps(rp)
    print(f"[{name}] renderer CPU {(c1-c0)/8*100:.0f}% ядра   gpu-process CPU {(g1-g0)/8*100:.0f}% ядра")
    print(f"   iHD_drv_video mapped in gpu: {gm.count('iHD_drv_video')}   in renderer: {rm.count('iHD_drv_video')}")
    txt = open(logf, errors="replace").read() if os.path.exists(logf) else ""
    for h in [l for l in txt.splitlines() if re.search(r"vaapi|vaInitialize|InitializeDecoder|fallback", l, re.I)][:5]:
        print("   log:", h[:170])
    for pid, _ in procs(f"--user-data-dir={prof}"):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    log.close()
    time.sleep(2)


run("control", "")
run("flags", "--enable-features=AcceleratedVideoDecodeLinuxGL,VaapiIgnoreDriverChecks")
print("DONE")
