#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Параллельная загрузка большого файла с резюмированием по чанкам.
Пишет напрямую в файл через pwrite, поэтому перезапуск продолжает с места.

Использование: dl_chunked.py <url> <dest> <size_bytes> [workers]
"""
import os
import sys
import threading
import time
import urllib.request

URL = sys.argv[1]
DST = sys.argv[2]
SIZE = int(sys.argv[3])
WORKERS = int(sys.argv[4]) if len(sys.argv) > 4 else 8
CHUNK = 4 * 1024 * 1024
STATEDIR = DST + ".parts"

os.makedirs(STATEDIR, exist_ok=True)
if not os.path.exists(DST):
    with open(DST, "wb") as f:
        f.truncate(SIZE)

lock = threading.Lock()
done_bytes = [0]
failed = []


def chunk_done(idx):
    return os.path.exists(os.path.join(STATEDIR, f"{idx:05d}.done"))


def fetch(idx, off, length):
    for attempt in range(12):
        try:
            req = urllib.request.Request(
                URL,
                headers={
                    "Range": f"bytes={off}-{off + length - 1}",
                    "User-Agent": "Mozilla/5.0 (dl-chunked)",
                },
            )
            with urllib.request.urlopen(req, timeout=240) as resp:
                data = resp.read()
            if len(data) != length:
                raise IOError(f"short read {len(data)} != {length}")
            fd = os.open(DST, os.O_WRONLY)
            try:
                os.pwrite(fd, data, off)
            finally:
                os.close(fd)
            open(os.path.join(STATEDIR, f"{idx:05d}.done"), "w").close()
            with lock:
                done_bytes[0] += length
            return
        except Exception as exc:  # noqa: BLE001
            wait = min(30, 2 ** attempt)
            print(f"  chunk {idx} attempt {attempt + 1} failed: {exc!r}; sleep {wait}s", flush=True)
            time.sleep(wait)
    with lock:
        failed.append(idx)


tasks = []
off = 0
idx = 0
while off < SIZE:
    ln = min(CHUNK, SIZE - off)
    if not chunk_done(idx):
        tasks.append((idx, off, ln))
    else:
        done_bytes[0] += ln
    off += ln
    idx += 1

total_chunks = idx
print(f"файл: {SIZE:,} байт, чанков: {total_chunks}, осталось: {len(tasks)}, потоков: {WORKERS}", flush=True)
start = time.time()
start_bytes = done_bytes[0]

queue = list(tasks)
qlock = threading.Lock()


def worker():
    while True:
        with qlock:
            if not queue:
                return
            i, o, l = queue.pop(0)
        fetch(i, o, l)


threads = [threading.Thread(target=worker, daemon=True) for _ in range(WORKERS)]
for t in threads:
    t.start()

while any(t.is_alive() for t in threads):
    time.sleep(15)
    with lock:
        cur = done_bytes[0]
    sp = (cur - start_bytes) / max(1e-9, time.time() - start) / 2**20
    print(f"  {cur / 2**30:6.2f} / {SIZE / 2**30:.2f} GiB  ({100 * cur / SIZE:5.1f}%)  {sp:5.2f} MiB/s", flush=True)

for t in threads:
    t.join()

with lock:
    cur = done_bytes[0]
if failed or cur < SIZE:
    print(f"НЕ ЗАВЕРШЕНО: {cur:,} из {SIZE:,}, неудачных чанков: {len(failed)}", flush=True)
    sys.exit(1)
print(f"ГОТОВО: {cur:,} байт за {(time.time() - start) / 60:.1f} мин", flush=True)
