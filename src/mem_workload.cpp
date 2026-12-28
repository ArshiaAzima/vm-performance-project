#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>

int main(int argc, char* argv[]) {
    if (argc < 4) {
        std::cerr << "Usage: " << argv[0] << " <size_mb> <seq|strided> <passes>\n";
        return 1;
    }

    const int size_mb = std::atoi(argv[1]);
    const std::string pattern = argv[2];
    const int passes = std::atoi(argv[3]);

    if (size_mb <= 0 || passes <= 0 || (pattern != "seq" && pattern != "strided")) {
        std::cerr << "Error: size_mb > 0, passes > 0, pattern must be 'seq' or 'strided'.\n";
        return 1;
    }

    constexpr size_t PAGE_SIZE = 4096;
    constexpr size_t CACHE_LINE = 64;
    const size_t total_bytes = static_cast<size_t>(size_mb) * 1024ULL * 1024ULL;
    const size_t num_pages = total_bytes / PAGE_SIZE;

    // Phase 1: Allocate and touch every page (triggers demand paging / minor page faults)
    auto t0 = std::chrono::steady_clock::now();
    std::vector<uint8_t> buffer(total_bytes, 1);
    auto t1 = std::chrono::steady_clock::now();

    uint64_t checksum = 0;
    uint64_t ops = 0;

    // Phase 2: Repeated memory access using selected pattern
    if (pattern == "seq") {
        // Sequential sweep across every 64-byte cache line (stresses memory bandwidth)
        for (int p = 0; p < passes; ++p) {
            for (size_t offset = 0; offset < total_bytes; offset += CACHE_LINE) {
                uint8_t val = static_cast<uint8_t>(buffer[offset] + 1);
                buffer[offset] = val;
                checksum += val;
                ++ops;
            }
        }
    } else {
        // Page-crossing coprime stride (visits every 4KB page once per pass; stresses TLB & EPT)
        size_t page_step = 1009; // ~4 MB jump per access
        if (page_step >= num_pages) {
            page_step = (num_pages > 3) ? (num_pages / 3) : 1;
        }
        while (std::gcd(page_step, num_pages) != 1) {
            ++page_step;
            if (page_step >= num_pages) {
                page_step = 1;
            }
        }

        for (int p = 0; p < passes; ++p) {
            size_t page_idx = (static_cast<size_t>(p) * 17ULL) % num_pages;
            for (size_t i = 0; i < num_pages; ++i) {
                // Vary cache-line offset inside each page to avoid cache-set aliasing
                size_t byte_in_page = ((page_idx * 7ULL) & 63ULL) * CACHE_LINE;
                size_t offset = page_idx * PAGE_SIZE + byte_in_page;
                uint8_t val = static_cast<uint8_t>(buffer[offset] + 1);
                buffer[offset] = val;
                checksum += val;
                ++ops;

                page_idx += page_step;
                if (page_idx >= num_pages) {
                    page_idx -= num_pages;
                }
            }
        }
    }

    auto t2 = std::chrono::steady_clock::now();

    double init_sec = std::chrono::duration<double>(t1 - t0).count();
    double access_sec = std::chrono::duration<double>(t2 - t1).count();
    double total_sec = std::chrono::duration<double>(t2 - t0).count();
    double ns_per_op = (access_sec * 1e9) / static_cast<double>(ops);

    std::cout << std::fixed << std::setprecision(4);
    std::cout << "WORKLOAD=MEM"
              << " SIZE_MB=" << size_mb
              << " PATTERN=" << pattern
              << " PASSES=" << passes
              << " INIT_SEC=" << init_sec
              << " ACCESS_SEC=" << access_sec
              << " TOTAL_SEC=" << total_sec
              << " OPS=" << ops
              << " NS_PER_OP=" << ns_per_op
              << " CHECKSUM=" << checksum << "\n";

    return 0;
}
