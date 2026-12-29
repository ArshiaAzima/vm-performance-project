#!/usr/bin/env python3
"""
Automated benchmark runner for VM Performance & Resource Isolation project.
Runs custom C++ CPU or Memory workloads N times, captures /usr/bin/time -v
and /proc/vmstat metrics, computes Mean +/- StdDev, and appends results to CSV.
"""

import argparse
import csv
import datetime
import os
import re
import statistics
import subprocess
import sys
import tempfile


def get_meminfo_mb():
    info = {}
    with open("/proc/meminfo", "r", encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2:
                key = parts[0].rstrip(":")
                info[key] = int(parts[1]) / 1024.0  # KB to MB
    mem_total = info.get("MemTotal", 0.0)
    mem_avail = info.get("MemAvailable", 0.0)
    swap_total = info.get("SwapTotal", 0.0)
    swap_free = info.get("SwapFree", 0.0)
    return round(mem_total, 1), round(mem_avail, 1), round(swap_total - swap_free, 1)



def get_proc_stat_cpu():
    """Read aggregate CPU ticks (user, nice, sys, idle, iowait, irq, softirq, steal) from /proc/stat."""
    with open("/proc/stat", "r", encoding="utf-8") as f:
        parts = f.readline().split()
    ticks = [int(x) for x in parts[1:9]]
    total = sum(ticks)
    iowait = ticks[4]
    steal = ticks[7]
    return total, iowait, steal

def get_vmstat_swap():
    pswpin, pswpout = 0, 0
    with open("/proc/vmstat", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("pswpin "):
                pswpin = int(line.split()[1])
            elif line.startswith("pswpout "):
                pswpout = int(line.split()[1])
    return pswpin, pswpout


def parse_elapsed_sec(val):
    parts = val.strip().split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60.0 + float(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600.0 + int(parts[1]) * 60.0 + float(parts[2])
    return float(val)


def parse_time_v(text):
    patterns = {
        "user_sec": r"User time \(seconds\):\s*([0-9.]+)",
        "sys_sec": r"System time \(seconds\):\s*([0-9.]+)",
        "cpu_pct": r"Percent of CPU this job got:\s*([0-9.?]+)%?",
        "wall_str": r"Elapsed \(wall clock\) time .*?:\s*([0-9:.]+)",
        "max_rss_kb": r"Maximum resident set size \(kbytes\):\s*([0-9]+)",
        "major_pf": r"Major \(requiring I/O\) page faults:\s*([0-9]+)",
        "minor_pf": r"Minor \(reclaiming a frame\) page faults:\s*([0-9]+)",
        "vol_ctx": r"Voluntary context switches:\s*([0-9]+)",
        "invol_ctx": r"Involuntary context switches:\s*([0-9]+)",
    }
    res = {}
    for key, pat in patterns.items():
        m = re.search(pat, text)
        res[key] = m.group(1) if m else "0"

    cpu_pct_val = 0.0 if res["cpu_pct"] == "?" else float(res["cpu_pct"])
    return {
        "wall_sec": round(parse_elapsed_sec(res["wall_str"]), 4),
        "user_sec": float(res["user_sec"]),
        "sys_sec": float(res["sys_sec"]),
        "cpu_pct": cpu_pct_val,
        "max_rss_mb": round(int(res["max_rss_kb"]) / 1024.0, 2),
        "major_pf": int(res["major_pf"]),
        "minor_pf": int(res["minor_pf"]),
        "vol_ctx": int(res["vol_ctx"]),
        "invol_ctx": int(res["invol_ctx"]),
    }


def parse_kv_output(stdout_text):
    kv = {}
    for token in stdout_text.strip().split():
        if "=" in token:
            k, v = token.split("=", 1)
            kv[k] = v
    return kv


def drop_caches():
    subprocess.run(
        ["sudo", "sh", "-c", "sync; echo 3 > /proc/sys/vm/drop_caches"],
        check=True,
    )


def summarize(values):
    mean_v = statistics.mean(values)
    std_v = statistics.stdev(values) if len(values) > 1 else 0.0
    return mean_v, std_v


def main():
    parser = argparse.ArgumentParser(description="VM Benchmark Automation Runner")
    parser.add_argument("mode", choices=["cpu", "mem"])
    parser.add_argument("--label", required=True, help="Experiment label")
    parser.add_argument("--runs", type=int, default=3, help="Number of repetitions")
    parser.add_argument("--csv", default="", help="Optional CSV output path")
    parser.add_argument("--drop-caches", action="store_true", help="Drop OS caches before each run")

    # CPU parameters
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--size", type=int, default=1200)

    # Memory parameters
    parser.add_argument("--size-mb", type=int, default=512)
    parser.add_argument("--pattern", choices=["seq", "strided"], default="seq")
    parser.add_argument("--passes", type=int, default=5)

    args = parser.parse_args()

    if args.mode == "cpu":
        cmd = ["./src/cpu_workload", str(args.threads), str(args.size)]
    else:
        cmd = ["./src/mem_workload", str(args.size_mb), args.pattern, str(args.passes)]

    if args.drop_caches:
        # Refresh sudo timestamp once before benchmark loop
        subprocess.run(["sudo", "-v"], check=True)

    vcpus = os.cpu_count() or 1
    rows = []

    print(f"=== Running [{args.mode.upper()}] label='{args.label}' | vCPUs={vcpus} | runs={args.runs} ===")
    print(f"Command: {' '.join(cmd)}")

    for run_idx in range(1, args.runs + 1):
        if args.drop_caches:
            drop_caches()
        else:
            os.sync()

        mem_total_mb, mem_avail_mb, swap_used_mb = get_meminfo_mb()
        sw_in_0, sw_out_0 = get_vmstat_swap()
        cpu_tot_0, cpu_iow_0, cpu_stl_0 = get_proc_stat_cpu()

        with tempfile.NamedTemporaryFile(mode="r+", delete=False) as tf:
            time_file = tf.name

        try:
            proc = subprocess.run(
                ["/usr/bin/time", "-v", "-o", time_file] + cmd,
                capture_output=True,
                text=True,
                check=True,
            )
            with open(time_file, "r", encoding="utf-8") as f:
                time_text = f.read()
        finally:
            if os.path.exists(time_file):
                os.remove(time_file)

        sw_in_1, sw_out_1 = get_vmstat_swap()
        cpu_tot_1, cpu_iow_1, cpu_stl_1 = get_proc_stat_cpu()
        d_tot = max(1, cpu_tot_1 - cpu_tot_0)
        iowait_pct = round(100.0 * (cpu_iow_1 - cpu_iow_0) / d_tot, 2)
        steal_pct = round(100.0 * (cpu_stl_1 - cpu_stl_0) / d_tot, 2)
        t_metrics = parse_time_v(time_text)
        kv = parse_kv_output(proc.stdout)

        row = {
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
            "label": args.label,
            "mode": args.mode,
            "vcpus": vcpus,
            "ram_total_mb": mem_total_mb,
            "ram_avail_before_mb": mem_avail_mb,
            "swap_used_before_mb": swap_used_mb,
            "run_idx": run_idx,
            "threads": args.threads if args.mode == "cpu" else 1,
            "matrix_size": args.size if args.mode == "cpu" else "",
            "mem_size_mb": args.size_mb if args.mode == "mem" else "",
            "pattern": args.pattern if args.mode == "mem" else "",
            "passes": args.passes if args.mode == "mem" else "",
            "workload_sec": float(kv.get("TIME_SEC", kv.get("TOTAL_SEC", "0"))),
            "init_sec": float(kv["INIT_SEC"]) if "INIT_SEC" in kv else "",
            "access_sec": float(kv["ACCESS_SEC"]) if "ACCESS_SEC" in kv else "",
            "ns_per_op": float(kv["NS_PER_OP"]) if "NS_PER_OP" in kv else "",
            "wall_sec": t_metrics["wall_sec"],
            "user_sec": t_metrics["user_sec"],
            "sys_sec": t_metrics["sys_sec"],
            "cpu_pct": t_metrics["cpu_pct"],
            "max_rss_mb": t_metrics["max_rss_mb"],
            "minor_pf": t_metrics["minor_pf"],
            "major_pf": t_metrics["major_pf"],
            "swap_in_pages": sw_in_1 - sw_in_0,
            "swap_out_pages": sw_out_1 - sw_out_0,
            "vol_ctx": t_metrics["vol_ctx"],
            "invol_ctx": t_metrics["invol_ctx"],
            "iowait_pct": iowait_pct,
            "steal_pct": steal_pct,
            "checksum": kv.get("CHECKSUM", ""),
        }
        rows.append(row)

        extra_info = ""
        if args.mode == "mem":
            extra_info = f" | ns/op={row['ns_per_op']:.2f} | swap_in={row['swap_in_pages']} swap_out={row['swap_out_pages']}"
        print(
            f"  Run {run_idx}/{args.runs}: "
            f"workload={row['workload_sec']:.4f}s | wall={row['wall_sec']:.2f}s | "
            f"CPU={row['cpu_pct']:.0f}% | MaxRSS={row['max_rss_mb']:.1f}MB | "
            f"PF(min/maj)={row['minor_pf']}/{row['major_pf']} | steal={row['steal_pct']:.1f}%{extra_info}"
        )

    # Print statistical summary
    wl_mean, wl_std = summarize([r["workload_sec"] for r in rows])
    cpu_mean, cpu_std = summarize([r["cpu_pct"] for r in rows])
    rss_mean, rss_std = summarize([r["max_rss_mb"] for r in rows])
    maj_mean, maj_std = summarize([r["major_pf"] for r in rows])

    print("--- Summary (Mean +/- StdDev) ---")
    print(f"  Workload Time : {wl_mean:.4f} +/- {wl_std:.4f} s")
    print(f"  CPU Util      : {cpu_mean:.1f} +/- {cpu_std:.1f} %")
    print(f"  Max RSS       : {rss_mean:.1f} +/- {rss_std:.1f} MB")
    print(f"  Major PF      : {maj_mean:.1f} +/- {maj_std:.1f}")
    stl_mean, stl_std = summarize([r["steal_pct"] for r in rows])
    print(f"  Steal Time    : {stl_mean:.2f} +/- {stl_std:.2f} %")
    if args.mode == "mem":
        ns_mean, ns_std = summarize([r["ns_per_op"] for r in rows])
        sw_in_mean, _ = summarize([r["swap_in_pages"] for r in rows])
        sw_out_mean, _ = summarize([r["swap_out_pages"] for r in rows])
        print(f"  Latency/Op    : {ns_mean:.2f} +/- {ns_std:.2f} ns")
        print(f"  Avg Swap Pages: in={sw_in_mean:.1f}, out={sw_out_mean:.1f}")

    # Append to CSV if requested
    if args.csv:
        csv_dir = os.path.dirname(args.csv)
        if csv_dir:
            os.makedirs(csv_dir, exist_ok=True)
        file_exists = os.path.exists(args.csv) and os.path.getsize(args.csv) > 0
        fieldnames = list(rows[0].keys())
        with open(args.csv, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            writer.writerows(rows)
        print(f"Saved {len(rows)} row(s) to {args.csv}")


if __name__ == "__main__":
    main()
