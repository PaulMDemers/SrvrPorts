# C++20 clients and shared libraries use the executable's exception runtime.
CXX_PORT := ports/srvros/libcxx
CXX_BUILD := build/cxx-sdk
CXX_SRC := $(ZIG_DIR)/lib/libcxx/src
ABI_SRC := $(ZIG_DIR)/lib/libcxxabi/src
SDK_CXX_RSP := $(USER_SYSROOT)/cxx.rsp
SDK_CXX_LINK := $(USER_SYSROOT)/cxx-link.rsp
SDK_CXX_DYNAMIC := $(USER_SYSROOT)/cxx-dynamic-link.rsp
SDK_CXX_SHARED := $(USER_SYSROOT)/cxx-shared.rsp
UNWIND := $(ZIG_DIR)/lib/libunwind
SDK_CXX_LIBS := $(USER_SYSROOT)/lib/libc++.a $(USER_SYSROOT)/lib/libc++abi.a $(USER_SYSROOT)/lib/libunwind.a
SDK_CXX_FLAGS := -target x86_64-freestanding-none -std=gnu++20 -fhosted \
    -fexceptions -funwind-tables -fno-stack-protector -fno-stack-check -fno-PIC -mno-red-zone \
    -fno-sanitize=undefined -ffunction-sections -fdata-sections -nostdinc -nostdinc++ \
    -D__SRVROS__=1 -include $(CXX_PORT)/config.h \
    -D_LIBCPP_ABI_VERSION=1 -D_LIBCPP_ABI_NAMESPACE=__1 \
    -D_LIBCPP_HAS_LOCALIZATION=1 -D_LIBCPP_HAS_FILESYSTEM=1 \
    -D_LIBCPP_PROVIDES_DEFAULT_RUNE_TABLE=1 -D_LIBCPP_PSTL_BACKEND_SERIAL \
    -I$(ZIG_DIR)/lib/libcxx/include -I$(ZIG_DIR)/lib/libcxxabi/include \
    -I$(ZIG_DIR)/lib/include -isystem $(USER_SYSROOT)/include
CXX_UNITS := thread mutex mutex_destructor shared_mutex condition_variable \
    condition_variable_destructor call_once chrono future atomic barrier \
    algorithm hash memory memory_resource string vector stdexcept system_error \
    error_category exception verbose_abort new new_helpers functional bind optional variant \
    charconv ryu/d2fixed ryu/d2s ryu/f2s \
    filesystem/directory_entry filesystem/directory_iterator filesystem/filesystem_clock \
    filesystem/filesystem_error filesystem/operations filesystem/path \
    ios ios.instantiations iostream locale fstream regex
ABI_UNITS := private_typeinfo stdlib_typeinfo stdlib_exception stdlib_stdexcept \
    cxa_aux_runtime cxa_exception cxa_exception_storage cxa_personality fallback_malloc \
    cxa_vector cxa_default_handlers cxa_handlers cxa_demangle abort_message
CXX_OBJECTS := $(addprefix $(CXX_BUILD)/cxx/,$(addsuffix .o,$(CXX_UNITS)))
ABI_OBJECTS := $(addprefix $(CXX_BUILD)/abi/,$(addsuffix .o,$(ABI_UNITS)))
CXX_BUILD_FLAGS := @$(SDK_CXX_RSP) -O1 -I$(CXX_SRC) -I$(CXX_SRC)/include \
    -D_LIBCPP_BUILDING_LIBRARY -D_LIBCPP_ENABLE_CXX17_REMOVED_UNEXPECTED_FUNCTIONS \
    -DLIBCXX_BUILDING_LIBCXXABI -MMD -MP

.PHONY: srvros-cxx-sdk
srvros-cxx-sdk: $(SDK_CXX_LINK) $(SDK_CXX_DYNAMIC) $(SDK_CXX_SHARED)

# Pass application objects before this response file so archive selection
# favors upstream libc++ over the standalone libsrvros allocation fallback.
SDK_CXX_EXPORTS := $(USER_SYSROOT)/lib/cxx-exports.o
$(SDK_CXX_EXPORTS): $(CXX_PORT)/exports.c $(SDK_CXX_RSP)
	$(CC) $(USER_CFLAGS) -c $< -o $@

