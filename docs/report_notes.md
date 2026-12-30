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
---

## فاز ۳: یافته‌های آزمایش‌های تخصیص منابع و هشدارهای ایمنی

### سری A (تخصیص CPU: تعداد ۱، ۲ و ۴ هسته مجازی با رم ثابت `1536 MB` و ماتریس `1500×1500`)
* **مقیاس‌پذیری با افزایش هسته (تطابق تعداد نخ با تعداد هسته مجازی):** با افزایش هم‌زمان هسته و نخ از ۱ به ۲ و سپس ۴، میانگین زمان اجرا از `2.13` ثانیه (مصرف پردازنده `98.8%`) به `1.17` ثانیه (مصرف `196.6%` و سرعت‌افزایی `1.82` برابر با راندمان `91%`) و در نهایت به `0.68` ثانیه (مصرف `383.8%` و سرعت‌افزایی `3.11` برابر با راندمان `78%`) کاهش یافت.
* **افت کارایی بر اثر بیش‌تخصیصی نخ (`vcpu2_t4` در مقایسه با `vcpu2_t2`):** اجرای ۴ نخ روی ۲ هسته مجازی باعث `18%` کندی بیشتر (`1.38` ثانیه در برابر `1.17` ثانیه) و افزایش `2.3` برابری انحراف معیار شد؛ دلیل این افت، سربار تعویض زمینه (Context Switch)، آلودگی کش L1/L2 و انتظار برای آخرین نخ در مرحله پایان (Join) است.
* **رقابت زمان‌بندی میزبان در حالت ۴ هسته (`4 vCPU` برابر با کل هسته‌های فیزیکی لپ‌تاپ):** در اجراهای ۱ نخی و ۲ نخی روی ۴ هسته مجازی، زمان اجرا و نوسان افزایش یافت (انحراف معیار `vcpu4_t2` حدود ۵ برابر شد و به `0.16` ثانیه رسید و اجرای اول تا `1.59` ثانیه بالا رفت). دلیل این رفتار، نداشتن هسته آزاد اختصاصی برای ویندوز و VirtualBox، جابه‌جایی نخ بین هسته‌ها در زمان‌بندی دولایه (سرد شدن کش L1/L2) و کاهش سقف فرکانس توربو هنگام فعال شدن هر ۴ هسته است.

### سری B (تخصیص RAM: پله‌های `2048`، `1536` و `1024 MB` با `2 vCPU` ثابت و `--drop-caches`)
* **پرتگاه غیرخطی حافظه و Thrashing (آزمایش `seq 1050 MB` با ۲ دور):** کاهش رم از `2048 MB` (میانگین `0.98` ثانیه، بدون Swap) به `1536 MB` (میانگین `0.97` ثانیه، بدون Swap) هیچ افتی ایجاد نکرد؛ اما کاهش به `1024 MB` باعث جهش ناگهانی `78` برابری زمان اجرا به `76.33` ثانیه و جهش حدود `200` برابری تأخیر هر دسترسی (از `10.39` به `2075.75` نانوثانیه) شد.
* **سقوط مصرف پردازنده به `5.7%` (قفل شدن روی I/O Wait):** در پله ۱ گیگابایت، مصرف CPU از بازه `72%` تا `89%` به `5.7%` سقوط کرد؛ زیرا بیش از `94%` زمان اجرا صرف انتظار برای خواندن و نوشتن صفحات روی هارد مکانیکی (HDD) شد (به‌طور میانگین `537,050` صفحه خوانده‌شده معادل `2.05 GB` و `618,461` صفحه نوشته‌شده معادل `2.36 GB`، یعنی حدود `4.4 GB` ترافیک Swap در هر اجرا).
* **تأیید تجربی مکانیزم Swap Readahead لینوکس:** تقسیم میانگین صفحات `swap_in` بر میانگین `Major Page Fault` (عدد `537,050` تقسیم بر `67,845`) برابر با `7.9` است؛ این نشان می‌دهد کرنل لینوکس در هر خطای صفحه اصلی حدود ۸ صفحه متوالی را به‌صورت پیش‌دستانه از دیسک خوانده است.
* **سقف فیزیکی `Max RSS` و اثبات Thrashing:** با وجود ثابت بودن حجم درخواستی برنامه (`1050 MB`)، مقدار `Max RSS` در پله ۱ گیگابایت از `1053.5 MB` به `768.5 MB` محدود شد؛ زیرا از کل رم قابل استفاده مهمان (`961 MiB`) حدود `193 MB` در اختیار کرنل و سرویس SSH است و باقی‌مانده (`285 MB`) مدام بین رم و دیسک جابه‌جا می‌شود.
* **سربار اولیه نگاشت EPT و شکاف معنایی (VMM Semantic Gap):** در اولین اجرای پس از هر بوت جدید VM، زمان اجرا به‌طور معناداری بیشتر از اجراهای دوم و سوم بود (`1.58` در برابر `0.67` ثانیه در `seq1050` و `0.43` در برابر `0.20` ثانیه در `strided512` وقتی اول اجرا شد)؛ دلیل آن تخصیص درخواستی صفحات از میزبان و ثبت اولیه در جدول EPT است. پس از پایان برنامه نیز به دلیل شکاف معنایی VMM، رم ویندوز در Task Manager تا زمان خاموش شدن کامل VM بالا باقی می‌ماند.
* **آزمایش کنترل `strided 512 MB`:** تأخیر هر دسترسی در هر سه پله رم در بازه `25` تا `38` نانوثانیه و با `Swap = 0` باقی ماند؛ این ثابت می‌کند تا زمانی که مجموعه کاری در رم جا می‌شود، کاهش کل رم VM اثری بر سرعت ترجمه آدرس (TLB و EPT) ندارد.

