// A single translation unit per process. Only the x86 backend is linked.
#include <cstdint>
#include <string>
#include <algorithm>
#include <clang/Frontend/CompilerInstance.h>
#include <clang/CodeGen/CodeGenAction.h>
#include <llvm/Support/TargetSelect.h>
#include <llvm/Support/raw_ostream.h>

int main(int argc, char** argv) {
    if (argc < 4 || std::string(argv[1]) != "-o") {
        fprintf(stderr, "usage: clang++ -o output.o [options] input.cc\n");
        return 2;
    }
    LLVMInitializeX86TargetInfo();
    LLVMInitializeX86Target();
    LLVMInitializeX86TargetMC();
    LLVMInitializeX86AsmPrinter();
    LLVMInitializeX86AsmParser();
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
    flags.append(argv + 3, argv + argc);
    if (!clang::CompilerInvocation::CreateFromArgs(compiler.getInvocation(),
            flags, compiler.getDiagnostics())) return 1;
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
