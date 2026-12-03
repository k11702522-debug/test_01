import http.server, os, re, shutil, signal, socketserver, subprocess, threading, time

S = "/home/konstantin/.hermes/cache/scratch"


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=S, **kw)

    def log_message(self, *a):
        pass


srv = socketserver.TCPServer(("127.0.0.1", 8901), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

prof = "/tmp/chv6"
shutil.rmtree(prof, ignore_errors=True)
args = ["/opt/google/chrome/chrome", f"--user-data-dir={prof}", "--no-first-run",
        "--no-default-browser-check", "--window-position=80,80", "--window-size=480,320",
        "--enable-features=AcceleratedVideoDecodeLinuxGL,VaapiIgnoreDriverChecks",
        "--use-gl=angle", "--use-angle=gl", "--ignore-gpu-blocklist",
        "--enable-logging=stderr", "--vmodule=*vaapi*=3,*vaapi_wrapper*=3",
        "http://127.0.0.1:8901/play.html"]
log = open("/tmp/ch6.log", "w")
subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                 start_new_session=True)
time.sleep(18)
pids = []
for p in os.listdir("/proc"):
    if p.isdigit():
        try:
            cmd = open(f"/proc/{p}/cmdline", "rb").read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if f"--user-data-dir={prof}" in cmd:
            pids.append(int(p))
log.close()
txt = open("/tmp/ch6.log", errors="replace").read()
lines = [l for l in txt.splitlines() if re.search(r"vaapi|va-?api|vaInitialize|VADisplay|VideoDecode|video decode|hw decoder|PlatformVideoDecoder", l, re.I)]
print(f"строк лога всего: {len(txt.splitlines())}, по теме VA-API: {len(lines)}")
seen = set()
for l in lines[:25]:
    key = re.sub(r"^\[[^\]]*\]", "", l)[:100]
    if key in seen:
        continue
    seen.add(key)
    print("  ", l[:190])
for pid in pids:
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        pass
print("DONE")