* **توجیه مهندسی انتخاب پله‌های رم (`2048`، `1536` و `1024 MB` به جای `4`، `2` و `1 GB`):** به دلیل مصرف پایه حدود `4.1` تا `4.7 GB` سیستم‌عامل میزبان و وجود هارد مکانیکی (HDD)، اختصاص `4 GB` رم به VM باعث Swap شدن خود ویندوز و آلودگی اندازه‌گیری می‌شد؛ انتخاب این سه پله در برابر بافر `1050 MB` همان پرتگاه غیرخطی حافظه و Thrashing واقعی را بدون تداخل میزبان ثبت کرد.

### هشدارهای ایمنی سخت‌افزاری (حیاتی برای HDD و رم `8 GB` میزبان)
* **هشدار ۱ (ممنوعیت اجرای الگوی `strided` حجیم در وضعیت Swap روی HDD):** روی رم `1024 MB` هرگز برنامه `mem_workload` را با الگوی `strided` و حجم `1000 MB` یا بیشتر اجرا نکنید. پرش‌های ۴ مگابایتی، پیش‌خوانی ترتیبی Swap لینوکس را بی‌اثر کرده و باعث قفل شدن هارد مکانیکی برای ده‌ها دقیقه می‌شود. برای نمایش Swap و Thrashing فقط از الگوی `seq` (حداکثر ۲ دور) استفاده کنید و الگوی `strided` را به حجم حداکثر `512 MB` محدود نگه دارید.
* **هشدار ۲ (سقف رم ماشین مجازی روی میزبان `8 GB`):** برای جلوگیری از Swap شدن خود سیستم‌عامل میزبان (ویندوز) روی هارد مکانیکی، در تمام آزمایش‌های سنگین سقف رم ماشین مجازی را حداکثر `2048 MB` نگه دارید.

---

## فاز ۴: یافته‌های رقابت منابع (Resource Contention) و جداسازی (Isolation)
پیکربندی ثابت همه آزمایش‌ها: `2 vCPU`، رم `1536 MB`، `5` تکرار برای هر سناریو.

