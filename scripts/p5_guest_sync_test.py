#!/usr/bin/env python3
"""Guest-side synchronized CPU & RAM monitor during 4-stage workload sequence."""
import csv
import datetime
import statistics
import subprocess
import sys
import threading
import time


def read_cpu_ticks():
    with open("/proc/stat", "r", encoding="utf-8") as f:
        parts = [int(x) for x in f.readline().split()[1:]]
    idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
    total = sum(parts)
    return idle, total


def read_mem_mb():
    info = {}
    with open("/proc/meminfo", "r", encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if len(p) >= 2:
                info[p[0].rstrip(":")] = int(p[1]) / 1024.0
    total = info.get("MemTotal", 0.0)
    avail = info.get("MemAvailable", 0.0)
    free = info.get("MemFree", 0.0)
    cached = info.get("Cached", 0.0) + info.get("Buffers", 0.0) + info.get("SReclaimable", 0.0)
    used = total - avail
    swap_used = info.get("SwapTotal", 0.0) - info.get("SwapFree", 0.0)
    return round(total, 1), round(used, 1), round(cached, 1), round(avail, 1), round(swap_used, 1)


def main():
    out_csv = sys.argv[1] if len(sys.argv) > 1 else "data/phase5_guest_monitor.csv"
    state = {"phase": "idle_before", "running": True}
    rows = []
    t_start = time.perf_counter()

    def sampler():
        idle0, tot0 = read_cpu_ticks()
        while state["running"]:
            time.sleep(0.5)
            idle1, tot1 = read_cpu_ticks()
            dt = tot1 - tot0
            di = idle1 - idle0
            cpu_pct = round(100.0 * (dt - di) / dt, 1) if dt > 0 else 0.0
            idle0, tot0 = idle1, tot1
            total_mb, used_mb, cache_mb, avail_mb, swap_mb = read_mem_mb()
            rows.append({
                "timestamp": datetime.datetime.now().isoformat(timespec="milliseconds"),
                "elapsed_sec": round(time.perf_counter() - t_start, 2),
                "phase": state["phase"],
                "guest_cpu_pct": cpu_pct,
                "guest_ram_total_mb": total_mb,
                "guest_ram_used_mb": used_mb,
                "guest_ram_cache_mb": cache_mb,
                "guest_ram_avail_mb": avail_mb,
                "guest_swap_used_mb": swap_mb,
            })

    th = threading.Thread(target=sampler, daemon=True)
    th.start()

    print("[GUEST] Stage 1/4: idle_before (8s)...", flush=True)
    time.sleep(8)

    state["phase"] = "cpu_active"
    print("[GUEST] Stage 2/4: cpu_active (4x cpu_workload 2 1500)...", flush=True)
    for _ in range(4):
        subprocess.run(["./src/cpu_workload", "2", "1500"], check=True, stdout=subprocess.DEVNULL)

    state["phase"] = "mem_active"
    print("[GUEST] Stage 3/4: mem_active (mem_workload 512 seq 60)...", flush=True)
    subprocess.run(["./src/mem_workload", "512", "seq", "60"], check=True, stdout=subprocess.DEVNULL)

    state["phase"] = "idle_after"
    print("[GUEST] Stage 4/4: idle_after (10s)...", flush=True)
    time.sleep(10)

    state["running"] = False
    th.join()

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"\n[GUEST] Saved {len(rows)} samples to {out_csv}")
    for ph in ["idle_before", "cpu_active", "mem_active", "idle_after"]:
        sub = [r for r in rows if r["phase"] == ph]
        if sub:
            c_avg = statistics.mean(r["guest_cpu_pct"] for r in sub)
            c_max = max(r["guest_cpu_pct"] for r in sub)
            u_avg = statistics.mean(r["guest_ram_used_mb"] for r in sub)
            u_max = max(r["guest_ram_used_mb"] for r in sub)
            print(f"  {ph:12s}: n={len(sub):2d} | GuestCPU avg={c_avg:5.1f}% max={c_max:5.1f}% | GuestRAM_Used avg={u_avg:6.1f}MB max={u_max:6.1f}MB")


if __name__ == "__main__":
    main()
