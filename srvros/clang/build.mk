# Linux x86-64 only. Statically link a single-process cc1 with the SDK.
CLANG_PORT := ports/srvros/clang
CLANG_BUILD := build/clang
CLANG_TREE := $(CLANG_BUILD)/usr/lib/llvm-14
CLANG_GXX ?= g++-15
CLANG_DEBIAN := https://deb.debian.org/debian/pool/main/l/llvm-toolchain-14

$(CLANG_BUILD)/.archives: $(CLANG_PORT)/archives
	mkdir -p $(@D)
	set -e; while read -r sha pkg; do \
	    if ! test -f "$(@D)/$$pkg"; then \
	        curl -fsSL --retry 3 "$(CLANG_DEBIAN)/$$pkg" -o "$(@D)/$$pkg.tmp"; \
	        echo "$$sha  $(@D)/$$pkg.tmp" | sha256sum -c -; \
	        mv "$(@D)/$$pkg.tmp" "$(@D)/$$pkg"; \
	    fi; \
	    echo "$$sha  $(@D)/$$pkg" | sha256sum -c -; \
	    dpkg-deb -x "$(@D)/$$pkg" $(@D); \
	done < $<
	touch $@

# The host driver and the Debian libraries share the GNU C++ ABI. Only
# the statically selected x86 compiler code reaches the guest executable.
$(CLANG_BUILD)/cc1.o: $(CLANG_PORT)/main.cc $(CLANG_PORT)/abi.map $(CLANG_PORT)/private.symbols $(CLANG_PORT)/build.mk $(CLANG_BUILD)/.archives $(ZIG)
	$(CLANG_GXX) -DNDEBUG -std=c++17 -fno-exceptions -fno-rtti -fno-pie -fno-stack-protector \
	    -fno-use-cxa-atexit -Os -ffunction-sections -fdata-sections -isystem $(CLANG_TREE)/include -c $< -o $(@D)/main.o
	$(LD) -r --gc-sections -u main $(@D)/main.o $(CLANG_TREE)/lib/libclang*.a $(CLANG_TREE)/lib/libLLVM*.a \
	    $$($(CLANG_GXX) -print-file-name=libstdc++.a) $$($(CLANG_GXX) -print-libgcc-file-name) \
	    $$($(CLANG_GXX) -print-file-name=libgcc_eh.a) -o $(@D)/compiler.o
	objcopy --localize-symbols=$(CLANG_PORT)/private.symbols --redefine-syms=$(CLANG_PORT)/abi.map $(@D)/compiler.o $@

$(CLANG_BUILD)/clang++: $(CLANG_PORT)/abi.c $(CLANG_BUILD)/cc1.o $(USER_CRT0_OBJ) $(USER_LIB_A) $(ZLIB_OBJ) userspace/app.ld
	$(CC) $(filter-out -mno-80387 -MMD -MP -O2 -g,$(USER_CFLAGS)) -Wno-unused-parameter -Os -c $< -o $(@D)/abi.o
	$(LD) $(USER_APP_LDFLAGS) --wrap=sbrk $(USER_CRT0_OBJ) $(@D)/abi.o $(@D)/cc1.o $(ZLIB_OBJ) $(USER_LIB_A) -o $@