### بخش ۱: محدودسازی سهم پردازنده توسط VMM (`Execution Cap = 50%`) و رقابت CPU میزبان
* **مبنای تمیز CPU (`p4_cpu_base` با `Cap = 100%`):** میانگین `1.2946` ثانیه (انحراف معیار `0.1442`)، مصرف `CPU = 194.8%` و `steal = 0.0%`.
* **سقف سخت پردازنده (`p4_cpu_cap50` با `Cap = 50%`):** زمان اجرا به `2.4130` ثانیه (`1.86` برابر کندتر) رسید و انحراف معیار به `0.0440` ثانیه کاهش یافت؛ این اثربخشی VMM در مهار مصرف خروجی یک VM را نشان می‌دهد.
* **رقابت CPU با میزبان (`p4_cpu_host_contention` با `8` کارگر پایتون روی ویندوز):** زمان اجرا به `4.6188` ثانیه (`3.57` برابر کندتر) و انحراف معیار به `0.2367` ثانیه جهش کرد؛ یعنی حدود `72%` توان مؤثر پردازنده در صف زمان‌بند میزبان و افت توربو از دست رفت.
* **شکاف معنایی VMM در `Steal Time`:** در هر دو حالت `Cap 50%` (از دست رفتن `~46%` زمان) و رقابت میزبان (`~72%` زمان)، اوبونتو همچنان `steal = 0.0%` و `CPU` بالای `183%` گزارش کرد؛ زیرا VirtualBox روی ویندوز توقف‌های سمت میزبان را با سیگنال پاراویرچوال به کرنل مهمان اعلام نمی‌کند.

### بخش ۲: رقابت حافظه، پهنای باند رم و کش سطح آخر (`LLC`)
* **الگوی ترتیبی (`seq 512 MB` با `5` دور):** زمان اجرا از `0.6268` به `2.7501` ثانیه (`4.39` برابر کندتر) و تأخیر دسترسی از `9.70` به `50.91` نانوثانیه (`5.25` برابر کندتر؛ افت حدود `81%` پهنای باند مؤثر) رسید.
* **الگوی پرشی (`strided 512 MB` با `20` دور):** زمان اجرا از `0.2210` به `0.9652` ثانیه (`4.37` برابر کندتر) و تأخیر از `30.29` (پایدار `~22`) به `177.70` نانوثانیه (`5.87` تا `8` برابر کندتر با نوسان `±37.05 ns`) جهش کرد؛ دلیل اصلی آن تخلیه مداوم کش اشتراکی `8 MB L3` و کند شدن پیمایش جداول `Guest PT` و `Host EPT` روی باس شلوغ رم است.
* **تفکیک جداسازی فضای آدرس از جداسازی کارایی:** در هر دو تست حافظه، `MaxRSS = 515.5 MB`، `Minor PF ≈ 131,210`، `Major PF = 8` و `Swap = 0` بدون تغییر ماندند (تضمین کامل جداسازی فضای آدرس)، اما کارایی بیش از `4.4` تا `5.9` برابر افت کرد (عدم جداسازی کامل کارایی روی منابع سخت‌افزاری مشترک).
* **تفاوت `Memory Stall` با `I/O Wait`:** برخلاف Swap فاز ۳ که مصرف CPU به `5.7%` سقوط کرد، در رقابت رم مصرف CPU به `96.6%` رسید؛ زیرا هسته پردازنده هنگام انتظار برای کنترلر رم متوقف می‌ماند اما از زمان‌بند خارج نمی‌شود.

</div>

---

## Phase 5: Host vs. Guest Performance & Resource Visibility Comparison

### 1. Methodology & Experimental Controls (Non-Virtualization Confounders)
- **Native Compiler & Avoiding Nested Virtualization:** Compiled identical `cpu_workload.cpp` and `mem_workload.cpp` natively on Windows 10 Pro Lite using `MinGW-w64 GCC 16.2.0 (UCRT/POSIX)` with identical flags (`-O2 -std=c++17`), explicitly avoiding `WSL2` (which runs inside a Hyper-V VM and would invalidate a bare-metal baseline).
- **Compiler/Runtime Difference Acknowledged:** Ubuntu Guest used `GCC 13.3.0 (glibc)` whereas Windows Host used `GCC 16.2.0 (UCRT)` — documented as a real-world non-virtualization factor.
- **Windows 10 Lite Monitoring (`psutil 7.2.2`):** Used Python `psutil` instead of Windows Performance Counters (which may be stripped in Lite builds).
- **Cross-OS Metric Alignment:** `host_benchmark.py` recorded both `ProcCPU` (sum of user+sys time / wall time, matching Linux `/usr/bin/time -v` `%CPU` scale) alongside `HostCPU`, and used `peak_wset` (Windows kernel Peak Working Set) to match Linux `MaxRSS` (`55.1 MB` CPU and `515.3–515.4 MB` MEM on both OSes).

