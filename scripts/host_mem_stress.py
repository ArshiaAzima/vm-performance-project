#!/usr/bin/env python3
"""Controlled host Memory & LLC bandwidth contention generator (safe for 8GB RAM host)."""
import multiprocessing
import sys
import time


def stream_mem(size_mb, end_t):
    n = size_mb * 1024 * 1024
    src = bytearray(b"A") * n
    dst = bytearray(n)
    while time.time() < end_t:
        dst[:] = src
        src[:] = dst


if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    buf_mb = int(sys.argv[2]) if len(sys.argv) > 2 else 32
    dur = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    end_t = time.time() + dur
    procs = [multiprocessing.Process(target=stream_mem, args=(buf_mb, end_t)) for _ in range(workers)]
    for p in procs:
        p.start()
    print(f"[HOST MEM STRESS] Active: {workers} workers x {buf_mb*2} MB for {dur} sec (Ctrl+C to stop)", flush=True)
    try:
        for p in procs:
            p.join()
    except KeyboardInterrupt:
        for p in procs:
            p.terminate()
    print("[HOST MEM STRESS] Stopped cleanly.")
