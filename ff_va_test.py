import http.server, os, shutil, signal, socketserver, subprocess, threading, time

S = "/home/konstantin/.hermes/cache/scratch"
open(os.path.join(S, "play.html"), "w").write(
    "<html><body style='margin:0;background:#111'>"
    "<video id=v src=va_test.mp4 autoplay muted loop playsinline "
    "style='width:100%;height:100%'></video></body></html>")


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=S, **kw)

    def log_message(self, *a):
        pass


srv = socketserver.TCPServer(("127.0.0.1", 8903), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

prof = "/tmp/fftest"
shutil.rmtree(prof, ignore_errors=True)
os.makedirs(prof)
open(f"{prof}/user.js", "w").write(
    'user_pref("media.ffmpeg.vaapi.enabled", true);\n'
    'user_pref("media.hardware-video-decoding.enabled", true);\n'
    'user_pref("media.hardware-video-decoding.force-enabled", true);\n'
    'user_pref("media.autoplay.default", 0);\n'
)
subprocess.Popen(["firefox", "-no-remote", "-profile", prof, "-width", "480", "-height", "320",
                  "-foreground", "http://127.0.0.1:8903/play.html"],
                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
time.sleep(22)

hits = {}
pids = []
for p in os.listdir("/proc"):
    if not p.isdigit():
        continue
    try:
        cmd = open(f"/proc/{p}/cmdline", "rb").read().replace(b"\0", b" ").decode("utf-8", "replace")
        mp = open(f"/proc/{p}/maps").read()
    except OSError:
        continue
    if "fftest" not in cmd:
        continue
    pids.append(int(p))
    mt = mp.count("iHD_drv_video")
    if mt:
        hits[int(p)] = mt
    tag = [t for t in ("Isolated Web Content", "RDD Process", "Socket Process", "GPU Process", "Utility") if t in cmd]
    print(f"pid {p:>6} iHD={mt} libva={mp.count('libva.so')}  {tag}")
print("процессов firefox:", len(pids), "| iHD загружен в:", hits)
for pid in pids:
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        pass
print("DONE")
