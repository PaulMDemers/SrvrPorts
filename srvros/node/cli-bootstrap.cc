// Link support for the pre-V8 CLI profile.
#include "node_options.h"
#include <cstdio>
#include <cstdlib>

// SrvrOS does not expose a separate process memory constraint.
extern "C" uint64_t uv_get_constrained_memory() { return 0; }

namespace node {
void Assert(const AssertionInfo& info) {
  fprintf(stderr, "%s: %s: %s\n", info.file_line, info.function, info.message);
  abort();
}

}  // namespace node
