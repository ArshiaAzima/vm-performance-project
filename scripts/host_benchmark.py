import argparse
import csv
import datetime
import os
import statistics
import subprocess
import time
import psutil


def parse_kv(text):
    out = {}
    for tok in text.strip().split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            out[k] = v
    return out


def summarize(vals):
    m = statistics.mean(vals)
    s = statistics.stdev(vals) if len(vals) > 1 else 0.0
    return m, s


def main():
    p = argparse.ArgumentParser(description="Native Windows Host Benchmark Runner")
    p.add_argument("mode", choices=["cpu", "mem"])
    p.add_argument("--label", required=True)
    p.add_argument("--runs", type=int, default=5)
    p.add_argument("--csv", required=True)
    p.add_argument("--threads", type=int, default=2)
    p.add_argument("--size", type=int, default=1500)
    p.add_argument("--size-mb", type=int, default=512)
    p.add_argument("--pattern", choices=["seq", "strided"], default="seq")
    p.add_argument("--passes", type=int, default=5)
    args = p.parse_args()

    if args.mode == "cpu":
        cmd = ["cpu_workload.exe", str(args.threads), str(args.size)]
    else:
        cmd = ["mem_workload.exe", str(args.size_mb), args.pattern, str(args.passes)]

    rows = []
    print(f"=== [HOST NATIVE {args.mode.upper()}] label='{args.label}' | runs={args.runs} ===")
    print(f"Command: {' '.join(cmd)}")

    for r in range(1, args.runs + 1):
        vm_before = psutil.virtual_memory()
        psutil.cpu_percent(interval=None)
        t0 = time.perf_counter()

        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        peak_rss = 0
        last_user = 0.0
        last_sys = 0.0
        cpu_samples = []

        try:
            p_info = psutil.Process(proc.pid)
        except psutil.NoSuchProcess:
            p_info = None

        while proc.poll() is None:
            if p_info is not None:
                try:
                    mi = p_info.memory_info()
                    rss = getattr(mi, "peak_wset", mi.rss)
                    if rss > peak_rss:
                        peak_rss = rss
                    ct = p_info.cpu_times()
                    last_user = ct.user
                    last_sys = ct.system
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    p_info = None
            cpu_samples.append(psutil.cpu_percent(interval=0.02))

        out, err = proc.communicate()
        wall_sec = time.perf_counter() - t0
        if proc.returncode != 0:
            raise RuntimeError(f"Command failed: {err}")

        kv = parse_kv(out)
        wl_sec = float(kv.get("TIME_SEC", kv.get("TOTAL_SEC", "0")))
        ns_op = float(kv["NS_PER_OP"]) if "NS_PER_OP" in kv else ""
        host_cpu_avg = round(statistics.mean(cpu_samples), 2) if cpu_samples else 0.0
        proc_cpu_pct = round(((last_user + last_sys) / wall_sec) * 100.0, 1) if wall_sec > 0 else 0.0
        max_rss_mb = round(peak_rss / (1024 * 1024), 2)

        row = {
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
            "env": "windows_host_native",
            "label": args.label,
            "mode": args.mode,
            "logical_cpus": psutil.cpu_count(logical=True),
            "ram_total_mb": round(vm_before.total / (1024 * 1024), 1),
            "ram_avail_before_mb": round(vm_before.available / (1024 * 1024), 1),
            "run_idx": r,
            "threads": args.threads if args.mode == "cpu" else 1,
            "matrix_size": args.size if args.mode == "cpu" else "",
            "mem_size_mb": args.size_mb if args.mode == "mem" else "",
            "pattern": args.pattern if args.mode == "mem" else "",
            "passes": args.passes if args.mode == "mem" else "",
            "workload_sec": wl_sec,
            "init_sec": float(kv["INIT_SEC"]) if "INIT_SEC" in kv else "",
            "access_sec": float(kv["ACCESS_SEC"]) if "ACCESS_SEC" in kv else "",
            "ns_per_op": ns_op,
            "wall_sec": round(wall_sec, 4),
            "user_sec": round(last_user, 4),
            "sys_sec": round(last_sys, 4),
            "proc_cpu_pct": proc_cpu_pct,
            "host_cpu_pct_avg": host_cpu_avg,
            "max_rss_mb": max_rss_mb,
            "checksum": kv.get("CHECKSUM", ""),
        }
        rows.append(row)
        extra = f" | ns/op={ns_op:.2f}" if ns_op != "" else ""
        print(
            f"  Run {r}/{args.runs}: workload={wl_sec:.4f}s | wall={wall_sec:.2f}s | "
            f"ProcCPU={proc_cpu_pct:.0f}% | HostCPU={host_cpu_avg:.1f}% | MaxRSS={max_rss_mb:.1f}MB{extra}"
        )

    wl_m, wl_s = summarize([x["workload_sec"] for x in rows])
    pcpu_m, pcpu_s = summarize([x["proc_cpu_pct"] for x in rows])
    hcpu_m, hcpu_s = summarize([x["host_cpu_pct_avg"] for x in rows])
    rss_m, rss_s = summarize([x["max_rss_mb"] for x in rows])

    print("--- Summary (Mean +/- StdDev) ---")
    print(f"  Workload Time : {wl_m:.4f} +/- {wl_s:.4f} s")
    print(f"  Proc CPU Util : {pcpu_m:.1f} +/- {pcpu_s:.1f} %")
    print(f"  Host CPU Util : {hcpu_m:.1f} +/- {hcpu_s:.1f} %")
    print(f"  Max RSS       : {rss_m:.1f} +/- {rss_s:.1f} MB")
    if args.mode == "mem":
        ns_m, ns_s = summarize([x["ns_per_op"] for x in rows])
        print(f"  Latency/Op    : {ns_m:.2f} +/- {ns_s:.2f} ns")

    csv_dir = os.path.dirname(args.csv)
    if csv_dir:
        os.makedirs(csv_dir, exist_ok=True)
    exists = os.path.exists(args.csv) and os.path.getsize(args.csv) > 0
    with open(args.csv, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        if not exists:
            w.writeheader()
        w.writerows(rows)
    print(f"Saved {len(rows)} row(s) to {args.csv}\n")


if __name__ == "__main__":
    main()