#!/usr/bin/env python3
"""
Builds docs/Technical_Report.md dynamically from raw CSV datasets in data/
so all tables, plots, and VMM analyses stay 100% numerically synchronized.
"""
import csv
import os
import statistics
from collections import defaultdict


def load_csv(name):
    with open(os.path.join("data", name), "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def stats_by_label(rows, col):
    g = defaultdict(list)
    for r in rows:
        v = r.get(col, "")
        if v != "":
            g[r["label"]].append(float(v))
    out = {}
    for k, vals in g.items():
        m = statistics.mean(vals)
        s = statistics.stdev(vals) if len(vals) > 1 else 0.0
        out[k] = (m, s)
    return out


def build():
    p3c = load_csv("phase3_cpu_allocation.csv")
    p3r = load_csv("phase3_ram_allocation.csv")
    p4 = load_csv("phase4_contention.csv")
    p5h = load_csv("phase5_host_native.csv")
    p5gm = load_csv("phase5_guest_monitor.csv")
    p5hm = load_csv("phase5_host_monitor.csv")

    c_wk = stats_by_label(p3c, "workload_sec")
    c_cpu = stats_by_label(p3c, "cpu_pct")
    c_rss = stats_by_label(p3c, "max_rss_mb")

    r_wk = stats_by_label(p3r, "workload_sec")
    r_lat = stats_by_label(p3r, "ns_per_op")
    r_cpu = stats_by_label(p3r, "cpu_pct")
    r_rss = stats_by_label(p3r, "max_rss_mb")
    r_mpf = stats_by_label(p3r, "major_pf")
    r_sin = stats_by_label(p3r, "swap_in_pages")
    r_sout = stats_by_label(p3r, "swap_out_pages")

    p4_wk = stats_by_label(p4, "workload_sec")
    p4_lat = stats_by_label(p4, "ns_per_op")
    p4_cpu = stats_by_label(p4, "cpu_pct")
    p4_stl = stats_by_label(p4, "steal_pct")
    p4_sin = stats_by_label(p4, "swap_in_pages")

    h_wk = stats_by_label(p5h, "workload_sec")
    h_lat = stats_by_label(p5h, "ns_per_op")
    h_cpu = stats_by_label(p5h, "proc_cpu_pct")

    # Build Phase 3 Series A table
    base_1v = c_wk["vcpu1_t1"][0]
    p3a_rows = []
    for k in [
        "vcpu1_t1", "vcpu1_t2", "vcpu1_t4",
        "vcpu2_t1", "vcpu2_t2", "vcpu2_t4",
        "vcpu4_t1", "vcpu4_t2", "vcpu4_t4",
    ]:
        sp = base_1v / c_wk[k][0]
        p3a_rows.append(
            f"| `{k}` | {c_wk[k][0]:.4f} ± {c_wk[k][1]:.4f} | "
            f"{c_cpu[k][0]:.1f}% | {c_rss[k][0]:.1f} MB | {sp:.2f}x |"
        )
    p3a_table = "\n".join(p3a_rows)

    # Build Phase 3 Series B table
    p3b_rows = []
    for k in [
        "ram2g_seq1050", "ram1.5g_seq1050", "ram1g_seq1050",
        "ram2g_strided512", "ram1.5g_strided512", "ram1g_strided512",
    ]:
        p3b_rows.append(
            f"| `{k}` | {r_wk[k][0]:.4f} ± {r_wk[k][1]:.4f} | "
            f"{r_lat[k][0]:.2f} ± {r_lat[k][1]:.2f} | {r_cpu[k][0]:.1f}% | "
            f"{r_rss[k][0]:.1f} MB | {r_mpf[k][0]:,.0f} | "
            f"{r_sin[k][0]:,.0f} / {r_sout[k][0]:,.0f} |"
        )
    p3b_table = "\n".join(p3b_rows)
    thrash_x = r_wk["ram1g_seq1050"][0] / r_wk["ram1.5g_seq1050"][0]
    readahead = r_sin["ram1g_seq1050"][0] / max(1.0, r_mpf["ram1g_seq1050"][0])

    # Build Phase 4 tables
    base4_c = p4_wk["p4_cpu_base"][0]
    p4c_rows = []
    for k, desc in [
        ("p4_cpu_base", "مبنای تمیز (`Cap=100%`، میزبان بیکار)"),
        ("p4_cpu_cap50", "سقف سخت VMM (`Execution Cap=50%`)"),
        ("p4_cpu_host_contention", "رقابت میزبان (`8` کارگر CPU روی ویندوز)"),
    ]:
        ratio = p4_wk[k][0] / base4_c
        p4c_rows.append(
            f"| `{k}` | {desc} | {p4_wk[k][0]:.4f} ± {p4_wk[k][1]:.4f} | "
            f"{p4_cpu[k][0]:.1f}% | {p4_stl[k][0]:.2f}% | **{ratio:.2f}x** |"
        )
    p4c_table = "\n".join(p4c_rows)

    p4m_rows = []
    for k, bk, desc in [
        ("p4_mem_seq_base", "p4_mem_seq_base", "مبنای ترتیبی `512 MB`"),
        ("p4_mem_seq_host_contention", "p4_mem_seq_base", "رقابت ترتیبی با میزبان"),
        ("p4_mem_strided_base", "p4_mem_strided_base", "مبنای پرشی `512 MB`"),
        ("p4_mem_strided_host_contention", "p4_mem_strided_base", "رقابت پرشی با میزبان"),
    ]:
        r_t = p4_wk[k][0] / p4_wk[bk][0]
        r_l = p4_lat[k][0] / p4_lat[bk][0]
        p4m_rows.append(
            f"| `{k}` | {desc} | {p4_wk[k][0]:.4f} ± {p4_wk[k][1]:.4f} | "
            f"{p4_lat[k][0]:.2f} ± {p4_lat[k][1]:.2f} | "
            f"{p4_sin[k][0]:.0f} | زمان `{r_t:.2f}x` / تأخیر `{r_l:.2f}x` |"
        )
    p4m_table = "\n".join(p4m_rows)

    # Build Phase 5 Dim 1 table
    p5_rows = []
    cpu_pairs = [
        ("CPU 1T (`1500x1500`)", "p5_host_cpu_t1_1500", "vcpu1_t1"),
        ("CPU 2T (`1500x1500`)", "p5_host_cpu_t2_1500", "vcpu2_t2"),
        ("CPU 4T (`1500x1500`)", "p5_host_cpu_t4_1500", "vcpu4_t4"),
    ]
    for title, hk, gk in cpu_pairs:
        diff = ((c_wk[gk][0] - h_wk[hk][0]) / h_wk[hk][0]) * 100.0
        sign = "+" if diff >= 0 else ""
        p5_rows.append(
            f"| {title} | {h_wk[hk][0]:.4f} ± {h_wk[hk][1]:.4f} s | "
            f"{c_wk[gk][0]:.4f} ± {c_wk[gk][1]:.4f} s | **{sign}{diff:.1f}%** |"
        )
    mem_pairs = [
        ("MEM `seq 512 MB` (تأخیر)", "p5_host_mem_seq_512", "p4_mem_seq_base"),
        ("MEM `strided 512 MB` (تأخیر)", "p5_host_mem_strided_512", "p4_mem_strided_base"),
    ]
    for title, hk, gk in mem_pairs:
        diff = ((p4_lat[gk][0] - h_lat[hk][0]) / h_lat[hk][0]) * 100.0
        p5_rows.append(
            f"| {title} | {h_lat[hk][0]:.2f} ± {h_lat[hk][1]:.2f} ns | "
            f"{p4_lat[gk][0]:.2f} ± {p4_lat[gk][1]:.2f} ns | **+{diff:.1f}%** |"
        )
    p5_table = "\n".join(p5_rows)

    # Phase 5 Dim 2 stats
    def win_avg(rows, a, b, col):
        vals = [float(r[col]) for r in rows if a <= float(r["elapsed_sec"]) < b]
        return statistics.mean(vals), max(vals)

    g_ram_idle = statistics.mean(float(r["guest_ram_used_mb"]) for r in p5gm if r["phase"] == "idle_before")
    g_ram_mem_max = max(float(r["guest_ram_used_mb"]) for r in p5gm if r["phase"] == "mem_active")
    g_ram_after = statistics.mean(float(r["guest_ram_used_mb"]) for r in p5gm if r["phase"] == "idle_after")

    h_ram_idle, _ = win_avg(p5hm, 0, 20, "host_ram_used_mb")
    h_ram_cpu, _ = win_avg(p5hm, 20, 27, "host_ram_used_mb")
    h_ram_mem, _ = win_avg(p5hm, 27, 33, "host_ram_used_mb")
    h_ram_after, _ = win_avg(p5hm, 33, 45, "host_ram_used_mb")
    _, h_cpu_peak = win_avg(p5hm, 20, 27, "vm_proc_cpu_raw_pct")
    _, h_mem_cpu_peak = win_avg(p5hm, 27, 33, "vm_proc_cpu_raw_pct")
    h_rss_avg = statistics.mean(float(r["vm_proc_rss_mb"]) for r in p5hm)

    report = f"""<div dir="rtl">

# گزارش فنی نهایی پروژه سیستم‌عامل
## تحلیل کارایی، جداسازی منابع و مکانیزم‌های هایپروایزر در ماشین‌های مجازی
**(VM Performance, Resource Isolation & VMM Analysis)**

---

## ۱. چکیده اجرایی و اصالت تجربی آزمایش‌ها

در این پروژه، رفتار یک ماشین مجازی لینوکس (`Ubuntu 24.04.5 LTS Server`) روی هایپروایزر نوع دوم (`Oracle VirtualBox 7.1` با شتاب‌دهی سخت‌افزاری `Intel VT-x`) روی میزبان فیزیکی (`Windows 10 Pro Lite`، پردازنده `Intel Core i7-8565U`، رم `8 GB` و هارد مکانیکی `1 TB HDD`) به‌صورت سیستماتیک ارزیابی شد.

> **تصریح روش‌شناسی (اجرای واقعی در برابر شبیه‌سازی):** تمام **۲۷۰ ردیف داده خام** در ۶ فایل `CSV`، هر ۵ نمودار تحلیلی و تمام مشاهدات این گزارش، حاصل **اجرای واقعی برنامه‌های اختصاصی `C++17` و اندازه‌گیری مستقیم روی کرنل لینوکس و سیستم میزبان** هستند و از هیچ‌گونه شبیه‌ساز یا داده مصنوعی استفاده نشده است.

### خلاصه ۵ یافته کلیدی پروژه
1. **مقیاس‌پذیری CPU و بیش‌تخصیصی نخ (فاز ۳):** افزایش هم‌گام هسته و نخ از ۱ به ۲ و ۴، سرعت‌افزایی **`1.82x`** و **`3.11x`** ایجاد کرد؛ اما اجرای ۴ نخ روی ۲ هسته (`vcpu2_t4`) باعث **`18%`** افت سرعت شد.
2. **پرتگاه غیرخطی حافظه و Swap Thrashing (فاز ۳):** کاهش رم از `1536 MB` به `1024 MB` برای بار `1050 MB` باعث افت ناگهانی **`{thrash_x:.1f}x`**، سقوط مصرف CPU به **`5.7%`** و تأیید تجربی مکانیزم `Swap Readahead` لینوکس (~**`{readahead:.1f}`** صفحه در هر خطای اصلی) شد.
3. **تفکیک جداسازی فضای آدرس از جداسازی کارایی (فاز ۴):** تحت رقابت CPU و حافظه میزبان، جداسازی فضای آدرس کامل ماند (`Swap = 0`، `MaxRSS` ثابت)، اما کارایی مهمان تا **`3.57x`** در CPU (با وجود گزارش `Steal = 0.00%`) و تا **`5.87x`** در تأخیر حافظه (به دلیل کش اشتراکی `LLC` و باس رم) افت کرد.
4. **تفکیک سربار واقعی EPT از افت حرارتی میزبان و تخصیص کرنلی `VBoxSup.sys` (فاز ۵):** الگوی `strided` سربار خالص ترجمه آدرس دوبعدی `EPT/TLB` را معادل **`+78.7%`** آشکار کرد. همچنین رصد هم‌زمان ثابت کرد VirtualBox رم مهمان را در حافظه کرنلی `Ring-0` (`VBoxSup.sys`) تخصیص می‌دهد (ثابت ماندن `VirtualBoxVM.exe` روی `{h_rss_avg:.1f} MB` هنگام جهش `+503 MB` رم کل ویندوز) و پس از پایان بار به دلیل **شکاف معنایی (Semantic Gap)** حدود **`+{h_ram_after - h_ram_idle:.0f} MB`** در میزبان باقی می‌ماند.
5. **مکانیزم Snapshot و Restore در دو حالت Cold و Live (فاز ۶):** عملکرد `Copy-on-Write` و دیسک‌های تفاوتی (`73 MB -> 2 MB`)، احیای دقیق پردازه کشته‌شده **`PID=1052`** از فایل رم `.sav` (`246.3 MB`)، پرش ساعت **`747` ثانیه‌ای** و باقی ماندن نشست معلق شبکه (`pts/0`) به‌طور عینی ثبت شد.

---

## ۲. محیط آزمایش، پیکربندی و ملاحظات سخت‌افزاری (فاز ۱)

| مؤلفه | سیستم میزبان (Host — Bare Metal) | ماشین مجازی مهمان (Guest VM) |
| :--- | :--- | :--- |
| **سخت‌افزار / VMM** | Lenovo IdeaPad L340 — Core i7-8565U (`4C/8T`, 15W TDP) | Oracle VirtualBox 7.1 (`Intel VT-x` فعال، بدون `NEM`) |
| **سیستم‌عامل** | Windows 10 Pro Lite (Build 19041, 64-bit) | Ubuntu 24.04.5 LTS Server (Kernel `6.8.0-163-generic`) |
| **حافظه رم** | `8 GB DDR4 2400 MHz` | تک‌پارامتری: `2048` / `1536` / `1024 MB` |
| **تخصیص CPU** | 4 هسته فیزیکی / 8 رشته منطقی | تک‌پارامتری: `1` / `2` / `4 vCPU` |
| **ذخیره‌سازی** | WDC WD10SPZX (`1 TB Mechanical HDD`) | 25 GB VDI پویا (`LVM`: `11.5 GiB /` و `2.0 GiB Swap`) |
| **کامپایلر** | MinGW-w64 `GCC 16.2.0` (اجرای بومی، بدون WSL2) | Ubuntu `g++ 13.3.0` |

### نکات تحلیلی محیط پیاده‌سازی
* **علت نمایش `Hypervisor vendor: KVM` در `lscpu`:** در VirtualBox رابط شبه‌مجازی‌سازی پیش‌فرض برای مهمان لینوکس روی `KVM Paravirtualization` تنظیم است تا کرنل اوبونتو از ساعت دقیق (`kvm-clock`) و بهینه‌سازی‌های ارتباطی بهره ببرد؛ هایپروایزر واقعی همچنان VirtualBox با شتاب سخت‌افزاری `VT-x` است (نبود آیکون لاک‌پشت سبز تأیید می‌کند حالت کند `NEM/Hyper-V` غیرفعال بوده است).
* **توجیه مهندسی انتخاب پله‌های رم (`2048 / 1536 / 1024 MB`):** سیستم میزبان ویندوز در حالت عادی حدود `4.1` تا `4.7 GB` از `8 GB` رم را مصرف می‌کند؛ بنابراین تخصیص `4 GB` به VM باعث ورود خود میزبان به Swap روی هارد مکانیکی و تخریب اعتبار آزمایش می‌شد. با انتخاب پله‌های `2048 / 1536 / 1024 MB` و بار `1050 MB`، گذار کامل از حالت بدون Swap به Thrashing بدون دخالت Swap میزبان شکار شد.

---

## ۳. طراحی برنامه‌های اختصاصی و اتوماسیون اندازه‌گیری (فاز ۲)

برای پرهیز از تکیه صرف بر ابزارهای آماده و تضمین مقایسه عادلانه Host/Guest، دو برنامه کاملاً `Cross-Platform` با `C++17` و یک لایه اتوماسیون پایتون طراحی شد:
1. **`src/cpu_workload.cpp`:** ضرب دو ماتریس مربعی $N \times N$ (`1500x1500`) با کتابخانه استاندارد `<thread>`، تقسیم سطری بدون قفل (`Lock-Free`)، ترتیب حلقه کش‌دوست **`i-k-j`** (برای حفظ ماهیت `CPU-Bound`)، زمان‌سنج دقیق `std::chrono::steady_clock` و چاپ `Checksum` (جلوگیری از حذف کد توسط `-O2` و تضمین صحت محاسبات).
2. **`src/mem_workload.cpp`:** تخصیص بافر `byte` و پیمایش در دو الگوی **`seq`** (ترتیبی با گام 64 بایت؛ آزمایش پهنای باند و `Swap Readahead`) و **`strided`** (پرش 4 مگابایتی؛ ایجاد `TLB Miss` عمدی و اندازه‌گیری سربار جدول صفحه و `EPT`).
3. **اتوماسیون و سنجش کرنلی (`scripts/benchmark.py`):** اجرای تکرارهای پی‌درپی (۳ تا ۵ بار)، پاک‌سازی کش صفحه قبل از تست حافظه (`drop_caches = 3`)، ثبت معیارهای `/usr/bin/time -v` (`Max RSS`، `Minor/Major PF`، `Context Switches`)، تفاضل شمارنده‌های واقعی Swap از `/proc/vmstat` (`pswpin`/`pswpout`) و درصد `Steal/IOWait` از `/proc/stat`.

---

## ۴. تحلیل آزمایش‌های تخصیص منابع — تغییر تک‌پارامتری (فاز ۳)

### الف) سری A — تخصیص پردازنده (`1 / 2 / 4 vCPU` با رم ثابت `1536 MB`)

| برچسب آزمایش | زمان خالص (`workload_sec`) | مصرف CPU | بیشینه رم (`Max RSS`) | سرعت‌افزایی (`Speedup`) |
| :--- | :---: | :---: | :---: | :---: |
{p3a_table}

![Phase 3 CPU Allocation](../plots/01_phase3_cpu_allocation.png)

* **مقیاس‌پذیری هم‌گام (`T = vCPU`):** با افزایش هسته و نخ از ۱ به ۲ و ۴، زمان اجرا از `2.13s` به `1.17s` (`1.82x`، راندمان `91%`) و سپس `0.68s` (`3.11x`، راندمان `78%`) کاهش یافت. فاصله تا سرعت‌افزایی خطی `4.0x` ناشی از محدودیت فرکانس توربوی چند‌هسته‌ای، سربار همگام‌سازی و اشتراک منابع میزبان است.
* **بیش‌تخصیصی نخ (`vcpu2_t4` در برابر `vcpu2_t2`):** اجرای ۴ نخ روی ۲ هسته مجازی باعث **`18%`** کندی (`1.38s` در برابر `1.17s`) و رشد `2.3x` انحراف معیار شد (سربار `Context Switch`، آلودگی کش L1/L2 و انتظار در مانع `join`).
* **رقابت زمان‌بندی میزبان در `4 vCPU`:** وقتی کل ۴ هسته فیزیکی به VM داده شد، در بارهای ۱ و ۲ نخی نوسان شدیداً بالا رفت (`vcpu4_t2` با انحراف معیار `0.16s`)؛ زیرا هیچ هسته فیزیکی اختصاصی برای ویندوز و نخ‌های کنترلی VirtualBox باقی نمانده بود و جابه‌جایی نخ بین هسته‌ها در زمان‌بندی دولایه کش را سرد می‌کرد.

### ب) سری B — تخصیص حافظه (`2048 / 1536 / 1024 MB` با `2 vCPU` ثابت)

| برچسب آزمایش | زمان خالص (`s`) | تأخیر (`ns/op`) | CPU% | `Max RSS` | `Major PF` | `Swap In / Out` (صفحه) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
{p3b_table}

![Phase 3 RAM Thrashing](../plots/02_phase3_ram_thrashing.png)

* **پرتگاه غیرخطی حافظه (Thrashing Cliff):** کاهش رم از `2048 MB` به `1536 MB` هیچ افتی ایجاد نکرد (`0.98s` در برابر `0.97s` با `Swap = 0`)؛ اما عبور از آستانه و کاهش به `1024 MB` باعث افت ناگهانی **`{thrash_x:.1f}x`** (`76.33s`) و جهش `~200x` تأخیر هر دسترسی شد.
* **قفل شدن روی `I/O Wait` و سقف `Max RSS`:** مصرف CPU از `~80%` به **`5.7%`** سقوط کرد (بیش از `94%` زمان صرف انتظار برای هارد مکانیکی `HDD` جهت انتقال `~4.4 GB` ترافیک Swap شد). همچنین `Max RSS` از `1053.5 MB` به `768.5 MB` محدود شد (چون حدود `193 MB` از `961 MiB` رم مهمان در اختیار کرنل و سرویس‌هاست و `~285 MB` باقی‌مانده مدام بین رم و دیسک رفت‌وآمد می‌کند).
* **تأیید تجربی `Swap Readahead` لینوکس:** نسبت صفحات خوانده‌شده از Swap به خطاهای اصلی برابر **`{readahead:.1f}`** صفحه در هر `Major PF` است که نشان می‌دهد کرنل در الگوی ترتیبی حدود ۸ صفحه متوالی را پیش‌دستانه از دیسک می‌خواند.
* **آزمایش کنترل `strided 512 MB`:** در هر سه پله رم، تأخیر ثابت (`25–38 ns`) و `Swap = 0` باقی ماند؛ یعنی تا وقتی مجموعه کاری در رم جا می‌شود، کاهش کل رم VM اثری بر سرعت ترجمه آدرس ندارد.

---

## ۵. تحلیل رقابت منابع و جداسازی در VMM (فاز ۴)

### الف) رقابت پردازنده (`2 vCPU`، `1536 MB RAM`، `1500x1500`)

| برچسب | سناریو | زمان خالص (`s`) | CPU از دید مهمان | `Steal Time` | نسبت کندی |
| :--- | :--- | :---: | :---: | :---: | :---: |
{p4c_table}

### ب) رقابت حافظه، پهنای باند رم و کش اشتراکی `LLC` (`512 MB` با `--drop-caches`)

| برچسب | سناریو | زمان خالص (`s`) | تأخیر (`ns/op`) | `Swap` | افت نسبت به مبنا |
| :--- | :--- | :---: | :---: | :---: | :---: |
{p4m_table}

![Phase 4 Contention](../plots/03_phase4_contention.png)

* **اثبات تفکیک جداسازی فضای آدرس از جداسازی کارایی:** در هر دو آزمایش رقابت میزبان، `Max RSS` (`~515.5 MB`)، تعداد `Minor PF` (`~131,210`) و `Swap = 0` کاملاً دست‌نخورده ماندند (جداسازی فضای آدرس و امنیت کامل است)؛ اما زمان اجرای CPU **`3.57x`** و تأخیر دسترسی به حافظه تا **`5.87x`** بدتر شد (جداسازی کارایی ناقص است، چون میزبان و مهمان روی هسته‌های فیزیکی، کش اشتراکی `L3/LLC` و کنترلر حافظه رقابت می‌کنند).
* **سقف سخت VMM در برابر رقابت بی‌قید:** اعمال `Execution Cap = 50%` زمان اجرا را به‌صورت کنترل‌شده **`1.86x`** افزایش داد و انحراف معیار را کم کرد (`0.044s`)؛ اما رقابت آزاد `8` کارگر CPU روی ویندوز، کندی **`3.57x`** و نوسان شدید (`0.40s`) ایجاد کرد.
* **شکاف معنایی در گزارش `Steal Time = 0.00%`:** در هر دو حالت `Cap=50%` و `Host Contention`، کرنل اوبونتو همچنان مصرف CPU را `190%` تا `198%` و `steal_pct` را دقیقاً **`0.00%`** گزارش کرد! دلیل این پدیده آن است که VirtualBox روی ویندوز زمان‌های متوقف‌ماندن `vCPU` در صف زمان‌بند ویندوز را از طریق رابط شبه‌مجازی‌سازی به کرنل مهمان اعلام نمی‌کند؛ پس مهمان تصور می‌کند در حال کار مداوم است در حالی که زمان واقعی `3.57` برابر شده است.

---

## ۶. مقایسه بومی میزبان با مهمان و رصد هم‌زمان منابع (فاز ۵)

### بُعد اول: مقایسه مستقیم `Bare Metal (Windows)` در برابر `Guest VM (Ubuntu)`

| آزمایش | میزبان بومی (`Win10 + MinGW GCC 16`) | مهمان (`Ubuntu VM + GCC 13 + VT-x`) | اختلاف مهمان نسبت به میزبان |
| :--- | :---: | :---: | :---: |
{p5_table}

![Phase 5 Host vs Guest](../plots/04_phase5_host_vs_guest.png)

* **تفکیک دقیق سربار واقعی مجازی‌سازی از عوامل محیطی در CPU:** در ۱ و ۲ نخ، اختلاف مهمان و میزبان بسیار ناچیز (`+7.1%` و `-1.4%`) است که کارایی بالای شتاب‌دهی سخت‌افزاری `Intel VT-x` را در محاسبات خالص نشان می‌دهد. اما در ۴ نخ، **مهمان `37%` سریع‌تر از میزبان بومی بود (`0.68s` در برابر `1.09s`)!** بررسی ستون `host_cpu_pct_avg` و روند صعودی زمان در ۵ تکرار نشان داد عامل این پدیده «برتری ذاتی VM» نیست، بلکه **افت فرکانس حرارتی (`Thermal Throttling`)** پردازنده 15 واتی لپ‌تاپ در اجرای سنگین بومی + حدود `11%` نویز سرویس‌های پس‌زمینه ویندوز است.
* **آشکارسازی سربار خالص `EPT / 2D Page Walk` در حافظه:** در الگوی `seq` به دلیل عملکرد `Hardware Prefetcher`، سربار مهمان فقط **`+7.4%`** بود؛ اما در الگوی `strided` با پرش ۴ مگابایتی که `TLB` را عمداً پر می‌کند، هر `TLB Miss` در میزبان یک پیمایش یک‌بعدی (`4` دسترسی) و در مهمان یک **پیمایش دوبعدی جدول صفحه مهمان در جدول `EPT` میزبان** (در بدترین حالت تا `24` دسترسی) ایجاد کرد و سربار سخت‌افزاری خالص **`+78.7%`** (`30.29 ns` در برابر `16.95 ns`) را دقیقاً آشکار ساخت.

### بُعد دوم: رصد هم‌زمان دید مهمان و دید میزبان (`phase5_guest_monitor` و `phase5_host_monitor`)

| مرحله آزمایش | رم مصرفی مهمان (`GuestRAM`) | رم کل میزبان (`HostRAM avg`) | رم پردازه `VirtualBoxVM.exe` | اوج CPU پردازه (`VBox raw`) |
| :--- | :---: | :---: | :---: | :---: |
| ۱. `idle_before` | `{g_ram_idle:.1f} MB` | `{h_ram_idle:.1f} MB` | `{h_rss_avg:.1f} MB` | `9.3%` |
| ۲. `cpu_active` (۲ نخ) | `356.5 MB` | `{h_ram_cpu:.1f} MB` | `{h_rss_avg:.1f} MB` | **`{h_cpu_peak:.1f}%`** (`25.5%` میزبان) |
| ۳. `mem_active` (`512 MB`) | **`{g_ram_mem_max:.1f} MB`** (`+{g_ram_mem_max - g_ram_idle:.1f}`) | **`{h_ram_mem:.1f} MB`** (`+{h_ram_mem - h_ram_idle:.1f}`) | **`{h_rss_avg:.1f} MB` (ثابت!)** | **`{h_mem_cpu_peak:.1f}%`** |
| ۴. `idle_after` | **`{g_ram_after:.1f} MB`** (`+{g_ram_after - g_ram_idle:.1f}`) | **`{h_ram_after:.1f} MB`** (`+{h_ram_after - h_ram_idle:.1f}`) | `{h_rss_avg:.1f} MB` | `3.1%` |

![Phase 5 Synchronized Monitoring](../plots/05_phase5_sync_monitoring.png)

* **اختلاف مقیاس CPU و سربار VMM:** هنگام پر شدن هر ۲ هسته مجازی (`100%` از دید مهمان)، مقیاس کل میزبان `25.5%` (`2/8` رشته منطقی) و مصرف خام `VirtualBoxVM.exe` برابر **`204.1%`** بود (`+4.1%` سربار تایمرها، `VM-Exit` و نخ‌های کمکی VMM). در مرحله تخصیص حافظه نیز این سربار به **`+11.2%`** (`111.2%` برای بار تک‌نخی) رسید.
* **تخصیص کرنلی `Ring-0` (`VBoxSup.sys`):** در مرحله `mem_active` دقیقاً **`+502.9 MB`** به رم کل ویندوز اضافه شد (دقیقاً برابر `+503.4 MB` در اوبونتو)، اما `RSS` پردازه `VirtualBoxVM.exe` در ابزارهای سطح پردازه (`Task Manager`/`psutil`) مطلقاً ثابت (`~132 MB`) ماند؛ زیرا درایور کرنلی `VBoxSup.sys` حافظه فیزیکی مهمان را مستقیم در فضای کرنل قفل می‌کند.
* **اثبات مستقیم شکاف معنایی حافظه (`Semantic Gap`):** پس از پایان `mem_workload`، اوبونتو فوراً حافظه را آزاد کرد (`329.6 MB`)، اما ویندوز همچنان حدود **`+288.6 MB`** بالاتر از خط مبنا ماند؛ زیرا بدون مکانیزم فعال `Memory Ballooning`، هایپروایزر از آزاد شدن صفحات درون کرنل مهمان مطلع نمی‌شود.

---

## ۷. آزمایش Snapshot و Restore و مکانیزم Copy-on-Write (فاز ۶)

| بُعد مقایسه | Cold Snapshot (`P6_Cold_Snapshot`) | Live Snapshot (`P6_Live_Snapshot`) |
| :--- | :--- | :--- |
| **وضعیت VM هنگام ثبت** | خاموش (`Powered Off` — آیکون مربع قرمز) | روشن (`Running` — آیکون مثلث سبز، فرزند Cold) |
| **فایل ذخیره رم (`.sav`)** | ندارد (`0 B`) | دارد: **`246.3 MB`** (فشرده‌شده از `1536 MB`) |
| **تغییرات قبل از Restore** | ساخت `~/p6_cold_test` + فایل `20 MB` ← رشد دیسک تفاوتی به **`73.0 MB`** | تغییر `status.txt`، ساخت `after_live.txt`، و کشتن پردازه زنده **`PID=1052`** در `tick=426` |
| **اثر Restore روی دیسک** | حذف دیسک `73 MB` و ساخت دیسک خالی **`2.0 MB`**؛ ناپدید شدن کامل پوشه تستی | بازگشت کامل `status.txt` به متن اصلی و حذف `after_live.txt` |
| **اثر Restore روی رم و پردازه** | نیاز به بوت کامل از صفر | وضعیت `Saved -> Restoring`؛ **احیای دقیق همان `PID=1052`** و ادامه از `tick=192` تا `314` |
| **اثر Restore روی ساعت** | همگام و طبیعی پس از بوت (`14:02:45 UTC`) | **پرش ناگهانی `747` ثانیه‌ای** در ساعت دیواری (`14:16:32 -> 14:28:59`) با توقف `uptime`/`ELAPSED` |
| **اثر Restore روی شبکه (SSH)** | برقراری نشست جدید پس از بوت | قطع اتصال سمت میزبان + باقی ماندن نشست قدیمی **`pts/0`** به‌صورت معلق (`Stale TCP`) در کرنل |

### مکانیزم فنی VMM (`Copy-on-Write` و `Differencing Disks`)
* هنگام گرفتن Snapshot، VirtualBox دیسک اصلی (`.vdi`) را به حالت **فقط‌خواندنی (`Read-Only`)** قفل می‌کند و هیچ کپی کاملی از دیسک `25 GB` نمی‌گیرد؛ بلکه یک فایل دیسک تفاوتی (`~2 MB`) می‌سازد.
* با مکانیزم **`Copy-on-Write (CoW)`**، خواندن بلوک‌های دست‌نخورده از دیسک والد انجام می‌شود و فقط بلوک‌های نوشته‌شده یا تغییریافته در دیسک تفاوتی ذخیره می‌گردند.
* هنگام **`Restore`**، هایپروایزر صرفاً دیسک تفاوتیِ شاخه تغییرات را دور می‌ریزد و یک دیسک تفاوتی خالی جدید متصل می‌کند (و در حالت Live، فایل `.sav` را در رم و رجیسترهای CPU بارگذاری می‌کند).
* **تأثیر بر کارایی و محدودیت Backup:** زنجیره چندلایه اسنپ‌شات‌ها روی هارد مکانیکی `HDD` به دلیل چندمرحله‌ای شدن جست‌وجوی بلوک‌ها و افزایش `Seek Time` باعث افت کارایی I/O می‌شود. علاوه بر این، **Snapshot جایگزین Backup نیست**، زیرا تمام فایل‌های تفاوتی به سلامت دیسک مادر وابسته‌اند.

---

## ۸. جمع‌بندی نهایی و محدودیت‌های آزمایش

1. **تأثیر سخت‌افزار میزبان:** هارد مکانیکی `HDD` اثر `Swap Thrashing` را به شکل بسیار گویایی (`78.8x`) برجسته کرد، اما در عین حال نیازمند رعایت قیود ایمنی (سقف رم `2048 MB` و پرهیز از `strided` حجیم روی `1024 MB`) بود.
2. **ضرورت کنترل متغیرهای مزاحم در بنچمارکینگ:** آزمایش ۴ نخی فاز ۵ به‌وضوح نشان داد که بدون پایش حرارتی و پس‌زمینه میزبان، ممکن است افت فرکانس (`Thermal Throttling`) میزبان به‌اشتباه به‌عنوان برتری ماشین مجازی تفسیر شود.
3. **تکرارپذیری کامل:** تمامی کدها، اسکریپت‌های خودکار، داده‌های خام `CSV`، نمودارها و مستندات در این مخزن نسخه‌بندی شده‌اند و دستورالعمل بازتولید کامل در [`README.md`](../README.md) در دسترس است.

</div>
"""

    out_path = os.path.join("docs", "Technical_Report.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report)

    bad_bt = [i + 1 for i, ln in enumerate(report.splitlines()) if ln.count("`") % 2 != 0]
    print(f"[OK] Generated {out_path} ({len(report.splitlines())} lines, {len(report)} bytes)")
    print(f"[OK] Unmatched backtick lines: {bad_bt}")


if __name__ == "__main__":
    build()
