<div dir="rtl">

# پروژه سیستم‌عامل: تحلیل کارایی و جداسازی منابع در ماشین‌های مجازی
### VM Performance and Resource Isolation (Linux Guest on VirtualBox / Windows Host)

این مخزن شامل تمام کدهای اختصاصی (`C++17`)، اسکریپت‌های اتوماسیون و مانیتورینگ (`PPython / Bash`)، داده‌های خام آزمایش‌ها (`CSV`)، نمودارهای تحلیلی (`plots/`) و گزارش فنی کامل پروژه درس **سیستم‌عامل** است. تمامی نتایج این پروژه حاصل **اجرای واقعی و اندازه‌گیری مستقیم** روی ماشین مجازی اوبونتو و سیستم میزبان هستند (و هیچ بخشی مبتنی بر شبیه‌سازی نیست).

---

## ۱. مشخصات محیط آزمایش (Host & Guest)

| مؤلفه | سیستم میزبان (Host — Bare Metal) | ماشین مجازی مهمان (Guest VM) |
| :--- | :--- | :--- |
| **سخت‌افزار / هایپروایزر** | Lenovo IdeaPad L340 — Intel Core i7-8565U (4C/8T) | Oracle VirtualBox 7.1 (Intel VT-x فعال، بدون NEM) |
| **سیستم‌عامل** | Windows 10 Pro Lite (Build 19041, 64-bit) | Ubuntu 24.04.5 LTS Server (Kernel `6.8.0-163-generic`) |
| **حافظه رم (RAM)** | 8 GB DDR4 2400 MHz | متغیر تک‌پارامتری: `1024` / `1536` / `2048 MB` |
| **تعداد هسته** | 4 هسته فیزیکی / 8 رشته منطقی | متغیر تک‌پارامتری: `1` / `2` / `4 vCPU` |
| **دیسک** | WDC WD10SPZX (1 TB Mechanical HDD) | 25 GB VDI پویا (`LVM`: `11.5G /`، `2G Swap`) |
| **کامپایلر و ابزارها** | MinGW-w64 `GCC 16.2.0` (بومی، بدون WSL2)، `Python 3.14` + `psutil` | `g++ 13.3.0`، `sysstat`، `/usr/bin/time`، `matplotlib` |

---

## ۲. ساختار پوشه‌های مخزن

* **`src/`**: برنامه‌های اختصاصی Cross-Platform نوشته‌شده با `C++17` (`<thread>`):
  * `cpu_workload.cpp`: ضرب ماتریس چندنخی با ترتیب حلقه `i-k-j` (CPU-Bound، بدون قفل، دارای Checksum).
  * `mem_workload.cpp`: تخصیص و پیمایش حافظه در دو الگوی ترتیبی (`seq`) و پرشی ۴ مگابایتی (`strided`).
* **`scripts/`**: اسکریپت‌های اتوماسیون، تولید بار رقیب، مانیتورینگ هم‌زمان و رسم نمودار:
  * `benchmark.py`, `run_cpu.sh`, `run_mem.sh`: اجرای خودکار تکراری در اوبونتو با پاک‌سازی کش، ثبت `/usr/bin/time -v`، شمارنده‌های Swap (`/proc/vmstat`) و Steal Time (`/proc/stat`).
  * `host_cpu_stress.py`, `host_mem_stress.py`: تولیدکننده‌های بار رقیب کنترل‌شده روی میزبان (فاز ۴).
  * `host_benchmark.py`, `host_vm_monitor.py`, `p5_guest_sync_test.py`: اجرای بومی روی ویندوز و رصد هم‌زمان دید میزبان و مهمان (فاز ۵).
  * `generate_plots.py`: تولید خودکار تمام ۵ نمودار تحلیلی از فایل‌های خام `CSV`.
* **`data/`**: داده‌های خام ثبت‌شده در ۲۷۰ ردیف (۶ فایل `CSV` شامل فازهای ۳، ۴ و ۵).
* **`plots/`**: ۵ نمودار مقایسه‌ای با کیفیت 300 DPI تولیدشده توسط `generate_plots.py`.
* **`docs/`**:
  * [`Technical_Report.md`](docs/Technical_Report.md): **گزارش فنی نهایی پروژه** شامل تمام جداول، نمودارها و تحلیل‌های VMM.
  * [`report_notes.md`](docs/report_notes.md): یادداشت‌های فنی تجمعی فازهای ۱ تا ۶.
  * `host_specs.txt` و `guest_specs.txt`: مشخصات ثبت‌شده سخت‌افزار و سیستم‌عامل‌ها.

---

## ۳. راهنمای گام‌به‌گام بازتولید آزمایش‌ها (Reproducibility)

