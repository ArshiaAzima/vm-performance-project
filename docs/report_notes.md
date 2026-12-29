<div dir="rtl">

# یادداشت‌های فنی برای گزارش نهایی و دفاع شفاهی

## فاز ۱: راه‌اندازی محیط و ثبت مشخصات سیستم

1. **چرا دستور `lscpu` داخل VirtualBox مقدار `Hypervisor vendor: KVM` را نشان می‌دهد؟**
   نرم‌افزار VirtualBox به‌صورت پیش‌فرض رابط شبه‌مجازی‌سازی (Paravirtualization Interface) را برای ماشین‌های مجازی لینوکس روی حالت `KVM` قرار می‌دهد تا کرنل اوبونتو از قابلیت‌هایی مثل ساعت و قفل‌های بهینه‌شده (Paravirtualized Clock / Spinlocks) استفاده کند؛ اما هایپروایزر واقعی روی میزبان همچنان Oracle VirtualBox است.

2. **تأیید فعال بودن مجازی‌سازی سخت‌افزاری (Intel VT-x):**
   در مشخصات میزبان مقدار `VirtualizationFirmwareEnabled: True` تأیید شد و در نوار وضعیت VirtualBox آیکون `V` آبی (و نبودن آیکون لاک‌پشت سبز / NEM) مشاهده شد. این موضوع تضمین می‌کند که اجرای ماشین مجازی بدون سربار شبیه‌سازی نرم‌افزاری انجام می‌شود.

3. **نکات مربوط به تخصیص رم و دیسک در Guest:**
   - از حدود ۱.۵ گیگابایت رم تخصیص‌یافته اولیه، دستور `free -h` مقدار `1.4Gi` قابل استفاده نشان می‌دهد که به دلیل رزروهای اولیه فریمور و کرنل لینوکس است (در فاز ۳ مقادیر رم دقیقاً روی ۱، ۲ و ۴ گیگابایت استانداردسازی می‌شوند).
   - از دیسک مجازی ۲۵ گیگابایتی، نصاب اوبونتو سرور به‌صورت پیش‌فرض با ساختار LVM مقدار `11.5G` به پارتیشن ریشه (`/`)، مقدار `2G` به `/boot` و `2G` به Swap اختصاص داده است.

4. **تأثیر مکانیکی بودن هارد میزبان (HDD):**
   لپ‌تاپ میزبان دارای هارد مکانیکی (`WDC WD10SPZX`) است. در فاز ۳ و تحت فشار حافظه (تست رم ۱ گیگابایتی)، تأخیر بالای دیسک مکانیکی در کنار سربار I/O دیسک مجازی باعث می‌شود اثر Swap و Thrashing به‌شکل بسیار ملموس‌تری در داده‌ها و نمودارها دیده شود.

---

## فاز ۲: طراحی برنامه‌های اختصاصی و اسکریپت اتوماسیون

1. **طراحی برنامه `src/cpu_workload.cpp` (بار سنگین پردازنده):**
   - با C++17 استاندارد (`<thread>`) و کاملاً Cross-Platform نوشته شده تا بدون تغییر روی ویندوز (Host) و اوبونتو (Guest) با خانواده کامپایلر GCC/MinGW کامپایل و عادلانه مقایسه شود.
   - استفاده از آرایه یک‌بعدی پیوسته و ترتیب حلقه `i-k-j` باعث دسترسی ترتیبی و دوست‌دار کش می‌شود تا بار واقعاً CPU-bound بماند.
   - تقسیم سطرها بین نخ‌ها به‌صورت Lock-Free (بدون Mutex) انجام شده و چاپ `CHECKSUM` در انتها مانع Dead-Code Elimination در سطح `-O2` می‌شود.
   - در تست کالیبراسیون روی ۲ هسته مجازی (`N=1200`)، زمان از `1.6743s` (تک‌نخی) به `0.8847s` (دونخی) کاهش یافت که معادل سرعت‌افزایی ۱.۸۹ برابری (۹۴.۶٪ مقیاس‌پذیری ایده‌آل) است.

2. **طراحی برنامه `src/mem_workload.cpp` و مشاهدات کلیدی VMM:**
   - زمان مقداردهی اولیه (`INIT_SEC`) از زمان دسترسی مکرر (`ACCESS_SEC`) تفکیک شده تا هزینه Demand Paging از هزینه پیمایش حافظه جدا شود.
   - الگوی `seq` پهنای باند حافظه و Prefetcher را می‌سنجد، اما الگوی `strided` با گام هم‌اول (Coprime) و پرش بیش از ۴ مگابایت در هر دسترسی، تمام صفحات ۴ کیلوبایتی را لمس کرده، TLB را سرریز و ترجمه دو مرحله‌ای آدرس (Guest Page Table + Host EPT) را درگیر می‌کند.
   - در تست ۵۱۲ مگابایتی، تأخیر هر عملیات (`NS_PER_OP`) در حالت `strided` (`45.02 ns`) حدود ۴.۵ برابر کندتر از حالت `seq` (`10.04 ns`) بود. همچنین `INIT_SEC` در اجرای اول (`1.01s`) حدود ۲.۷ برابر کندتر از اجرای دوم (`0.38s`) بود که ناشی از نگاشت اولیه صفحات در جدول EPT هایپروایزر (EPT Violation / VM Exit) در بار اول است.

