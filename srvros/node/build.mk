# Linux-hosted, pre-V8 Node CLI. Never substitute it for the runtime image.
NODE_PORT := ports/srvros/node
NODE_CLI := build/node-cli
NODE_SRC := $(NODE_CLI)/src
NODE_PIN := c7d10158bc31036de6783d66beaaaf551e3167aa
NODE_PATCH := $(NODE_PORT)/patches/0001-add-srvros-gyp-configure-probe.patch
NODE_CLI_OBJS := $(addprefix $(NODE_CLI)/,node_main.o node.o node_options.o cli-bootstrap.o)
NODE_CLI_FLAGS := @$(SDK_CXX_RSP) -O1 -g -MMD -MP -fno-rtti -Wno-nullability-completeness \
    -DSRVROS_NODE_CLI_ONLY -DDISABLE_SINGLE_EXECUTABLE_APPLICATION \
    -DNODE_WANT_INTERNALS=1 -DNODE_ARCH=\"x64\" -DNODE_PLATFORM=\"srvros\" \
    -DHAVE_INSPECTOR=0 -DHAVE_SQLITE=0 -DHAVE_AMARO=0 -DHAVE_OPENSSL=0 \
    -I$(NODE_SRC)/src $(addprefix -I$(NODE_SRC)/deps/,v8/include uv/include \
    histogram/include v8/third_party/abseil-cpp nbytes/include merve \
    v8/third_party/simdutf simdjson ada)

# Export tracked files only. Neither configure nor patch touches the gitlink.
$(NODE_CLI)/.prepared: $(NODE_PORT)/build.mk $(NODE_PATCH) $(NODE_PORT)/linux/cli.patch
	@test "$$(git -C ports/upstream/node rev-parse HEAD)" = "$(NODE_PIN)" || \
	    { echo "Initialize ports/upstream/node at $(NODE_PIN)" >&2; exit 1; }
	mkdir -p $(NODE_CLI)
	git -C ports/upstream/node archive $(NODE_PIN) > $(NODE_CLI)/node.tar
	rm -rf $(NODE_SRC)
	mkdir -p $(NODE_SRC)
	tar -xf $(NODE_CLI)/node.tar -C $(NODE_SRC)
	rm $(NODE_CLI)/node.tar
	patch --batch --fuzz=0 -d $(NODE_SRC) -p1 < $(NODE_PATCH)
	patch --batch --fuzz=0 -d $(NODE_SRC) -p1 < $(NODE_PORT)/linux/cli.patch
	cd $(NODE_SRC) && $(PYTHON) configure.py --dest-os=srvros --dest-cpu=x64 \
	    --cross-compiling --fully-static --without-npm --without-corepack \
	    --without-amaro --without-ssl --without-sqlite --without-inspector --without-intl \
	    --without-node-snapshot --without-node-code-cache --v8-lite-mode --ninja
	touch $@

$(NODE_CLI_OBJS): $(NODE_CLI)/.prepared $(SDK_CXX_RSP)
$(NODE_CLI)/node_main.o $(NODE_CLI)/node_options.o $(NODE_CLI)/node.o: $(NODE_CLI)/%.o:
	$(CXX) $(NODE_CLI_FLAGS) -c $(NODE_SRC)/src/$*.cc -o $@

$(NODE_CLI)/cli-bootstrap.o: $(NODE_PORT)/cli-bootstrap.cc
	$(CXX) $(NODE_CLI_FLAGS) -c $(NODE_PORT)/cli-bootstrap.cc -o $@

$(NODE_CLI)/node: $(NODE_CLI_OBJS) $(UV_SRVROS_OBJ) $(SDK_CXX_LINK)
	$(LD) $(filter %.o,$^) @$(SDK_CXX_LINK) -o $@

$(NODE_CLI)/node.stripped: $(NODE_CLI)/node
	strip -o $@ $<

$(NODE_CLI)/node.exfat: $(NODE_CLI)/node.stripped tools/mk_exfat_image.py
	$(PYTHON) tools/mk_exfat_image.py $@ node=$<

.PHONY: node-cli node-cli-image test-node-cli
node-cli: $(NODE_CLI)/node
node-cli-image: $(NODE_CLI)/node.exfat
NODE_CLI_SMOKE := $(PYTHON) tools/node_runtime_smoke.py --skip-build --disk $(NODE_CLI)/node.exfat
test-node-cli: node-cli-image $(IMAGE)
	$(PYTHON) tools/test_node_runtime_smoke.py
	$(NODE_CLI_SMOKE)
	$(NODE_CLI_SMOKE) --node-arg=-v --expect v24.16.0
	$(NODE_CLI_SMOKE) --eval '1+1' --expect 'CLI bootstrap only supports' --expect-status 9

-include $(NODE_CLI_OBJS:.o=.d)

include $(NODE_PORT)/v8/build.mk

.PHONY: node-v8-image test-node-v8
node-v8-image: check-node-v8
	strip -o $(V8_BUILD)/v8probe $(V8_BUILD)/link.elf
	$(PYTHON) tools/mk_exfat_image.py $(V8_BUILD)/probe.exfat v8probe=$(V8_BUILD)/v8probe

test-node-v8: node-v8-image $(IMAGE)
	$(PYTHON) tools/cxx_sdk_smoke.py --disk $(V8_BUILD)/probe.exfat --iso $(IMAGE) \
	    --v8-version 13.6.233.17-node.49

include $(NODE_PORT)/linux/runtime/build.mk
