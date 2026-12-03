import os, re, shutil, signal, subprocess, time

SCRATCH = "/home/konstantin/.hermes/cache/scratch"
VIDEO = f"file://{SCRATCH}/va_test.mp4"


def pids_matching(substr):
    out = []
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            with open(f"/proc/{p}/cmdline", "rb") as f:
                cmd = f.read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if substr in cmd:
            out.append((int(p), cmd))
    return out


def maps(pid):
    try:
        with open(f"/proc/{pid}/maps") as f:
            return f.read()
    except OSError:
        return ""


def run_case(name, feat):
    prof = f"/tmp/chva_{name}"
    shutil.rmtree(prof, ignore_errors=True)
    args = ["/opt/google/chrome/chrome", f"--user-data-dir={prof}", "--no-first-run",
            "--no-default-browser-check", "--autoplay-policy=no-user-gesture-required",
            "--window-position=-4000,-4000", "--window-size=800,600"]
    if feat:
        args.append(feat)
    args.append(VIDEO)
    log = open(f"/tmp/ch_{name}.log", "w")
    proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            start_new_session=True)
    time.sleep(15)
    gp = renderer = None
    for pid, cmd in pids_matching(f"--user-data-dir={prof}"):
        if "type=gpu-process" in cmd and gp is None:
            gp = pid
        if "type=renderer" in cmd and renderer is None:
            renderer = pid
    gm = maps(gp) if gp else ""
    rm = maps(renderer) if renderer else ""
    print(f"[{name}] gpu={gp} renderer={renderer}")
    print(f"   iHD_drv_video.so mapped: {gm.count('iHD_drv_video')}")
    print(f"   libva.so mapped:         {gm.count('libva.so')}")
    print(f"   libvpx/dav1d in renderer:{rm.count('libvpx') + rm.count('dav1d')}")
    try:
        with open(f"/tmp/ch_{name}.log") as f:
            text = f.read()
    except OSError:
        text = ""
    hits = [l for l in text.splitlines() if re.search(r"vaapi|va_init|VA-API|hardware", l, re.I)][:4]
    for h in hits:
        print("   log:", h[:160])
    for pid, _ in pids_matching(f"--user-data-dir={prof}"):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    log.close()
    time.sleep(2)


run_case("control", "")
run_case("flags", "--enable-features=AcceleratedVideoDecodeLinuxGL,VaapiIgnoreDriverChecks")
print("DONE")
