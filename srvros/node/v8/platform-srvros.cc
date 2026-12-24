// SrvrOS uses V8's POSIX implementation for threads, clocks and virtual memory.
#include <execinfo.h>
#include <ostream>

#include "src/base/debug/stack_trace.h"
#include "src/base/platform/platform-posix.h"
#include "src/base/platform/platform.h"

#ifndef V8_OS_SRVROS
#error "Expected the SrvrOS SDK"
#endif

namespace v8::base {
// SrvrOS localtime_r uses UTC. Its struct tm has no BSD timezone fields.
class SrvrOSTimezoneCache final : public PosixTimezoneCache {
 public:
  const char* LocalTimezone(double) override { return "UTC"; }
  double LocalTimeOffset(double, bool) override { return 0; }
};

TimezoneCache* OS::CreateTimezoneCache() {
  return new SrvrOSTimezoneCache();
}

// SrvrOS runs static executables without a shared object loader or perf hooks.
std::vector<OS::SharedLibraryAddress> OS::GetSharedLibraryAddresses() {
  return {};
}
void OS::SignalCodeMovingGC() {}
void OS::AdjustSchedulingParams() {}

// Let V8 fall back to probing with mmap. There is no /proc/self/maps.
std::optional<OS::MemoryRange> OS::GetFirstFreeMemoryRangeWithin(
    OS::Address, OS::Address, size_t, size_t) {
  return std::nullopt;
}
}  // namespace v8::base

namespace v8::base::debug {
// There is no in-process crash unwinder yet. Keep explicitly supplied frames.
bool EnableInProcessStackDumping() { return false; }
void DisableSignalStackDump() {}
StackTrace::StackTrace() : count_(backtrace(trace_, kMaxTraces)) {}
void StackTrace::Print() const { OS::PrintError("%s", ToString().c_str()); }
void StackTrace::OutputToStream(std::ostream* stream) const {
  for (size_t i = 0; i < count_; ++i) *stream << "#" << i << " " << trace_[i] << "\n";
}
}  // namespace v8::base::debug