### الف) کامپایل برنامه‌های اختصاصی در اوبونتو (Guest)
```bash
g++ -O2 -std=c++17 -pthread src/cpu_workload.cpp -o src/cpu_workload
g++ -O2 -std=c++17 src/mem_workload.cpp -o src/mem_workload
```

### ب) فاز ۳ — آزمایش‌های تخصیص منابع (تغییر تک‌پارامتری)
* **سری A (تخصیص CPU):** تنظیم `vCPU` روی `1`, `2`, `4` (با رم ثابت `1536 MB`) و اجرا برای `1`, `2`, `4` نخ:
```bash
./scripts/run_cpu.sh vcpu2_t2 2 1500 5 data/phase3_cpu_allocation.csv
```
* **سری B (تخصیص RAM):** تنظیم رم روی `2048`, `1536`, `1024 MB` (با `2 vCPU` ثابت):
```bash
./scripts/run_mem.sh ram1g_seq1050 1050 seq 2 3 data/phase3_ram_allocation.csv --drop-caches
./scripts/run_mem.sh ram1g_strided512 512 strided 10 3 data/phase3_ram_allocation.csv --drop-caches
```

> **هشدار ایمنی سخت‌افزاری (مخصوص هارد مکانیکی HDD و رم 8 GB):** روی رم `1024 MB` هرگز الگوی `strided` را با حجم `1000 MB` به بالا اجرا نکنید (باعث خنثی شدن Swap Readahead و قفل شدن طولانی HDD می‌شود). همچنین سقف رم VM را روی میزبان 8 GB حداکثر `2048 MB` نگه دارید تا میزبان وارد Swap نشود.

### پ) فاز ۴ — رقابت منابع و جداسازی (Resource Contention)
روی ویندوز (میزبان) اسکریپت رقیب را اجرا کرده و هم‌زمان در اوبونتو بنچمارک بگیرید:
```bash
# روی میزبان (Windows cmd):
python scripts/host_cpu_stress.py 8 120
python scripts/host_mem_stress.py 3 32 120

# هم‌زمان در مهمان (Ubuntu):
./scripts/run_cpu.sh p4_cpu_host_contention 2 1500 5 data/phase4_contention.csv
./scripts/run_mem.sh p4_mem_seq_host_contention 512 seq 5 5 data/phase4_contention.csv --drop-caches
./scripts/run_mem.sh p4_mem_strided_host_contention 512 strided 20 5 data/phase4_contention.csv --drop-caches
```

### ت) فاز ۵ — مقایسه بومی میزبان با مهمان و رصد هم‌زمان
```bash
# کامپایل و اجرای بومی روی ویندوز (با MinGW-w64، بدون WSL2 و با VM خاموش):
g++ -O2 -std=c++17 -pthread src/cpu_workload.cpp -o cpu_workload.exe
g++ -O2 -std=c++17 src/mem_workload.cpp -o mem_workload.exe
python scripts/host_benchmark.py cpu --label p5_host_cpu_t2_1500 --threads 2 --size 1500 --runs 5 --csv data/phase5_host_native.csv

# رصد هم‌زمان دید میزبان و دید مهمان:
# [Windows] python scripts/host_vm_monitor.py 45 data/phase5_host_monitor.csv
# [Ubuntu]  python3 scripts/p5_guest_sync_test.py
```

### ث) فاز ۷ — بازتولید خودکار تمام نمودارها
```bash
python3 scripts/generate_plots.py
```

---

## ۴. خلاصه تصویری یافته‌های کلیدی (نمودارها)

برای مطالعه تحلیل کامل و جداول عددی، به **[گزارش فنی کامل پروژه (`docs/Technical_Report.md`)](docs/Technical_Report.md)** مراجعه کنید.

| نمودار | موضوع و یافته محوری |
| :--- | :--- |
| `plots/01_phase3_cpu_allocation.png` | مقیاس‌پذیری `1/2/4 vCPU` (سرعت‌افزایی `3.11x`) و افت `18%` در بیش‌تخصیصی نخ (`vcpu2_t4`) |
| `plots/02_phase3_ram_thrashing.png` | پرتگاه غیرخطی حافظه (`78.8x` کندی در `1024 MB` و سقوط CPU به `5.7%` بر اثر Swap Thrashing) |
| `plots/03_phase4_contention.png` | تفکیک جداسازی فضای آدرس از جداسازی کارایی (`3.57x` افت CPU با `Steal=0%` و `5.87x` افت تأخیر حافظه) |
| `plots/04_phase5_host_vs_guest.png` | تفکیک سربار خالص `EPT/TLB` (`+78.7%` در `strided`) از افت حرارتی میزبان (`Thermal Throttling` در 4 نخ) |
| `plots/05_phase5_sync_monitoring.png` | اختلاف مقیاس CPU، تخصیص کرنلی `VBoxSup.sys` (ثابت ماندن `VirtualBoxVM.exe` روی `132 MB`) و `Semantic Gap` |

</div>
