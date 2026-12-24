// A single translation unit per process. Only the x86 backend is linked.
#include <cstdint>
#include <string>
#include <vector>
#include <algorithm>
#include <clang/Frontend/CompilerInstance.h>
#include <clang/CodeGen/CodeGenAction.h>
#include <llvm/Support/TargetSelect.h>
#include <llvm/Support/raw_ostream.h>

static int compile(int argc, const char** argv) {
    if (argc < 4 || std::string(argv[1]) != "-o") {
        fprintf(stderr, "usage: clang++ -o output.o [options] input.cc\n");
        return 2;
    }
    clang::CompilerInstance compiler;
    compiler.createDiagnostics();
    llvm::SmallVector<const char*, 64> flags{
        "-triple", "x86_64-unknown-none", "-nostdsysteminc", "-nobuiltininc",
        "-std=c++17", "-mrelocation-model", "pic", "-pic-level", "2", "-emit-obj",
        "-O1", "-fno-rtti", "-fvisibility", "hidden", "-fvisibility-inlines-hidden",
        "-D__SRVROS__", "-D_LIBCPP_HAS_THREAD_API_PTHREAD", "-D_LIBCPP_PROVIDES_DEFAULT_RUNE_TABLE",
        "-D_LIBCPP_DISABLE_EXTERN_TEMPLATE", "-DNAPI_DISABLE_CPP_EXCEPTIONS",
        "-include", "/fat/apps/sdk.app/math.hpp",
        "-isystem", "/fat/apps/sdk.app/cxx", "-isystem", "/fat/apps/sdk.app/builtin",
        "-isystem", "/fat/apps/sdk.app/include", "-I", "/fat/apps/sdk.app/node",
    };
    // A bootstrap compiler can need a different language and SDK. Keep
    // every cc1 argument on its own line, including values with spaces.
    std::vector<std::string> profile;
    if (argc >= 6 && std::string(argv[3]) == "--profile") {
        FILE* input = fopen(argv[4], "r");
        if (!input) { perror(argv[4]); return 1; }
        char line[1024];
        while (fgets(line, sizeof line, input)) {
            std::string arg(line);
            if (arg.empty() || arg.back() != '\n') {
                fprintf(stderr, "invalid compiler profile line in %s\n", argv[4]);
                fclose(input);
                return 2;
            }
            arg.pop_back();
            if (!arg.empty()) profile.push_back(arg);
        }
        bool failed = ferror(input);
        if (fclose(input) || failed || profile.empty()) return 2;
        flags.clear();
        for (const auto& arg : profile) flags.push_back(arg.c_str());
        flags.append(argv + 5, argv + argc);
    } else {
        flags.append(argv + 3, argv + argc);
    }
    if (!clang::CompilerInvocation::CreateFromArgs(compiler.getInvocation(),
            flags, compiler.getDiagnostics())) return 1;
    if (!profile.empty())
        clang::ProcessWarningOptions(compiler.getDiagnostics(), compiler.getDiagnosticOpts());
    llvm::SmallVector<char, 4096> bytes;
    compiler.setOutputStream(std::make_unique<llvm::raw_svector_ostream>(bytes));
    clang::EmitObjAction action;
    if (!compiler.ExecuteAction(action) || bytes.empty()) return 1;
    FILE* out = fopen(argv[2], "wb");
    if (!out) { perror(argv[2]); return 1; }
    // The full object is already buffered. Avoid flushing 1 KiB chunks
    // to the path-backed SDK stream, which syncs on every flush.
    setvbuf(out, nullptr, _IONBF, 0);
    bool ok = fwrite(bytes.data(), 1, bytes.size(), out) == bytes.size();
    if (fclose(out) || !ok) { perror(argv[2]); return 1; }
    return 0;
}

int main(int argc, const char** argv) {
    LLVMInitializeX86TargetInfo();
    LLVMInitializeX86Target();
    LLVMInitializeX86TargetMC();
    LLVMInitializeX86AsmPrinter();
    LLVMInitializeX86AsmParser();
    if (argc != 3 || std::string(argv[1]) != "--batch") return compile(argc, argv);
    // Each record starts a fresh compiler instance. Avoid reloading the
    // compiler ELF for every short translation unit on removable media.
    FILE* list = fopen(argv[2], "r");
    if (!list) { perror(argv[2]); return 1; }
    char line[1024];
    int result = 2;
    while (fgets(line, sizeof line, list)) {
        std::string record(line);
        size_t first = record.find(' ');
        size_t last = record.rfind(' ');
        if (first == 0 || first == last || last == first + 1 ||
            last + 2 >= record.size() || record.back() != '\n' ||
            record.find(' ', first + 1) != last) {
            fprintf(stderr, "invalid compiler batch record in %s\n", argv[2]);
            result = 2;
            break;
        }
        line[first] = line[last] = line[record.size() - 1] = 0;
        const char* args[] = {argv[0], "-o", line, "--profile", line + first + 1, line + last + 1};
        result = compile(6, args);
        if (result) { fprintf(stderr, "failed to compile %s\n", args[5]); break; }
    }
    bool failed = ferror(list);
    if (fclose(list) || failed) return 1;
    return result;
}
