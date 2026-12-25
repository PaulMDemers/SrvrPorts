// Exercise the installed headers, both C++ runtimes and static constructors.
#include <algorithm>
#include <atomic>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <map>
#include <memory>
#include <numeric>
#include <regex>
#include <sstream>
#include <stdexcept>
#include <thread>
#include <vector>

struct Base { virtual ~Base() = default; };
struct Derived : Base { int answer = 42; };
struct Cleanup { int& state; ~Cleanup() { state = 42; } };
thread_local int local = 7;

__attribute__((noinline)) static void raise_error(int& state) {
    Cleanup guard{state};
    throw std::runtime_error("caught");
}

int main() {
    std::vector<int> values{3, 2, 1};
    std::sort(values.begin(), values.end());
    std::map<std::string, int> m{{"sum", std::accumulate(values.begin(), values.end(), 0)}};
    std::unique_ptr<Base> p = std::make_unique<Derived>();
    if (dynamic_cast<Derived&>(*p).answer != 42 || m.at("sum") != 6) return 1;
    std::cout << "GCC14_RTTI_OK" << std::endl;
    int state = 0;
    try {
        raise_error(state);
        return 2;
    } catch (const std::exception& e) {
        if (std::string(e.what()) != "caught" || state != 42) return 3;
    }
    std::cout << "GCC14_UNWIND_OK" << std::endl;
    std::ostringstream output;
    output << "sum=" << m.at("sum");
    if (!std::regex_match(output.str(), std::regex("sum=[0-9]"))) return 4;
    namespace fs = std::filesystem;
    auto path = fs::path(".") / "libstdcxx-test.txt";
    { std::ofstream f(path); f << output.str(); if (!f) return 5; }
    std::string result;
    { std::ifstream f(path); std::getline(f, result); }
    if (result != "sum=6" || fs::file_size(path) != 5 || !fs::remove(path)) return 6;
    std::cout << "GCC14_STREAMS_OK" << std::endl;
    std::promise<int> promise;
    auto future = promise.get_future();
    std::atomic<int> flag{0};
    local = 42;
    std::thread worker([&] {
        int value = local;
        local = 9;
        flag.store(1);
        promise.set_value(value);
    });
    worker.join();
    if (!flag.load() || local != 42 || future.get() != 7) return 7;
    std::cout << "GCC14_THREADS_OK" << std::endl;
}
