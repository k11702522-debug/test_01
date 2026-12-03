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


srv = socketserver.TCPServer(("127.0.0.1", 8905), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

for p in os.listdir("/proc"):
    if not p.isdigit():
        continue
    try:
        cmd = open(f"/proc/{p}/cmdline", "rb").read().replace(b"\0", b" ").decode("utf-8", "replace")
    except OSError:
        continue
    if "/usr/lib/firefox/firefox" in cmd or "fftest" in cmd:
        try:
            os.kill(int(p), signal.SIGTERM)
        except OSError:
            pass
time.sleep(2)

prof = "/tmp/fftest3"
shutil.rmtree(prof, ignore_errors=True)
os.makedirs(prof)
open(f"{prof}/user.js", "w").write(
    'user_pref("media.ffmpeg.vaapi.enabled", true);\n'
    'user_pref("media.hardware-video-decoding.enabled", true);\n'
    'user_pref("media.autoplay.default", 0);\n'
    'user_pref("media.autoplay.blocking_policy", 0);\n'
)
subprocess.Popen(["firefox", "-no-remote", "-profile", prof, "-width", "480", "-height", "320",
                  "http://127.0.0.1:8905/play.html"],
                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
time.sleep(26)

rows = []
for p in os.listdir("/proc"):
    if not p.isdigit():
        continue
    try:
        cmd = open(f"/proc/{p}/cmdline", "rb").read().replace(b"\0", b" ").decode("utf-8", "replace")
        mp = open(f"/proc/{p}/maps").read()
    except OSError:
        continue
    if "firefox" not in cmd:
        continue
    kind = "browser"
    for k in ("Isolated Web Co", "RDD Process", "Socket Process", "GPU Process", "Utility", "Web Content"):
        if k in cmd:
            kind = k
    rows.append((int(p), kind, mp.count("iHD_drv_video"), mp.count("libva.so"), mp.count("libavcodec")))
for r in rows:
    print(f"pid {r[0]:>6} {r[1]:<16} iHD={r[2]} libva={r[3]} libavcodec={r[4]}")
print("iHD суммарно:", sum(r[2] for r in rows), "процессов:", len(rows))
for p in os.listdir("/proc"):
    if not p.isdigit():
        continue
    try:
        cmd = open(f"/proc/{p}/cmdline", "rb").read().replace(b"\0", b" ").decode("utf-8", "replace")
    except OSError:
        continue
    if "firefox" in cmd:
        try:
            os.kill(int(p), signal.SIGTERM)
        except OSError:
            pass
print("DONE")
