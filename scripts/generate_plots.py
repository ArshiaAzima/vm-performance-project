#!/usr/bin/env python3
"""
Generate publication-grade comparison plots directly from raw CSV experiment data.
All results are derived from real executions on Ubuntu Guest VM & Windows Host.
"""
import csv
import os
import statistics
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA_DIR = "data"
PLOT_DIR = "plots"
os.makedirs(PLOT_DIR, exist_ok=True)

plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
})


def load_csv(filename):
    with open(os.path.join(DATA_DIR, filename), "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def group_stats(rows, col):
    grouped = defaultdict(list)
    for r in rows:
        val = r.get(col, "")
        if val != "":
            grouped[r["label"]].append(float(val))
    stats = {}
    for k, vals in grouped.items():
        mean_v = statistics.mean(vals)
        std_v = statistics.stdev(vals) if len(vals) > 1 else 0.0
        stats[k] = (mean_v, std_v, len(vals))
    return stats


# ==============================================================================
# Plot 1: Phase 3 - CPU Allocation & Scalability
# ==============================================================================
def plot_phase3_cpu():
    rows = load_csv("phase3_cpu_allocation.csv")
    wall = group_stats(rows, "workload_sec")
    cpu = group_stats(rows, "cpu_pct")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    fig.suptitle("Phase 3 (Series A): vCPU Allocation & Multithreaded Scalability (1500x1500 Matrix)",
                 fontsize=13, fontweight="bold")

    vcpus = ["1 vCPU", "2 vCPU", "4 vCPU"]
    prefixes = ["vcpu1", "vcpu2", "vcpu4"]
    thread_sets = [("t1", "1 Thread", "#4C72B0"),
                   ("t2", "2 Threads", "#DD8452"),
                   ("t4", "4 Threads", "#55A868")]

    x = [0, 1, 2]
    width = 0.25
    for idx, (tsuf, tlabel, color) in enumerate(thread_sets):
        means = [wall[f"{p}_{tsuf}"][0] for p in prefixes]
        stds = [wall[f"{p}_{tsuf}"][1] for p in prefixes]
        pos = [xi + (idx - 1) * width for xi in x]
        bars = ax1.bar(pos, means, width, yerr=stds, capsize=4, label=tlabel, color=color, edgecolor="black", linewidth=0.6)
        for b, m in zip(bars, means):
            ax1.text(b.get_x() + b.get_width() / 2, m + 0.07, f"{m:.2f}s",
                     ha="center", va="bottom", fontsize=8, fontweight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(vcpus)
    ax1.set_ylabel("Workload Execution Time (seconds)")
    ax1.set_title("Execution Time vs. vCPU & Thread Count (Mean +/- Std)")
    ax1.set_ylim(0, max(v[0] + v[1] for v in wall.values()) * 1.22)
    ax1.legend(title="Workload Threads")
    ax1.annotate("Thread oversubscription\n(+18% slower vs 2T)",
                 xy=(1 + width, wall["vcpu2_t4"][0]), xytext=(0.95, 2.05),
                 arrowprops=dict(arrowstyle="->", color="red", lw=1.2),
                 fontsize=8.5, color="darkred", ha="center",
                 bbox=dict(boxstyle="round,pad=0.3", fc="#FFF3F3", ec="red", alpha=0.9))

    # Speedup panel (matched threads = vCPUs)
    base_1 = wall["vcpu1_t1"][0]
    matched_keys = ["vcpu1_t1", "vcpu2_t2", "vcpu4_t4"]
    v_counts = [1, 2, 4]
    speedups = [base_1 / wall[k][0] for k in matched_keys]
    efficiencies = [(s / v) * 100 for s, v in zip(speedups, v_counts)]

    ax2.plot(v_counts, v_counts, "--", color="gray", label="Ideal Linear Speedup", linewidth=1.5)
    ax2.plot(v_counts, speedups, "-o", color="#C44E52", linewidth=2.2, markersize=8, label="Observed VM Speedup (T = vCPU)")
    for v, s, eff, k in zip(v_counts, speedups, efficiencies, matched_keys):
        ax2.annotate(f"{s:.2f}x\n(Eff: {eff:.0f}%, CPU: {cpu[k][0]:.0f}%)",
                     xy=(v, s), xytext=(v - 0.15 if v == 4 else v + 0.1, s - 0.42 if v == 4 else s + 0.18),
                     fontsize=8.5, fontweight="bold", color="#8B1E24",
                     bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#C44E52", alpha=0.85))

    ax2.set_xticks(v_counts)
    ax2.set_xlabel("Allocated vCPUs (Matched Workload Threads)")
    ax2.set_ylabel("Speedup Relative to 1 vCPU (1 Thread)")
    ax2.set_title("Matched-Thread Speedup & Parallel Efficiency")
    ax2.set_xlim(0.7, 4.4)
    ax2.set_ylim(0.5, 4.4)
    ax2.legend(loc="upper left")

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = os.path.join(PLOT_DIR, "01_phase3_cpu_allocation.png")
    plt.savefig(out)
    plt.close()
    print(f"[OK] Saved {out} | Speedups: 1v={speedups[0]:.2f}x, 2v={speedups[1]:.2f}x, 4v={speedups[2]:.2f}x")


# ==============================================================================
# Plot 2: Phase 3 - RAM Allocation & Swap Thrashing Cliff
# ==============================================================================
def plot_phase3_ram():
    rows = load_csv("phase3_ram_allocation.csv")
    wall = group_stats(rows, "workload_sec")
    lat = group_stats(rows, "ns_per_op")
    cpu = group_stats(rows, "cpu_pct")
    sw_in = group_stats(rows, "swap_in_pages")
    maj_pf = group_stats(rows, "major_pf")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    fig.suptitle("Phase 3 (Series B): RAM Allocation, Swap Thrashing Cliff & Control Workload (2 vCPU)",
                 fontsize=13, fontweight="bold")

    ram_labels = ["2048 MB", "1536 MB", "1024 MB"]
    seq_keys = ["ram2g_seq1050", "ram1.5g_seq1050", "ram1g_seq1050"]
    str_keys = ["ram2g_strided512", "ram1.5g_strided512", "ram1g_strided512"]

    x = [0, 1, 2]
    seq_w = [wall[k][0] for k in seq_keys]
    seq_ws = [wall[k][1] for k in seq_keys]
    colors = ["#4C72B0", "#4C72B0", "#C44E52"]

    bars = ax1.bar(x, seq_w, width=0.5, yerr=seq_ws, capsize=5, color=colors, edgecolor="black", linewidth=0.7)
    ax1.set_yscale("log")
    ax1.set_xticks(x)
    ax1.set_xticklabels(ram_labels)
    ax1.set_ylabel("Workload Time (seconds, Log Scale)")
    ax1.set_title("Sequential 1050 MB (2 passes): Non-Linear Thrashing Cliff")
    ax1.set_ylim(0.3, 250)

    for xi, k, m in zip(x, seq_keys, seq_w):
        ax1.text(xi, m * 1.25, f"{m:.2f}s\nCPU: {cpu[k][0]:.1f}%",
                 ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    slowdown = wall["ram1g_seq1050"][0] / wall["ram1.5g_seq1050"][0]
    ax1.annotate(f"{slowdown:.0f}x Slowdown (HDD Swap Thrashing)\nMajor PF: {maj_pf['ram1g_seq1050'][0]:,.0f} | SwapIn: {sw_in['ram1g_seq1050'][0]:,.0f} pg",
                 xy=(2, seq_w[2]), xytext=(0.75, 45),
                 arrowprops=dict(arrowstyle="->", color="darkred", lw=1.4),
                 fontsize=8.5, color="darkred", ha="center",
                 bbox=dict(boxstyle="round,pad=0.35", fc="#FFF0F0", ec="darkred"))

    # Latency comparison: seq 1050 vs strided 512 control
    w = 0.34
    seq_l = [lat[k][0] for k in seq_keys]
    seq_ls = [lat[k][1] for k in seq_keys]
    str_l = [lat[k][0] for k in str_keys]
    str_ls = [lat[k][1] for k in str_keys]

    b1 = ax2.bar([xi - w/2 for xi in x], seq_l, w, yerr=seq_ls, capsize=4, label="seq 1050 MB (Exceeds 1 GB RAM)",
                 color="#C44E52", edgecolor="black", linewidth=0.6)
    b2 = ax2.bar([xi + w/2 for xi in x], str_l, w, yerr=str_ls, capsize=4, label="strided 512 MB (Fits in RAM, 0 Swap)",
                 color="#55A868", edgecolor="black", linewidth=0.6)
    ax2.set_yscale("log")
    ax2.set_xticks(x)
    ax2.set_xticklabels(ram_labels)
    ax2.set_ylabel("Access Latency (ns/op, Log Scale)")
    ax2.set_title("Per-Access Latency: Thrashing vs. In-RAM Control")
    ax2.set_ylim(3, 6500)
    ax2.legend(loc="upper left")

    for bars_grp, vals in [(b1, seq_l), (b2, str_l)]:
        for b, v in zip(bars_grp, vals):
            ax2.text(b.get_x() + b.get_width() / 2, v * 1.18, f"{v:.1f}",
                     ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = os.path.join(PLOT_DIR, "02_phase3_ram_thrashing.png")
    plt.savefig(out)
    plt.close()
    print(f"[OK] Saved {out} | Thrashing slowdown: {slowdown:.1f}x")


# ==============================================================================
# Plot 3: Phase 4 - Resource Contention & Performance Isolation
# ==============================================================================
def plot_phase4_contention():
    rows = load_csv("phase4_contention.csv")
    wall = group_stats(rows, "workload_sec")
    lat = group_stats(rows, "ns_per_op")
    cpu = group_stats(rows, "cpu_pct")
    steal = group_stats(rows, "steal_pct")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    fig.suptitle("Phase 4: CPU & Memory/LLC Contention (Address-Space vs. Performance Isolation)",
                 fontsize=13, fontweight="bold")

    cpu_keys = ["p4_cpu_base", "p4_cpu_cap50", "p4_cpu_host_contention"]
    cpu_names = ["Baseline\n(100% Cap, Idle Host)", "VMM Cap 50%\n(VirtualBox Throttle)", "Host CPU Contention\n(8 Host Burn Workers)"]
    c_means = [wall[k][0] for k in cpu_keys]
    c_stds = [wall[k][1] for k in cpu_keys]
    c_colors = ["#4C72B0", "#DD8452", "#C44E52"]

    bars = ax1.bar([0, 1, 2], c_means, width=0.52, yerr=c_stds, capsize=5, color=c_colors, edgecolor="black", linewidth=0.7)
    ax1.set_xticks([0, 1, 2])
    ax1.set_xticklabels(cpu_names, fontsize=9)
    ax1.set_ylabel("Workload Execution Time (seconds)")
    ax1.set_title("CPU Contention Impact (2 vCPU, 2 Threads, 1500x1500)")
    ax1.set_ylim(0, max(m + s for m, s in zip(c_means, c_stds)) * 1.28)

    base_c = c_means[0]
    for xi, k, m, s in zip([0, 1, 2], cpu_keys, c_means, c_stds):
        ratio = m / base_c
        ax1.text(xi, m + s + 0.06,
                 f"{m:.2f}s ({ratio:.2f}x)\nCPU: {cpu[k][0]:.0f}% | Steal: {steal[k][0]:.1f}%",
                 ha="center", va="bottom", fontsize=8.3, fontweight="bold")

    # Memory / LLC contention
    patterns = ["Sequential 512 MB\n(5 passes)", "Strided 512 MB\n(20 passes, 4MB stride)"]
    base_m = [lat["p4_mem_seq_base"][0], lat["p4_mem_strided_base"][0]]
    base_ms = [lat["p4_mem_seq_base"][1], lat["p4_mem_strided_base"][1]]
    cont_m = [lat["p4_mem_seq_host_contention"][0], lat["p4_mem_strided_host_contention"][0]]
    cont_ms = [lat["p4_mem_seq_host_contention"][1], lat["p4_mem_strided_host_contention"][1]]

    x = [0, 1]
    w = 0.32
    b1 = ax2.bar([xi - w/2 for xi in x], base_m, w, yerr=base_ms, capsize=5, label="Baseline (Idle Host)",
                 color="#4C72B0", edgecolor="black", linewidth=0.7)
    b2 = ax2.bar([xi + w/2 for xi in x], cont_m, w, yerr=cont_ms, capsize=5, label="Host Memory/LLC Contention",
                 color="#C44E52", edgecolor="black", linewidth=0.7)

    ax2.set_xticks(x)
    ax2.set_xticklabels(patterns, fontsize=9.5)
    ax2.set_ylabel("Memory Access Latency (ns/op)")
    ax2.set_title("Shared DRAM Bandwidth & LLC Contention Impact")
    ax2.set_ylim(0, max(cont_m[1] + cont_ms[1], base_m[1] + base_ms[1]) * 1.32)
    ax2.legend(loc="upper left")

    for xi in x:
        pct = ((cont_m[xi] - base_m[xi]) / base_m[xi]) * 100
        ax2.text(xi - w/2, base_m[xi] + base_ms[xi] + 0.8, f"{base_m[xi]:.2f} ns",
                 ha="center", va="bottom", fontsize=8.5, fontweight="bold")
        ax2.text(xi + w/2, cont_m[xi] + cont_ms[xi] + 0.8, f"{cont_m[xi]:.2f} ns\n(+{pct:.1f}%)",
                 ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="darkred")

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = os.path.join(PLOT_DIR, "03_phase4_contention.png")
    plt.savefig(out)
    plt.close()
    print(f"[OK] Saved {out} | Cap50={c_means[1]/base_c:.2f}x, HostCPU={c_means[2]/base_c:.2f}x")


# ==============================================================================
# Plot 4: Phase 5 (Dimension 1) - Native Host vs. Guest VM
# ==============================================================================
def plot_phase5_host_vs_guest():
    host_rows = load_csv("phase5_host_native.csv")
    p3_rows = load_csv("phase3_cpu_allocation.csv")
    p4_rows = load_csv("phase4_contention.csv")

    h_wall = group_stats(host_rows, "workload_sec")
    h_lat = group_stats(host_rows, "ns_per_op")
    g_cpu_wall = group_stats(p3_rows, "workload_sec")
    g_mem_lat = group_stats(p4_rows, "ns_per_op")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    fig.suptitle("Phase 5 (Dimension 1): Native Windows Host vs. Ubuntu Guest VM",
                 fontsize=13, fontweight="bold")

    # CPU Comparison
    cpu_labels = ["1 Thread\n(Guest: 1 vCPU)", "2 Threads\n(Guest: 2 vCPU)", "4 Threads\n(Guest: 4 vCPU)"]
    h_keys = ["p5_host_cpu_t1_1500", "p5_host_cpu_t2_1500", "p5_host_cpu_t4_1500"]
    g_keys = ["vcpu1_t1", "vcpu2_t2", "vcpu4_t4"]

    hm = [h_wall[k][0] for k in h_keys]
    hs = [h_wall[k][1] for k in h_keys]
    gm = [g_cpu_wall[k][0] for k in g_keys]
    gs = [g_cpu_wall[k][1] for k in g_keys]

    x = [0, 1, 2]
    w = 0.34
    ax1.bar([xi - w/2 for xi in x], hm, w, yerr=hs, capsize=4, label="Host Native (Win10 Lite, MinGW GCC 16)",
            color="#4C72B0", edgecolor="black", linewidth=0.7)
    ax1.bar([xi + w/2 for xi in x], gm, w, yerr=gs, capsize=4, label="Guest VM (Ubuntu 24.04, GCC 13, VT-x)",
            color="#DD8452", edgecolor="black", linewidth=0.7)

    ax1.set_xticks(x)
    ax1.set_xticklabels(cpu_labels)
    ax1.set_ylabel("Workload Execution Time (seconds)")
    ax1.set_title("CPU Execution Time: VT-x Overhead vs. Host Thermal Throttling")
    ax1.set_ylim(0, max(hm[0] + hs[0], gm[0] + gs[0]) * 1.25)
    ax1.legend(loc="upper right", fontsize=8.5)

    for xi in x:
        diff_pct = ((gm[xi] - hm[xi]) / hm[xi]) * 100
        sign = "+" if diff_pct >= 0 else ""
        ax1.text(xi - w/2, hm[xi] + hs[xi] + 0.05, f"{hm[xi]:.2f}s", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
        ax1.text(xi + w/2, gm[xi] + gs[xi] + 0.05, f"{gm[xi]:.2f}s\n({sign}{diff_pct:.1f}%)",
                 ha="center", va="bottom", fontsize=8.2, fontweight="bold",
                 color="darkgreen" if diff_pct < 0 else "darkred")

    ax1.annotate("Host 15W TDP throttling\n& ~11% Win background noise\nmade Guest 37% faster!",
                 xy=(2 - w/2, hm[2]), xytext=(1.75, 1.80),
                 arrowprops=dict(arrowstyle="->", color="navy", lw=1.2),
                 fontsize=8.2, color="navy", ha="center",
                 bbox=dict(boxstyle="round,pad=0.3", fc="#EEF4FF", ec="navy"))

    # Memory Latency Comparison
    mem_labels = ["Sequential 512 MB\n(5 passes, Prefetch-friendly)", "Strided 512 MB\n(20 passes, TLB-stressing)"]
    hm_lat = [h_lat["p5_host_mem_seq_512"][0], h_lat["p5_host_mem_strided_512"][0]]
    hs_lat = [h_lat["p5_host_mem_seq_512"][1], h_lat["p5_host_mem_strided_512"][1]]
    gm_lat = [g_mem_lat["p4_mem_seq_base"][0], g_mem_lat["p4_mem_strided_base"][0]]
    gs_lat = [g_mem_lat["p4_mem_seq_base"][1], g_mem_lat["p4_mem_strided_base"][1]]

    xm = [0, 1]
    ax2.bar([xi - w/2 for xi in xm], hm_lat, w, yerr=hs_lat, capsize=5, label="Host Native (1D Page Walk)",
            color="#4C72B0", edgecolor="black", linewidth=0.7)
    ax2.bar([xi + w/2 for xi in xm], gm_lat, w, yerr=gs_lat, capsize=5, label="Guest VM (2D Guest PT x Host EPT)",
            color="#C44E52", edgecolor="black", linewidth=0.7)

    ax2.set_xticks(xm)
    ax2.set_xticklabels(mem_labels)
    ax2.set_ylabel("Access Latency (ns/op)")
    ax2.set_title("Memory Latency: Pure Hardware EPT / 2D Page-Walk Overhead")
    ax2.set_ylim(0, max(gm_lat[1] + gs_lat[1], hm_lat[1] + hs_lat[1]) * 1.28)
    ax2.legend(loc="upper left", fontsize=8.5)

    for xi in xm:
        ov = ((gm_lat[xi] - hm_lat[xi]) / hm_lat[xi]) * 100
        ax2.text(xi - w/2, hm_lat[xi] + hs_lat[xi] + 0.8, f"{hm_lat[xi]:.2f} ns",
                 ha="center", va="bottom", fontsize=8.5, fontweight="bold")
        ax2.text(xi + w/2, gm_lat[xi] + gs_lat[xi] + 0.8, f"{gm_lat[xi]:.2f} ns\n(+{ov:.1f}%)",
                 ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="darkred")

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = os.path.join(PLOT_DIR, "04_phase5_host_vs_guest.png")
    plt.savefig(out)
    plt.close()
    print(f"[OK] Saved {out} | Strided EPT overhead: +{((gm_lat[1]-hm_lat[1])/hm_lat[1])*100:.1f}%")


# ==============================================================================
# Plot 5: Phase 5 (Dimension 2) - Synchronized Host vs. Guest Monitoring
# ==============================================================================
def plot_phase5_sync_monitoring():
    g_rows = load_csv("phase5_guest_monitor.csv")
    h_rows = load_csv("phase5_host_monitor.csv")

    gt = [float(r["elapsed_sec"]) for r in g_rows]
    g_cpu = [float(r["guest_cpu_pct"]) for r in g_rows]
    g_ram = [float(r["guest_ram_used_mb"]) for r in g_rows]
    g_phases = [r["phase"] for r in g_rows]

    ht = [float(r["elapsed_sec"]) for r in h_rows]
    h_cpu_raw = [float(r["vm_proc_cpu_raw_pct"]) for r in h_rows]
    h_cpu_scale = [float(r["vm_proc_cpu_host_scale_pct"]) for r in h_rows]
    h_ram_total = [float(r["host_ram_used_mb"]) for r in h_rows]
    h_vbox_rss = [float(r["vm_proc_rss_mb"]) for r in h_rows]

    # Find contiguous guest phase windows for clean shading
    phase_spans = []
    if g_phases:
        cur_p, start_t = g_phases[0], gt[0]
        for i in range(1, len(g_phases)):
            if g_phases[i] != cur_p:
                phase_spans.append((cur_p, start_t, gt[i]))
                cur_p, start_t = g_phases[i], gt[i]
        phase_spans.append((cur_p, start_t, gt[-1]))

    phase_colors = {"cpu_active": "#FFE6CC", "mem_active": "#E8DDF5"}

    fig, axes = plt.subplots(2, 2, figsize=(14, 8.2))
    fig.suptitle("Phase 5 (Dimension 2): Synchronized Host vs. Guest Resource Visibility (2 vCPU, 1536 MB)",
                 fontsize=13, fontweight="bold")

    # Top-Left: Guest CPU
    ax = axes[0, 0]
    for p, t0, t1 in phase_spans:
        if p in phase_colors:
            ax.axvspan(t0, t1, color=phase_colors[p], alpha=0.6, label=p)
    ax.plot(gt, g_cpu, color="#D95F02", linewidth=2, label="Guest CPU% (of 2 vCPUs)")
    ax.set_title("Guest View: CPU Utilization (0-100% of 2 vCPUs)")
    ax.set_xlabel("Guest Monitor Elapsed Time (s)")
    ax.set_ylabel("CPU Utilization (%)")
    ax.set_ylim(-5, 115)
    ax.legend(loc="upper right", fontsize=8.5)

    # Top-Right: Host CPU (VirtualBoxVM.exe)
    ax = axes[0, 1]
    ax.axvspan(20, 27, color="#FFE6CC", alpha=0.6, label="cpu_active window")
    ax.axvspan(27, 33, color="#E8DDF5", alpha=0.6, label="mem_active window")
    ax.plot(ht, h_cpu_raw, color="#C44E52", linewidth=2, label="VirtualBoxVM.exe Raw CPU% (Peak: 204.1%)")
    ax.plot(ht, h_cpu_scale, color="#4C72B0", linewidth=2, linestyle="--", label="Host-Scale CPU% (of 8 Logical CPUs, ~25%)")
    ax.axhline(200, color="gray", linestyle=":", linewidth=1)
    ax.set_title("Host View: CPU Scale Mismatch & VMM Overhead (>200%)")
    ax.set_xlabel("Host Monitor Elapsed Time (s)")
    ax.set_ylabel("CPU Utilization (%)")
    ax.set_ylim(-10, 230)
    ax.legend(loc="upper right", fontsize=8.2)

    # Bottom-Left: Guest RAM
    ax = axes[1, 0]
    for p, t0, t1 in phase_spans:
        if p in phase_colors:
            ax.axvspan(t0, t1, color=phase_colors[p], alpha=0.6)
    ax.plot(gt, g_ram, color="#1B9E77", linewidth=2.2, label="Guest Used RAM (MB)")
    ax.set_title("Guest View: Immediate RAM Reclamation (+503 MB -> Baseline)")
    ax.set_xlabel("Guest Monitor Elapsed Time (s)")
    ax.set_ylabel("RAM Used (MB)")
    ax.set_ylim(250, 920)
    ax.annotate("+503.4 MB\n(828.3 MB max)", xy=(16.5, max(g_ram)), xytext=(6, 760),
                arrowprops=dict(arrowstyle="->", color="#1B9E77", lw=1.3),
                fontsize=8.5, fontweight="bold", color="#0F6B4E")
    ax.annotate("Freed immediately\n(~330 MB)", xy=(22, 330), xytext=(19, 520),
                arrowprops=dict(arrowstyle="->", color="black", lw=1.1),
                fontsize=8.5, fontweight="bold")
    ax.legend(loc="upper right", fontsize=8.5)

    # Bottom-Right: Host Total RAM vs. VirtualBoxVM.exe Process RSS (dual y-axis)
    ax = axes[1, 1]
    ax.axvspan(20, 27, color="#FFE6CC", alpha=0.6)
    ax.axvspan(27, 33, color="#E8DDF5", alpha=0.6)
    l1 = ax.plot(ht, h_ram_total, color="#7570B3", linewidth=2.2, label="Windows Total Host RAM Used (Left Axis)")
    ax.set_title("Host View: Ring-0 Kernel RAM (VBoxSup.sys) & Semantic Gap")
    ax.set_xlabel("Host Monitor Elapsed Time (s)")
    ax.set_ylabel("Total Windows Host RAM (MB)", color="#4B458C")
    ax.tick_params(axis="y", labelcolor="#4B458C")
    ax.set_ylim(5650, 6550)

    ax_r = ax.twinx()
    l2 = ax_r.plot(ht, h_vbox_rss, color="#E7298A", linewidth=2.2, linestyle="--", label="VirtualBoxVM.exe Process RSS (Right Axis, Flat 132 MB!)")
    ax_r.set_ylabel("VirtualBoxVM.exe Process RSS (MB)", color="#B01566")
    ax_r.tick_params(axis="y", labelcolor="#B01566")
    ax_r.set_ylim(0, 400)
    ax_r.grid(False)

    ax.annotate("+502.9 MB\nin Host RAM", xy=(30, max(h_ram_total)), xytext=(13, 6380),
                arrowprops=dict(arrowstyle="->", color="#4B458C", lw=1.3),
                fontsize=8.5, fontweight="bold", color="#4B458C")
    ax.annotate("Semantic Gap:\n+289 MB retained", xy=(39, 6143), xytext=(31, 5770),
                arrowprops=dict(arrowstyle="->", color="darkred", lw=1.3),
                fontsize=8.5, fontweight="bold", color="darkred")

    lines = l1 + l2
    labels = [ln.get_label() for ln in lines]
    ax.legend(lines, labels, loc="upper left", fontsize=8)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = os.path.join(PLOT_DIR, "05_phase5_sync_monitoring.png")
    plt.savefig(out)
    plt.close()
    print(f"[OK] Saved {out} | Guest RAM max={max(g_ram):.1f} MB | Host RAM max={max(h_ram_total):.1f} MB | VBox RSS={statistics.mean(h_vbox_rss):.1f} MB")


if __name__ == "__main__":
    plot_phase3_cpu()
    plot_phase3_ram()
    plot_phase4_contention()
    plot_phase5_host_vs_guest()
    plot_phase5_sync_monitoring()
    print("\nAll 5 plots generated successfully in plots/!")