$(SDK_CXX_LINK): $(SDK_CXX_EXPORTS) $(SDK_CXX_LIBS) $(CXX_PORT)/sdk.mk Makefile
	printf '%s\n' --eh-frame-hdr $(subst userspace/app.ld,$(USER_SYSROOT)/lib/app.ld,$(USER_APP_LDFLAGS)) \
	    $(USER_SYSROOT)/lib/crt0.o $(SDK_CXX_EXPORTS) $(SDK_CXX_LIBS) $(USER_SYSROOT)/lib/libsrvros.a > $@

$(SDK_CXX_DYNAMIC): $(SDK_CXX_LINK)
	printf '%s\n' $(SDK_DYNAMIC_FLAGS) $(SDK_CXX_EXPORTS) $(SDK_CXX_LIBS) $(USER_SYSROOT)/lib/libsrvros.a > $@

$(SDK_CXX_SHARED): $(SDK_CXX_RSP)
	printf '%s\n' -m elf_x86_64 -shared --eh-frame-hdr -z now -z relro -z max-page-size=4096 > $@

$(SDK_CXX_RSP): $(USER_SYSROOT)/.ready $(CXX_PORT)/config.h $(CXX_PORT)/sdk.mk
	printf '%s\n' $(SDK_CXX_FLAGS) > $@

# Sources arrive with Zig. Do not require a preexisting toolchain at Make parse time.
$(CXX_BUILD)/cxx/charconv.o: private CXX_BUILD_FLAGS += -I$(ZIG_DIR)/lib/libcxx/libc -DLIBC_NAMESPACE=__llvm_libc
# Highest errno currently exposed in the SrvrOS headers.
$(CXX_BUILD)/cxx/ios.o $(CXX_BUILD)/cxx/error_category.o $(CXX_BUILD)/cxx/system_error.o: private CXX_BUILD_FLAGS += -DELAST=EOWNERDEAD
$(CXX_OBJECTS): $(CXX_BUILD)/cxx/%.o: $(SDK_CXX_RSP)
	@mkdir -p $(dir $@)
	$(CXX) $(CXX_BUILD_FLAGS) -c $(CXX_SRC)/$*.cpp -o $@

$(ABI_OBJECTS): $(CXX_BUILD)/abi/%.o: $(SDK_CXX_RSP)
	@mkdir -p $(dir $@)
	$(CXX) $(CXX_BUILD_FLAGS) -D_LIBCXXABI_BUILDING_LIBRARY -I$(UNWIND)/include -c $(ABI_SRC)/$*.cpp -o $@

# Use LLVM's native x86-64 DWARF reader with the SDK dl_iterate_phdr.
# Disable the optional frame-header cache because DSOs can be unloaded.
UNWIND_UNITS := libunwind.cpp UnwindLevel1.c UnwindLevel1-gcc-ext.c \
    UnwindRegistersRestore.S UnwindRegistersSave.S
UNWIND_OBJECTS := $(addprefix $(CXX_BUILD)/unwind/,$(addsuffix .o,$(UNWIND_UNITS)))
$(UNWIND_OBJECTS): $(CXX_BUILD)/unwind/%.o: $(SDK_CXX_RSP)
	@mkdir -p $(dir $@)
	$(CC) -target x86_64-freestanding-none -fhosted -mno-red-zone -O1 \
	    -fno-stack-protector -fno-exceptions -fno-PIC -nostdinc -DNDEBUG \
	    -D_LIBUNWIND_IS_NATIVE_ONLY -D__SRVROS__ -ffunction-sections -fdata-sections \
	    -I$(UNWIND)/include -I$(ZIG_DIR)/lib/include -isystem $(USER_SYSROOT)/include \
	    -MMD -MP -c $(UNWIND)/src/$* -o $@

$(USER_SYSROOT)/lib/libunwind.a: $(UNWIND_OBJECTS)
$(USER_SYSROOT)/lib/libc++.a: $(CXX_OBJECTS)
$(USER_SYSROOT)/lib/libc++abi.a: $(ABI_OBJECTS)
$(SDK_CXX_LIBS):
	rm -f $@
	$(AR) rcs $@ $^

-include $(CXX_OBJECTS:.o=.d) $(ABI_OBJECTS:.o=.d) $(UNWIND_OBJECTS:.o=.d)