3. **اسکریپت اتوماسیون (`scripts/benchmark.py`) و تأیید عددی Demand Paging:**
   - برای ثبت دقیق شاخص‌های هسته از `/usr/bin/time -v` و برای ثبت واقعی Swap (به‌جای فیلد صفر `Swaps` در خروجی `time`) از تفاضل `pswpin` و `pswpout` در `/proc/vmstat` استفاده شد.
   - قابلیت `--drop-caches` برای یکسان‌سازی شرایط حافظه پیش از اجرا و دو اسکریپت کوتاه `run_cpu.sh` و `run_mem.sh` برای سهولت آزمایش‌ها و دموی زنده ساخته شدند.
   - در تست ۵۱۲ مگابایتی، ثبت `131,217` خطای Minor Page Fault دقیقاً معادل تعداد صفحات ۴ کیلوبایتی بافر (`512MB / 4KB = 131,072`) به‌علاوه سربار اندک برنامه است که عملکرد واقعی Demand Paging را تأیید می‌کند.

</div>

## Phase 3: Resource Allocation Findings & Critical Safety Warnings
### Series A (CPU Allocation: 1, 2, 4 vCPUs | Fixed RAM: 1536 MB)
- 1 vCPU -> 2 vCPUs -> 4 vCPUs (matching thread count): 2.13s (99% CPU) -> 1.17s (197% CPU, 1.82x) -> 0.68s (384% CPU, 3.11x).
- Thread oversubscription (vcpu2_t4): 4 threads on 2 vCPUs ran 18% slower than 2 threads (1.38s vs 1.17s) with 2.3x higher StdDev due to context switching, cache pollution, and join straggler effects.
- Host scheduling contention (4 vCPUs = all 4 physical host cores): 1-thread and 2-thread runs showed higher latency and variance (vcpu4_t2 StdDev jumped to 0.16s) due to Windows host contention, two-level scheduling migration (cold cache), and multi-core Turbo/Thermal limits.

### Series B (RAM Allocation: 2048, 1536, 1024 MB | Fixed CPU: 2 vCPUs)
- Memory Cliff & Thrashing (seq 1050 MB, 2 passes): 2048 MB (0.98s, 0 swap) and 1536 MB (0.97s, 0 swap) performed identically; dropping to 1024 MB caused a 78x total slowdown (76.33s) and 200x per-op latency jump (10.39 -> 2075.75 ns/op).
- I/O Wait collapse: CPU utilization dropped from 72%-89% down to 5.7% under 1 GB RAM because ~94% of execution time was spent waiting on mechanical HDD swap I/O (~2.05 GB swap-in + ~2.36 GB swap-out per run; ~7.9 pages per major fault confirming Linux swap readahead).
- Physical RSS ceiling: Max RSS capped at 768.5 MB (out of 961 MiB guest RAM), confirming continuous page eviction/thrashing.
- EPT first-touch overhead & VMM Semantic Gap: First run after a fresh VM boot consistently showed extra initialization overhead (e.g., 1.58s vs 0.67s on seq1050; 0.43s vs 0.20s on strided512 when run first) due to on-demand host allocation and initial EPT mapping; subsequent runs stayed fast and Windows Task Manager RAM remained elevated because VBox retains allocated guest pages until poweroff.
- Control test (strided 512 MB): Per-op latency remained ~25-38 ns/op across all three RAM tiers with zero swap, confirming total VM RAM does not impact TLB/EPT latency while the working set fits in memory.

### [WARNING] Critical Hardware Safety Rules (HDD & 8 GB Host RAM)
- [WARNING 1 - Never Run Large Strided Workload Under Swap on HDD]: Under 1024 MB VM RAM, NEVER run mem_workload with `strided` pattern at >= 1000 MB. Random 4 MB jumps defeat Linux swap readahead and cause severe mechanical HDD seek thrashing that can freeze the system for tens of minutes. Always use `seq` (max 2 passes) for swap/thrashing demos, and limit `strided` to <= 512 MB (in-RAM control test).
- [WARNING 2 - Host RAM Ceiling]: On this 8 GB RAM Windows host, keep VM RAM <= 2048 MB during heavy benchmarks so the Windows host itself never enters swap thrashing on the HDD.
