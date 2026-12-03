import http.server, os, shutil, signal, socketserver, subprocess, threading, time

SCRATCH = "/home/konstantin/.hermes/cache/scratch"
open(os.path.join(SCRATCH, "play.html"), "w").write(
    "<html><body style='margin:0;background:#111'>"
    "<video id=v src=va_test.mp4 autoplay muted loop playsinline "
    "style='width:100%;height:100%'></video></body></html>")


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=SCRATCH, **kw)

    def log_message(self, *a):
        pass


srv = socketserver.TCPServer(("127.0.0.1", 8899), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

COMBOS = {
    "A_gl": ["--enable-features=AcceleratedVideoDecodeLinuxGL,VaapiIgnoreDriverChecks",
             "--use-gl=angle", "--use-angle=gl"],
    "B_zc": ["--enable-features=AcceleratedVideoDecodeLinuxGL,AcceleratedVideoDecodeLinuxZeroCopyGL,VaapiIgnoreDriverChecks",
             "--use-gl=angle", "--use-angle=gl"],
}


def procs(substr):
    out = []
    for p in os.listdir("/proc"):
        if p.isdigit():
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
    except Exception:
        return 0.0


def dri_fds(pid):
    out = set()
    try:
        for fd in os.listdir(f"/proc/{pid}/fd"):
            try:
                tgt = os.readlink(f"/proc/{pid}/fd/{fd}")
            except OSError:
                continue
            if tgt.startswith("/dev/dri/") or "/dev/dri/" in tgt:
                out.add(tgt)
    except OSError:
        pass
    return sorted(out)


for name, feat in COMBOS.items():
    prof = f"/tmp/chv5_{name}"
    shutil.rmtree(prof, ignore_errors=True)
    args = ["/opt/google/chrome/chrome", f"--user-data-dir={prof}", "--no-first-run",
            "--no-default-browser-check", "--window-position=80,80", "--window-size=480,320",
            *feat, "http://127.0.0.1:8899/play.html"]
    log = open(f"/tmp/ch5_{name}.log", "w")
    subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                     start_new_session=True)
    time.sleep(11)
    gp = rp = None
    for pid, cmd in procs(f"--user-data-dir={prof}"):
        if "type=gpu-process" in cmd and gp is None:
            gp = pid
        if "type=renderer" in cmd and rp is None:
            rp = pid
    g0, r0 = cputime(gp), cputime(rp)
    time.sleep(8)
    g1, r1 = cputime(gp), cputime(rp)
    gm = open(f"/proc/{gp}/maps").read() if gp else ""
    print(f"[{name}] GPUproc CPU {(g1-g0)/8*100:.0f}%  renderer CPU {(r1-r0)/8*100:.0f}%")
    print(f"   iHD_drv_video mapped: {gm.count('iHD_drv_video')}  libva: {gm.count('libva.so')}")
    print(f"   /dev/dri fds в GPU-процессе: {dri_fds(gp) if gp else '-'}")
    for pid, _ in procs(f"--user-data-dir={prof}"):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    log.close()
    time.sleep(2)
print("DONE")
