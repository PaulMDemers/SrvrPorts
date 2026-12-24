// Cross-component checks for the static SDK. Use an ordinary hosted main.
#include <atomic>
#include <charconv>
#include <chrono>
#include <cerrno>
#include <semaphore.h>
#include <malloc.h>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cxxabi.h>
#include <future>
#include <memory>
#include <mutex>
#include <new>
#include <regex>
#include <shared_mutex>
#include <sstream>
#include <thread>
#include <sys/mman.h>
#include <unistd.h>

using namespace std::chrono_literals;
static void check(bool ok, const char* step) {
    if (!ok) {
        std::fprintf(stderr, "sdkprobe: failed %s\n", step);
        std::abort();
    }
}

extern "C" int __cxa_atexit(void (*)(void*), void*, void*);
extern "C" void __cxa_finalize(void*);
static int pending;
static void count_down(void* p) {
    check(*static_cast<int*>(p) == --pending, "global destructor order");
}

static int recoveries;
static void exhausted() {
    ++recoveries;
    std::set_new_handler(nullptr);
}

static void lifetime() {
    int token, ids[300];
    for (int& id : ids) {
        id = pending++;
        check(!__cxa_atexit(count_down, &id, &token), "destructor registration");
    }
    __cxa_finalize(&token);
    check(!pending, "missing destructor");
    struct alignas(128) Block { int value; };
    std::unique_ptr<Block> blocks[96];
    for (auto& block : blocks) {
        block.reset(new (std::nothrow) Block{42});
        check(block && block->value == 42 &&
              reinterpret_cast<uintptr_t>(block.get()) % 128 == 0, "aligned allocation");
    }
    void* buffer = nullptr;
    check(!posix_memalign(&buffer, 256, 127) && malloc_usable_size(buffer) >= 127,
          "aligned size");
    std::memset(buffer, 0xab, 127);
    buffer = std::realloc(buffer, 1024);
    check(buffer && static_cast<unsigned char*>(buffer)[126] == 0xab, "aligned resize");
    std::free(buffer);
    auto previous = std::set_new_handler(exhausted);
    volatile size_t huge = SIZE_MAX;
    void* impossible = ::operator new(huge, std::nothrow);
    std::set_new_handler(previous);
    check(!impossible && recoveries == 1, "allocation failure");
    int status;
    char* name = abi::__cxa_demangle("_Z3fooi", nullptr, nullptr, &status);
    check(status == 0 && name && !std::strcmp(name, "foo(int)"), "demangle");
    std::free(name);
}

// Checking from the destructor detects reversed ordering even on one CPU,
// where the waiter might not run until after the worker has exited.
struct ExitCheck {
    std::shared_future<int>* result;
    std::atomic<bool>* done;
    ~ExitCheck() {
        check(result->wait_for(0s) == std::future_status::timeout, "early future");
        done->store(true);
    }
};

static void decommit_pages() {
    constexpr size_t page = 4096;
    constexpr int flags = MAP_PRIVATE | MAP_ANONYMOUS;
    auto* pages = static_cast<unsigned char*>(
        mmap(nullptr, 3 * page, PROT_READ | PROT_WRITE, flags, -1, 0));
    check(pages != MAP_FAILED, "anonymous pages");
    std::memset(pages, 42, 3 * page);
    auto* middle = pages + page;
    check(mmap(middle, page, PROT_NONE, flags | MAP_FIXED, -1, 0) == middle, "decommit");
    check(mmap(middle, page, PROT_READ, flags | MAP_FIXED, -1, 0) == MAP_FAILED,
          "reservation retained");
    check(mprotect(middle, page, PROT_READ | PROT_WRITE) == 0, "recommit");
    for (size_t i = 0; i < page; ++i) {
        check(middle[i] == 0 && pages[i] == 42 && pages[2 * page + i] == 42, "decommit bounds");
    }
    check(munmap(pages, 3 * page) == 0, "release pages");
}

static void timed_semaphore() {
    check(sysconf(_SC_PHYS_PAGES) > 0, "physical page count");
    sem_t sem;
    check(sem_init(&sem, 0, 1) == 0, "semaphore init");
    timespec deadline{};
    check(sem_timedwait(&sem, &deadline) == 0, "immediate semaphore");
    check(sem_timedwait(&sem, &deadline) == -1 && errno == ETIMEDOUT, "expired semaphore");
    deadline.tv_nsec = 1000000000L;
    check(sem_timedwait(&sem, &deadline) == -1 && errno == EINVAL, "invalid deadline");
    check(clock_gettime(CLOCK_REALTIME, &deadline) == 0, "semaphore clock");
    deadline.tv_sec += 5;
    std::thread producer([&] {
        std::this_thread::sleep_for(10ms);
        check(sem_post(&sem) == 0, "semaphore post");
    });
    check(sem_timedwait(&sem, &deadline) == 0, "semaphore wake");
    producer.join();
    check(sem_destroy(&sem) == 0, "semaphore destroy");
}

static void threading() {
    const long processors = sysconf(_SC_NPROCESSORS_ONLN);
    check(processors > 0 && std::thread::hardware_concurrency() == static_cast<unsigned>(processors),
          "hardware concurrency");
    auto parent = std::this_thread::get_id();
    std::promise<int> promise;
    auto result = promise.get_future().share();
    std::atomic<bool> done{false};
    std::atomic<int> phase{0};
    std::mutex mutex;
    std::condition_variable cv;
    bool leaving = false;
    std::thread worker([&] {
        check(std::this_thread::get_id() != parent, "worker identity");
        thread_local ExitCheck on_exit{&result, &done};
        (void)on_exit;
        phase.store(1);
        phase.notify_one();
        phase.wait(1);
        promise.set_value_at_thread_exit(42);
        std::unique_lock lock(mutex);
        leaving = true;
        std::notify_all_at_thread_exit(cv, std::move(lock));
    });
    phase.wait(0);
    std::unique_lock lock(mutex);
    phase.store(2);
    phase.notify_one();
    check(cv.wait_for(lock, 5s, [&]{ return leaving; }) && done.load(), "thread exit");
    lock.unlock();
    check(result.wait_for(5s) == std::future_status::ready && result.get() == 42, "promise");
    worker.join();
    std::shared_mutex rw;
    { std::shared_lock read(rw); }
    check(rw.try_lock(), "shared mutex");
    rw.unlock();
    std::recursive_mutex recursive;
    std::lock_guard first(recursive);
    std::lock_guard second(recursive);
}

int main() {
    lifetime();
    std::puts("sdkprobe: lifetime ok");
    decommit_pages();
    timed_semaphore();
    threading();
    std::puts("sdkprobe: threading ok");
    auto start = std::chrono::steady_clock::now();
    std::this_thread::sleep_for(10ms);
    check(std::chrono::steady_clock::now() > start, "steady clock");
    check(std::chrono::system_clock::now().time_since_epoch() > 0s, "wall clock");
    char buffer[64];
    auto encoded = std::to_chars(buffer, buffer + sizeof buffer, 42.25);
    double decoded = 0;
    auto parsed = std::from_chars(buffer, encoded.ptr, decoded);
    check(encoded.ec == std::errc{} && parsed.ec == std::errc{} &&
          parsed.ptr == encoded.ptr && decoded == 42.25, "floating charconv");
    std::ostringstream stream;
    stream << "value=" << 42;
    check(stream.str() == "value=42", "stringstream");
    check(std::regex_match("v24", std::regex("v[0-9]+")), "regex");
    std::puts("sdkprobe: ok");
}
