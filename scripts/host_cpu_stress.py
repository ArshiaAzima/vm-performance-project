#!/usr/bin/env python3
"""Controlled host CPU contention generator (run on Windows/Host during Phase 4)."""
import multiprocessing
import sys
import time


def burn(end_t):
    x = 1.0001
    while time.time() < end_t:
        for _ in range(10000):
            x = x * 1.000001 + 0.0001
        if x > 100000.0:
            x = 1.0001


if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    dur = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    end_t = time.time() + dur
    procs = [multiprocessing.Process(target=burn, args=(end_t,)) for _ in range(workers)]
    for p in procs:
        p.start()
    print(f"[HOST CPU STRESS] Active: {workers} workers for {dur} sec (Ctrl+C to stop)", flush=True)
    try:
        for p in procs:
            p.join()
    except KeyboardInterrupt:
        for p in procs:
            p.terminate()
    print("[HOST CPU STRESS] Stopped cleanly.")
