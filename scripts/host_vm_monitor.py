import csv
import datetime
import sys
import time
import psutil


def find_vm_procs():
    procs = []
    for p in psutil.process_iter(["pid", "name"]):
        try:
            name = (p.info["name"] or "").lower()
            if name == "virtualboxvm.exe":
                procs.append(p)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return procs


def main():
    duration = int(sys.argv[1]) if len(sys.argv) > 1 else 45
    out_csv = sys.argv[2] if len(sys.argv) > 2 else "phase5_host_monitor.csv"
    interval = 0.5
    logical_cpus = psutil.cpu_count(logical=True) or 1

    vm_procs = find_vm_procs()
    if not vm_procs:
        print("ERROR: VirtualBoxVM.exe not found! Make sure the Ubuntu VM is running.")
        sys.exit(1)

    print(f"[HOST MONITOR] Tracking {len(vm_procs)} VirtualBoxVM.exe process(es) for {duration}s -> {out_csv}", flush=True)
    # Prime CPU counters
    psutil.cpu_percent(interval=None)
    for p in vm_procs:
        try:
            p.cpu_percent(interval=None)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    rows = []
    t_start = time.perf_counter()
    try:
        while (time.perf_counter() - t_start) < duration:
            time.sleep(interval)
            elapsed = round(time.perf_counter() - t_start, 2)
            host_cpu = psutil.cpu_percent(interval=None)
            vm_mem = psutil.virtual_memory()

            vm_cpu_raw = 0.0
            vm_rss_mb = 0.0
            vm_priv_mb = 0.0
            for p in vm_procs:
                try:
                    vm_cpu_raw += p.cpu_percent(interval=None)
                    mi = p.memory_info()
                    vm_rss_mb += mi.rss / (1024 * 1024)
                    vm_priv_mb += getattr(mi, "private", mi.rss) / (1024 * 1024)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            vm_cpu_host_scale = vm_cpu_raw / logical_cpus
            row = {
                "timestamp": datetime.datetime.now().isoformat(timespec="milliseconds"),
                "elapsed_sec": elapsed,
                "host_total_cpu_pct": round(host_cpu, 1),
                "host_ram_used_mb": round((vm_mem.total - vm_mem.available) / (1024 * 1024), 1),
                "vm_proc_cpu_raw_pct": round(vm_cpu_raw, 1),
                "vm_proc_cpu_host_scale_pct": round(vm_cpu_host_scale, 1),
                "vm_proc_rss_mb": round(vm_rss_mb, 1),
                "vm_proc_private_mb": round(vm_priv_mb, 1),
            }
            rows.append(row)
            if int(elapsed * 2) % 4 == 0:
                print(
                    f"  t={elapsed:5.1f}s | HostCPU={row['host_total_cpu_pct']:5.1f}% | "
                    f"VBoxCPU(raw/host)={row['vm_proc_cpu_raw_pct']:5.1f}%/{row['vm_proc_cpu_host_scale_pct']:4.1f}% | "
                    f"VBoxRAM(RSS/Priv)={row['vm_proc_rss_mb']:6.1f}/{row['vm_proc_private_mb']:6.1f} MB",
                    flush=True,
                )
    except KeyboardInterrupt:
        print("\n[HOST MONITOR] Stopped early by user.")

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"[HOST MONITOR] Saved {len(rows)} samples to {out_csv}")


if __name__ == "__main__":
    main()