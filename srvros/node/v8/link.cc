// Standalone SrvrOS embedder using the public V8 API and linked startup snapshot.
#include <cstdio>
#include <cstring>
#include <memory>
#include <libplatform/libplatform.h>
#include <v8.h>

#if !defined(V8_OS_SRVROS) || !defined(V8_TARGET_OS_SRVROS) || defined(__linux__)
#error "V8 must target SrvrOS"
#endif

namespace {
using Context = v8::Local<v8::Context>;

bool evaluate(Context context, const char* source, const char* expected = nullptr) {
  auto* isolate = context->GetIsolate();
  v8::HandleScope handles(isolate);
  v8::TryCatch caught(isolate);
  v8::Local<v8::String> text;
  v8::Local<v8::Script> script;
  v8::Local<v8::Value> result;
  if (!v8::String::NewFromUtf8(isolate, source).ToLocal(&text) ||
      !v8::Script::Compile(context, text).ToLocal(&script) ||
      !script->Run(context).ToLocal(&result) ||
      !result->ToString(context).ToLocal(&text)) {
    if (caught.HasCaught() && !caught.HasTerminated()) {
      v8::String::Utf8Value error(isolate, caught.Exception());
      std::fprintf(stderr, "v8probe: %s\n", *error ? *error : "JavaScript exception");
    } else {
      std::fputs("v8probe: evaluation failed\n", stderr);
    }
    return false;
  }
  v8::String::Utf8Value value(isolate, text);
  if (!*value) return false;
  if (!expected) {
    std::fwrite(*value, 1, value.length(), stdout);
    std::putchar('\n');
  } else if (std::strcmp(*value, expected) != 0) {
    std::fprintf(stderr, "v8probe: expected %s, got %s\n", expected, *value);
    return false;
  }
  return true;
}

void on_gc(v8::Isolate*, v8::GCType, v8::GCCallbackFlags, void* data) {
  *static_cast<bool*>(data) = true;
}

bool self_test(Context context) {
  auto* isolate = context->GetIsolate();
  if (!evaluate(context, "6 * 7", "42")) return false;
  std::puts("v8probe: 6 * 7 = 42");
  if (!evaluate(context, R"JS(
        globalThis.bytes = new Uint8Array([2, 3, 4]);
        JSON.stringify(Array.from(bytes, x => x * x))
      )JS", "[4,9,16]")) return false;

  // Exceptions must cross into the embedder and leave the context usable.
  {
    v8::TryCatch caught(isolate);
    auto source = v8::String::NewFromUtf8Literal(isolate, "throw new Error('probe')");
    v8::Local<v8::Script> script;
    if (!v8::Script::Compile(context, source).ToLocal(&script) ||
        !script->Run(context).IsEmpty() || !caught.HasCaught() ||
        caught.HasTerminated() || !caught.Exception()->IsNativeError()) return false;
  }
  std::puts("v8probe: caught exception");
  isolate->SetMicrotasksPolicy(v8::MicrotasksPolicy::kExplicit);
  if (!evaluate(context, R"JS(
        globalThis.answer = 0;
        Promise.resolve(21).then(x => { answer = x * 2; });
        answer
      )JS", "0")) return false;
  isolate->PerformMicrotaskCheckpoint();
  if (!evaluate(context, "answer", "42")) return false;
  std::puts("v8probe: promise resolved");

  bool collected = false;
  isolate->AddGCEpilogueCallback(on_gc, &collected);
  isolate->LowMemoryNotification();
  isolate->RemoveGCEpilogueCallback(on_gc, &collected);
  if (!collected || !evaluate(context, "bytes.join('-')", "2-3-4")) return false;
  std::puts("v8probe: typed array survived GC");
  return true;
}

bool run(v8::Isolate* isolate, const char* source) {
  v8::Isolate::Scope entered(isolate);
  v8::HandleScope handles(isolate);
  auto context = v8::Context::New(isolate);
  if (context.IsEmpty()) return false;
  v8::Context::Scope current(context);
  return source ? evaluate(context, source) : self_test(context);
}

bool exercise(const char* source) {
  std::unique_ptr<v8::ArrayBuffer::Allocator> allocator(
      v8::ArrayBuffer::Allocator::NewDefaultAllocator());
  if (!allocator) return false;
  v8::Isolate::CreateParams params;
  params.array_buffer_allocator = allocator.get();
  params.constraints.ConfigureDefaultsFromHeapSize(0, 32 * 1024 * 1024);
  for (int i = 0; i < (source ? 1 : 2); ++i) {
    if (!source) std::printf("v8probe: isolate %d\n", i + 1);
    auto* isolate = v8::Isolate::New(params);
    if (!isolate) return false;
    bool ok = run(isolate, source);
    isolate->Dispose();
    if (!ok) return false;
  }
  return true;
}
}  // namespace

int main(int argc, char** argv) {
  if (argc != 1 && (argc != 3 || std::strcmp(argv[1], "-e") != 0)) {
    std::fputs("usage: v8probe [-e script]\n", stderr);
    return 2;
  }
  // SrvrOS mprotect currently covers only mmap regions, not ELF data.
  v8::V8::SetFlagsFromString("--no-freeze-flags-after-init");
  auto platform = v8::platform::NewDefaultPlatform(1);
  if (!platform) return 1;
  v8::V8::InitializePlatform(platform.get());
  if (!v8::V8::Initialize()) return 1;
  if (argc == 1) std::puts(v8::V8::GetVersion());
  bool ok = exercise(argc == 3 ? argv[2] : nullptr);
  bool disposed = v8::V8::Dispose();
  v8::V8::DisposePlatform();
  if (!ok || !disposed) return 1;
  if (argc == 1) std::puts("v8probe: ok");
  return 0;
}