### 2. Dimension 1: Native Host vs. Guest VM Execution (`data/phase5_host_native.csv`, 25 runs)
- **CPU 1-Thread (`1500x1500`):** Host `2.0880 +/- 0.1593s` vs Guest (`1 vCPU`) `2.1288 +/- 0.0541s` -> **`+2.0%` overhead** (near-native under Intel VT-x).
- **CPU 2-Thread (`1500x1500`):** Host `1.1103 +/- 0.0302s` vs Guest (`2 vCPU`, Phase 3) `1.1684 +/- 0.0343s` -> **`+5.2%` overhead**.
- **CPU 4-Thread (`1500x1500`):** Host `1.0897 +/- 0.0541s` (`ProcCPU 364.6%`, `HostCPU 61.8%`) vs Guest (`4 vCPU`) **`0.6841 +/- 0.0593s`** (`0.63x` — Guest faster!). Proves that Host/Guest gaps are NOT purely virtualization overhead: consecutive back-to-back native runs pushed the 15W TDP laptop CPU (`i7-8565U`) into sustained power/thermal throttling (`PL1`), compounded by ~11% Windows background CPU noise (`HostCPU 23.4%` vs `12.5%` theoretical during 1T) and SMT scheduling contention.
- **Memory Sequential (`512 MB seq, 5 passes`):** Host `0.4838s` (`9.43 +/- 0.19 ns/op`) vs Guest `0.6268s` (`9.70 +/- 0.31 ns/op`) -> **`+2.9%` access latency overhead** (total time gap mostly due to `--drop-caches` and `INIT_SEC` EPT population).
- **Memory Strided (`512 MB strided, 20 passes`):** Host `0.1262s` (`16.95 ns/op`, steady `~15.4 ns/op`) vs Guest `0.2210s` (`30.29 ns/op`, steady `~22.1 ns/op`) -> **`+43%` to `+79%` latency overhead** — pure hardware virtualization cost from 2D page-table walks (`Guest PT x Host EPT`) on every TLB miss.

### 3. Dimension 2: Synchronized Host vs. Guest Resource Reporting (`phase5_host_monitor.csv` & `phase5_guest_monitor.csv`)
- **CPU Scale & VMM Overhead (`VirtualBoxVM.exe`):**
  - During 2-thread `cpu_active`: Guest reported `100.0%` (2/2 vCPUs), while Host reported `25.5%` on total 8-logical-CPU scale (`2/8 = 25%`) and `204.1%` raw process CPU (`+4.1%` VMM helper/timer/VM-Exit overhead).
  - During 1-thread `mem_active`: Guest reported `50.0%` (max `51.9%`), while Host reported `12.3–13.1%` host-scale and up to `111.2%` raw process CPU (`+11.2%` VMM overhead during EPT page mapping).
- **Ring-0 Kernel Allocation (`VBoxSup.sys`) vs. Process Monitors:** During `mem_active`, Guest RAM jumped `+503.4 MB` (`324.9 -> 828.3 MB`) and total Windows `HostRAM` jumped identically by `+502.9 MB` (`5854.0 -> 6356.9 MB`), yet `VirtualBoxVM.exe` process RSS/Private remained completely flat (`132.1 / 88.6 MB`) because VirtualBox allocates guest physical RAM in Ring-0 driver-locked kernel memory invisible to process-level monitors.
- **VMM Semantic Gap (Post-Workload Retention):** In `idle_after`, Guest RAM immediately returned to baseline (`329.6 MB`, `+4.7 MB`), while Windows `HostRAM` remained elevated at `6142.6 MB` avg (`+288.6 MB` above `idle_before`), confirming that freeing guest memory does not automatically release host-mapped pages back to Windows without memory ballooning (the partial dip from `6356.9` to `6142.6 MB` reflects Windows' own memory compression/trimming of background host apps, not VMM page reclamation).
