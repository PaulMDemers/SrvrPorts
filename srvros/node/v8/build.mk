# Cross build from the OS root. Keep the V8 tree independent of the CLI profile.
V8_PORT := $(NODE_PORT)/v8
V8_BUILD := build/v8
V8_SRC := $(V8_BUILD)/src
V8_OUT := $(V8_SRC)/out/out/Release
V8_JOBS ?= 2
V8_NINJA := ninja -C $(V8_OUT) -f v8.ninja -j$(V8_JOBS)
V8_TOOLS := torque bytecode_builtins_list_generator mksnapshot
V8_LIBS := v8_base_without_compiler v8_compiler v8_initializers v8_snapshot \
    v8_libbase v8_libplatform v8_libsampler v8_zlib abseil highway simdutf
V8_ICU := icui18n icuucx icudata
V8_CONFIG := --dest-os=srvros --dest-cpu=x64 --cross-compiling --fully-static \
    --without-npm --without-corepack --without-amaro --openssl-no-asm \
    --without-inspector --with-intl=full-icu --without-node-snapshot --without-node-code-cache \
    --v8-disable-maglev --v8-disable-object-print --ninja

.PHONY: node-v8-graph node-v8-host node-v8 check-node-v8
node-v8-graph node-v8-host node-v8 check-node-v8: export PATH := $(abspath $(V8_BUILD)/host/usr/bin):$(PATH)

$(V8_BUILD)/.prepared: $(V8_PORT)/host $(NODE_PATCH) $(V8_PORT)/platform.patch
	@test "$$(git -C ports/upstream/node rev-parse HEAD)" = "$(NODE_PIN)" || \
	    { echo "Initialize ports/upstream/node at $(NODE_PIN)" >&2; exit 1; }
	mkdir -p $(V8_BUILD)
	git -C ports/upstream/node archive $(NODE_PIN) > $(V8_BUILD)/node.tar
	rm -rf $(V8_SRC)
	mkdir -p $(V8_SRC)
	tar -xf $(V8_BUILD)/node.tar -C $(V8_SRC)
	rm $(V8_BUILD)/node.tar
	patch --batch --fuzz=0 -d $(V8_SRC) -p1 < $(NODE_PATCH)
	patch --batch --fuzz=0 -d $(V8_SRC) -p1 < $(V8_PORT)/platform.patch
	cp $(V8_PORT)/platform-srvros.cc $(V8_SRC)/deps/v8/src/base/platform/
	touch $@

$(V8_BUILD)/.configured: $(V8_BUILD)/.prepared $(V8_PORT)/build.mk
	cd $(V8_SRC) && $$(readlink -f "$$(command -v $(PYTHON))") configure.py $(V8_CONFIG)
	touch $@

# The host uses the original bundled Abseil. Only the target gets the
# SrvrOS feature tests and fallback paths.
V8_THIRD_PARTY := $(V8_SRC)/deps/v8/third_party
$(V8_BUILD)/.abseil: $(V8_BUILD)/.prepared $(V8_PORT)/abseil.patch
	rm -rf $(V8_THIRD_PARTY)/abseil-srvros
	cp -R $(V8_THIRD_PARTY)/abseil-cpp $(V8_THIRD_PARTY)/abseil-srvros
	patch --batch --fuzz=0 -d $(V8_THIRD_PARTY)/abseil-srvros -p1 < $(V8_PORT)/abseil.patch
	touch $@

node-v8-graph: $(V8_BUILD)/.configured $(V8_BUILD)/.abseil $(SDK_CXX_RSP)
	@for tool in ninja clang-21 clang++-21 ld.lld-21; do \
	    command -v $$tool >/dev/null || { echo "Missing $$tool" >&2; exit 1; }; done
	$(PYTHON) $(V8_PORT)/graph.py

node-v8-host: node-v8-graph
	$(V8_NINJA) $(V8_TOOLS)

node-v8: node-v8-host $(SDK_CXX_LINK)
	$(V8_NINJA) $(V8_LIBS) $(V8_ICU)

check-node-v8: node-v8
	$(PYTHON) $(V8_PORT)/check.py $(V8_OUT) $(V8_LIBS) $(V8_ICU)
	$(CXX) @$(SDK_CXX_RSP) -fno-rtti -Wno-nullability-completeness \
	    -I$(V8_SRC)/deps/v8/include -I$(V8_THIRD_PARTY)/abseil-srvros \
	    -c $(V8_PORT)/link.cc -o $(V8_BUILD)/link.o
	$(LD) $(V8_BUILD)/link.o \
	    $(addprefix $(V8_OUT)/obj/tools/v8_gypfiles/lib,$(addsuffix .a,$(V8_LIBS))) \
	    $(addprefix $(V8_OUT)/obj/tools/icu/lib,$(addsuffix .a,$(V8_ICU))) \
	    @$(SDK_CXX_LINK) -o $(V8_BUILD)/link.elf
