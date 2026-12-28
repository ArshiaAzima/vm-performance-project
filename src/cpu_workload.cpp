#include <chrono>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <thread>
#include <vector>

// Compute rows [start_row, end_row) of C = A * B using cache-friendly i-k-j order
void multiply_worker(const std::vector<double>& A,
                     const std::vector<double>& B,
                     std::vector<double>& C,
                     int N, int start_row, int end_row) {
    for (int i = start_row; i < end_row; ++i) {
        const int row_offset = i * N;
        for (int k = 0; k < N; ++k) {
            const double a_ik = A[row_offset + k];
            const int b_row_offset = k * N;
            for (int j = 0; j < N; ++j) {
                C[row_offset + j] += a_ik * B[b_row_offset + j];
            }
        }
    }
}

int main(int argc, char* argv[]) {
    if (argc < 3) {
        std::cerr << "Usage: " << argv[0] << " <num_threads> <matrix_size>\n";
        return 1;
    }

    int num_threads = std::atoi(argv[1]);
    int N = std::atoi(argv[2]);

    if (num_threads <= 0 || N <= 0) {
        std::cerr << "Error: num_threads and matrix_size must be positive integers.\n";
        return 1;
    }

    // Flat contiguous 1D arrays for predictable cache behavior
    const size_t total_elems = static_cast<size_t>(N) * static_cast<size_t>(N);
    std::vector<double> A(total_elems);
    std::vector<double> B(total_elems);
    std::vector<double> C(total_elems, 0.0);

    // Deterministic initialization (no RNG overhead or run-to-run variance)
    for (size_t idx = 0; idx < total_elems; ++idx) {
        A[idx] = static_cast<double>((idx % 97) + 1) * 0.01;
        B[idx] = static_cast<double>((idx % 89) + 1) * 0.01;
    }

    auto start_time = std::chrono::steady_clock::now();

    std::vector<std::thread> threads;
    threads.reserve(num_threads);

    int base_rows = N / num_threads;
    int remainder = N % num_threads;
    int current_row = 0;

    for (int t = 0; t < num_threads; ++t) {
        int rows_for_t = base_rows + (t < remainder ? 1 : 0);
        int next_row = current_row + rows_for_t;
        threads.emplace_back(multiply_worker,
                             std::cref(A), std::cref(B), std::ref(C),
                             N, current_row, next_row);
        current_row = next_row;
    }

    for (auto& th : threads) {
        th.join();
    }

    auto end_time = std::chrono::steady_clock::now();
    std::chrono::duration<double> elapsed = end_time - start_time;

    // Checksum prevents dead-code elimination and verifies deterministic output
    double checksum = C[0] + C[total_elems / 2] + C[total_elems - 1];

    std::cout << std::fixed << std::setprecision(4);
    std::cout << "WORKLOAD=CPU"
              << " THREADS=" << num_threads
              << " SIZE=" << N
              << " TIME_SEC=" << elapsed.count()
              << " CHECKSUM=" << checksum << "\n";

    return 0;
}
