# Native Linux host generators and static SrvrOS Node runtime share M2's V8.
NODE_RUNTIME_PORT := $(NODE_PORT)/linux/runtime
NODE_RUNTIME_BUILD := build/node-linux
NODE_RUNTIME_ISO := $(NODE_RUNTIME_BUILD)/virtio.iso

$(NODE_RUNTIME_ISO): $(IMAGE) tools/node_qemu_iso.py tools/displayd_resolution_smoke.py
	$(PYTHON) tools/node_qemu_iso.py $@

NODE_INI := $(V8_SRC)/deps/npm/node_modules/ini
.PHONY: node-runtime node-linux-image test-node-runtime test-node-apps
node-runtime: export PATH := $(abspath $(V8_BUILD)/host/usr/bin):$(PATH)

# Stage only target copies. Linux node_js2c uses pristine host sources.
$(V8_BUILD)/.runtime: $(V8_BUILD)/.prepared $(NODE_RUNTIME_PORT)/runtime.patch $(NODE_RUNTIME_PORT)/prepare.py
	$(PYTHON) $(NODE_RUNTIME_PORT)/prepare.py $(V8_SRC)
	touch $@

# A libc implementation-only edit can refresh every installed header's
# timestamp. Reuse existing target archives only for a matched, ABI-identical
# build when explicitly requested. Normal and clean builds use Ninja.
ifeq ($(NODE_RUNTIME_RELINK),1)
node-runtime: $(SDK_CXX_LINK) $(NODE_RUNTIME_BUILD)/addon.o
	@test -s $(V8_OUT)/node.rsp || { echo "Build node-runtime normally first"; exit 1; }
else
node-runtime: node-v8 $(V8_BUILD)/.runtime $(NODE_RUNTIME_BUILD)/addon.o
	$(PYTHON) $(NODE_RUNTIME_PORT)/graph.py
	ninja -C $(V8_OUT) -f runtime.ninja -j$(V8_JOBS) node_inputs
endif
	mkdir -p $(NODE_RUNTIME_BUILD)
	$(LD) @$(V8_OUT)/node.rsp $(NODE_RUNTIME_BUILD)/addon.o @$(SDK_CXX_LINK) -o $(NODE_RUNTIME_BUILD)/node

$(NODE_RUNTIME_BUILD)/node.stripped: node-runtime
	strip -o $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_BUILD)/node

node-linux-image: $(NODE_RUNTIME_BUILD)/node.stripped
	$(PYTHON) tools/mk_exfat_image.py $(NODE_RUNTIME_BUILD)/node.exfat node=$(NODE_RUNTIME_BUILD)/node.stripped \
	    node-smoke.js=$(NODE_RUNTIME_PORT)/smoke.js \
	    workers.js=$(NODE_RUNTIME_PORT)/apps/workers.js \
	    mirror.js=$(NODE_RUNTIME_PORT)/apps/mirror.js journal.js=$(NODE_RUNTIME_PORT)/apps/journal.js \
	    ini.js=$(NODE_INI)/lib/ini.js ini-license.txt=$(NODE_INI)/LICENSE

test-node-runtime: node-linux-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/cxx_sdk_smoke.py --disk $(NODE_RUNTIME_BUILD)/node.exfat --iso $(NODE_RUNTIME_ISO) --node $(NODE_APP_FLAGS)

test-node-apps: node-linux-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_linux_apps.py --iso $(NODE_RUNTIME_ISO) --disk $(NODE_RUNTIME_BUILD)/node.exfat $(NODE_APP_FLAGS)

.PHONY: test-node-tls
test-node-tls: $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_tls_apps.py --iso $(NODE_RUNTIME_ISO) --node $(NODE_RUNTIME_BUILD)/node.stripped \
	    --npm $(V8_SRC)/deps/npm --apps $(NODE_RUNTIME_PORT)/apps $(NODE_APP_FLAGS)

# Export public Node-API functions alongside the embedding's SQLite and C++
# symbols. The SDK handles ELF loading and its own libc exports.
NODE_API_FLAGS = $(filter-out -MMD -MP -g,$(USER_CFLAGS)) -I$(V8_SRC)/src
$(NODE_RUNTIME_BUILD)/napi_exports.inc: $(V8_BUILD)/.prepared $(NODE_RUNTIME_PORT)/exports.py $(NODE_RUNTIME_PORT)/build.mk
	mkdir -p $(@D)
	$(CC) $(NODE_API_FLAGS) -E -P -x c -DNAPI_VERSION=10 -DNAPI_EXTERN=API_IMPORT $(V8_SRC)/src/node_api.h > $@.i
	$(PYTHON) $(NODE_RUNTIME_PORT)/exports.py < $@.i > $@.tmp
	mv $@.tmp $@

$(NODE_RUNTIME_BUILD)/addon.o: $(NODE_RUNTIME_PORT)/addon.c $(NODE_RUNTIME_PORT)/sqlite/exports.inc $(NODE_RUNTIME_BUILD)/napi_exports.inc $(USER_SYSROOT)/.ready
	$(CC) $(NODE_API_FLAGS) -DNAPI_VERSION=10 -I$(V8_SRC)/deps/sqlite -I$(@D) -c $< -o $@

# Cross-build an explicitly selected C source. No registry code runs on the host.
NODE_ADDON_SOURCE ?= $(NODE_RUNTIME_PORT)/npm/totals.c
NODE_ADDON_OUTPUT ?= $(NODE_RUNTIME_BUILD)/totals.node
.PHONY: node-addon
node-addon: $(V8_BUILD)/.prepared $(USER_SYSROOT)/.ready
	mkdir -p $(NODE_RUNTIME_BUILD) $(dir $(NODE_ADDON_OUTPUT))
	$(CC) $(NODE_API_FLAGS) -DBUILDING_NODE_EXTENSION -fPIC -fvisibility=hidden -c $(NODE_ADDON_SOURCE) -o $(NODE_RUNTIME_BUILD)/extension.o
	$(LD) -m elf_x86_64 -shared -z now -z relro -z max-page-size=4096 $(NODE_RUNTIME_BUILD)/extension.o -o $(NODE_ADDON_OUTPUT)

$(NODE_RUNTIME_BUILD)/npm: $(NODE_RUNTIME_PORT)/npm/main.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

.PHONY: node-npm-image test-node-npm
node-npm-image: $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_BUILD)/npm $(USER_SH) $(USER_ENV) node-addon
	$(PYTHON) tools/node_npm.py image --build $(NODE_RUNTIME_BUILD) --npm $(V8_SRC)/deps/npm \
	    --sh $(USER_SH) --env $(USER_ENV) --app $(NODE_RUNTIME_PORT)/npm/demo.app --addon $(NODE_ADDON_OUTPUT)

test-node-npm: node-npm-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_npm.py test --disk $(NODE_RUNTIME_BUILD)/npm.exfat --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

include ports/srvros/tcc/build.mk

$(NODE_RUNTIME_BUILD)/node-gyp: $(NODE_RUNTIME_PORT)/gyp/launcher.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

.PHONY: node-gyp-image test-node-gyp
node-gyp-image: $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_BUILD)/npm $(NODE_RUNTIME_BUILD)/node-gyp $(USER_SH) $(USER_ENV) $(NODE_TCC_BUILD)/tcc
	$(PYTHON) tools/node_gyp.py image --build $(NODE_RUNTIME_BUILD) --src $(V8_SRC) \
	    --port $(NODE_RUNTIME_PORT)/gyp --tcc $(NODE_TCC_BUILD) --compiler-port $(NODE_TCC_PORT) --env $(USER_ENV) --sh $(USER_SH)

test-node-gyp: node-gyp-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_gyp.py test --disk $(NODE_RUNTIME_BUILD)/gyp.exfat --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

include ports/srvros/clang/build.mk

.PHONY: node-cxx-image test-node-cxx node-registry-image test-node-registry node-sqlite-image test-node-sqlite node-better-sqlite3-image test-node-better-sqlite3
node-cxx-image: NODE_COMPILER_IMAGE_TOOL := tools/node_cxx.py
node-registry-image: NODE_COMPILER_IMAGE_TOOL := tools/node_registry.py
node-sqlite-image: NODE_COMPILER_IMAGE_TOOL := tools/node_sqlite.py
node-better-sqlite3-image: NODE_COMPILER_IMAGE_TOOL := tools/node_better_sqlite3.py
node-cxx-image node-registry-image node-sqlite-image node-better-sqlite3-image: $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_BUILD)/npm $(NODE_RUNTIME_BUILD)/node-gyp $(USER_SH) $(USER_ENV) $(NODE_TCC_BUILD)/tcc $(CLANG_BUILD)/clang++ $(USER_SYSROOT)/.ready
	$(PYTHON) $(NODE_COMPILER_IMAGE_TOOL) image --build $(NODE_RUNTIME_BUILD) --src $(V8_SRC) \
	    --port $(NODE_RUNTIME_PORT)/gyp --tcc $(NODE_TCC_BUILD) --compiler-port $(NODE_TCC_PORT) --env $(USER_ENV) --sh $(USER_SH) \
	    --clang $(CLANG_BUILD) --clang-port $(CLANG_PORT) --sysroot $(USER_SYSROOT)

test-node-cxx: node-cxx-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_cxx.py test --disk $(NODE_RUNTIME_BUILD)/cxx.exfat --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

test-node-registry: node-registry-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_registry.py test --disk $(NODE_RUNTIME_BUILD)/registry.exfat --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

test-node-sqlite: node-sqlite-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_sqlite.py test --disk $(NODE_RUNTIME_BUILD)/sqlite.exfat --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

test-node-better-sqlite3: node-better-sqlite3-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_better_sqlite3.py test --disk $(NODE_RUNTIME_BUILD)/better.exfat --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

$(NODE_RUNTIME_BUILD)/shared-file: $(NODE_RUNTIME_PORT)/wal/shared.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

.PHONY: node-wal-image test-node-wal
node-wal-image: $(NODE_RUNTIME_BUILD)/shared-file $(NODE_RUNTIME_BUILD)/node.stripped $(USER_POSIXUTILS)
	$(PYTHON) tools/mk_exfat_image.py $(NODE_RUNTIME_BUILD)/wal.exfat --node-npm \
	    node=$(NODE_RUNTIME_BUILD)/node.stripped sync=$(USER_POSIXUTILS) \
	    shared-file=$(NODE_RUNTIME_BUILD)/shared-file --bundle=$(NODE_RUNTIME_PORT)/wal/tickets.app

test-node-wal: node-wal-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_wal.py --disk $(NODE_RUNTIME_BUILD)/wal.exfat --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

# Linux pthread stress test with the same OS_OTHER amalgamation as Node.
.PHONY: test-node-wal-host
test-node-wal-host: $(V8_BUILD)/.runtime
	mkdir -p build/tests
	$(HOST_CC) -pthread -D__SRVROS__ -DSQLITE_THREADSAFE=1 -DSQLITE_OS_OTHER=1 \
	    -DSRVROS_SQLITE_MULTI=1 -DSQLITE_TEMP_STORE=3 -DSQLITE_OMIT_SHARED_CACHE \
	    -DSQLITE_OMIT_LOAD_EXTENSION -I$(V8_SRC)/deps/sqlite-srvros \
	    ports/srvros/sqlite/test_multi.c ports/srvros/sqlite/vfs.c \
	    $(V8_SRC)/deps/sqlite-srvros/sqlite3.c -o build/tests/sqlite-multi
	build/tests/sqlite-multi

$(NODE_RUNTIME_BUILD)/growth: $(NODE_RUNTIME_PORT)/wal/growth.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

.PHONY: node-large-wal-image test-node-large-wal
node-large-wal-image: $(NODE_RUNTIME_BUILD)/growth $(NODE_RUNTIME_BUILD)/node.stripped $(USER_POSIXUTILS)
	$(PYTHON) tools/mk_exfat_image.py $(NODE_RUNTIME_BUILD)/large-wal.exfat --node-npm \
	    node=$(NODE_RUNTIME_BUILD)/node.stripped sync=$(USER_POSIXUTILS) \
	    growth=$(NODE_RUNTIME_BUILD)/growth --bundle=$(NODE_RUNTIME_PORT)/wal/archive.app

test-node-large-wal: node-large-wal-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_large_wal.py --disk $(NODE_RUNTIME_BUILD)/large-wal.exfat --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

.PHONY: node-cached-wal-image test-node-cached-wal
node-cached-wal-image: $(NODE_RUNTIME_BUILD)/node.stripped $(USER_POSIXUTILS)
	$(PYTHON) tools/mk_exfat_image.py $(NODE_RUNTIME_BUILD)/cached-wal.exfat --node-cache \
	    node=$(NODE_RUNTIME_BUILD)/node.stripped sync=$(USER_POSIXUTILS) \
	    --bundle=$(NODE_RUNTIME_PORT)/wal/warehouse.app

test-node-cached-wal: node-cached-wal-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_cached_wal.py --disk $(NODE_RUNTIME_BUILD)/cached-wal.exfat --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

$(NODE_RUNTIME_BUILD)/demand: $(NODE_RUNTIME_PORT)/wal/demand.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

.PHONY: node-mapped-wal-image test-node-mapped-wal
node-mapped-wal-image: $(NODE_RUNTIME_BUILD)/demand $(NODE_RUNTIME_BUILD)/node.stripped $(USER_POSIXUTILS)
	$(PYTHON) tools/mk_exfat_image.py $(NODE_RUNTIME_BUILD)/mapped-wal.exfat --node-cache \
	    node=$(NODE_RUNTIME_BUILD)/node.stripped sync=$(USER_POSIXUTILS) \
	    demand=$(NODE_RUNTIME_BUILD)/demand --bundle=$(NODE_RUNTIME_PORT)/wal/warehouse.app

test-node-mapped-wal: node-mapped-wal-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_cached_wal.py --mapped --disk $(NODE_RUNTIME_BUILD)/mapped-wal.exfat --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

# The invoice addon resolves libprices.so and its own libscale.so dependency
# using the same SDK loader as the standalone C programs.
$(DL_BUILD)/invoice.o: $(NODE_RUNTIME_PORT)/dynamic/invoice.c $(V8_BUILD)/.prepared $(USER_SYSROOT)/.ready
	mkdir -p $(@D)
	$(CC) $(NODE_API_FLAGS) -DBUILDING_NODE_EXTENSION -fPIC -fvisibility=hidden -c $< -o $@

$(DL_BUILD)/invoice.node: $(DL_BUILD)/invoice.o $(DL_BUILD)/libprices.so
	$(DL_SHARED) -rpath '$$ORIGIN' $^ -o $@

.PHONY: node-dynamic-probes test-node-dynamic
node-dynamic-probes: dynamic-probes $(DL_BUILD)/invoice.node node-addon
test-node-dynamic: node-dynamic-probes $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/dynamic_link.py --build $(DL_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --node $(NODE_RUNTIME_BUILD)/node.stripped --addon $(NODE_ADDON_OUTPUT) \
	    --app $(NODE_RUNTIME_PORT)/dynamic $(NODE_APP_FLAGS)

$(DL_BUILD)/quotes.o: $(NODE_RUNTIME_PORT)/exceptions/quotes.cc $(V8_BUILD)/.prepared $(SDK_CXX_RSP)
	mkdir -p $(@D)
	$(CXX) @$(SDK_CXX_RSP) -O1 -fPIC -I$(V8_SRC)/src -DBUILDING_NODE_EXTENSION -c $< -o $@

$(DL_BUILD)/quotes.node: $(DL_BUILD)/quotes.o $(DL_BUILD)/libquote.so $(SDK_CXX_SHARED)
	$(DL_CXX_SHARED) -rpath '$$ORIGIN' $(filter %.o %.so,$^) -o $@

.PHONY: node-exception-probes test-node-exceptions
node-exception-probes: cxx-dynamic-probes $(DL_BUILD)/quotes.node
test-node-exceptions: node-exception-probes $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_exceptions.py --build $(DL_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --node $(NODE_RUNTIME_BUILD)/node.stripped --app $(NODE_RUNTIME_PORT)/exceptions $(NODE_APP_FLAGS)

$(NODE_RUNTIME_BUILD)/anonymous: tools/anonymous.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

.PHONY: test-node-memory
test-node-memory: $(NODE_RUNTIME_BUILD)/anonymous $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_memory.py --iso $(NODE_RUNTIME_ISO) --node $(NODE_RUNTIME_BUILD)/node.stripped \
	    --probe $(NODE_RUNTIME_BUILD)/anonymous --app $(NODE_RUNTIME_PORT)/memory/report.js $(NODE_APP_FLAGS)

$(NODE_RUNTIME_BUILD)/events: tools/events.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

.PHONY: test-node-events
test-node-events: $(NODE_RUNTIME_BUILD)/events $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_events.py --iso $(NODE_RUNTIME_ISO) --node $(NODE_RUNTIME_BUILD)/node.stripped \
	    --probe $(NODE_RUNTIME_BUILD)/events --app $(NODE_RUNTIME_PORT)/events/catalog.js $(NODE_APP_FLAGS)

$(NODE_RUNTIME_BUILD)/watch: tools/watch.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

.PHONY: test-node-watch
test-node-watch: $(NODE_RUNTIME_BUILD)/watch $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_watch.py --iso $(NODE_RUNTIME_ISO) --node $(NODE_RUNTIME_BUILD)/node.stripped \
	    --probe $(NODE_RUNTIME_BUILD)/watch --apps $(NODE_RUNTIME_PORT)/watch $(NODE_APP_FLAGS)

$(NODE_RUNTIME_BUILD)/inotify: tools/inotify.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

$(NODE_RUNTIME_BUILD)/inotify.node: $(NODE_RUNTIME_PORT)/watch/inotify.c $(V8_BUILD)/.prepared $(USER_SYSROOT)/.ready
	mkdir -p $(@D)
	$(CC) $(NODE_API_FLAGS) -DBUILDING_NODE_EXTENSION -fPIC -fvisibility=hidden -c $< -o $@.o
	$(LD) -m elf_x86_64 -shared -z now -z relro -z max-page-size=4096 $@.o -o $@

.PHONY: test-node-inotify
test-node-inotify: $(NODE_RUNTIME_BUILD)/inotify $(NODE_RUNTIME_BUILD)/inotify.node $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_inotify.py --iso $(NODE_RUNTIME_ISO) --build $(NODE_RUNTIME_BUILD) \
	    --apps $(NODE_RUNTIME_PORT)/watch $(NODE_APP_FLAGS)

$(NODE_RUNTIME_BUILD)/links: tools/links.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

.PHONY: test-node-workspaces test-node-shebang
test-node-shebang: test-node-workspaces
test-node-workspaces: $(NODE_RUNTIME_BUILD)/links $(NODE_RUNTIME_BUILD)/shebang $(NODE_RUNTIME_BUILD)/npm $(USER_ENV) $(USER_SH) $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_workspaces.py --iso $(NODE_RUNTIME_ISO) --build $(NODE_RUNTIME_BUILD) \
	    --npm $(V8_SRC)/deps/npm --sh $(USER_SH) --env $(USER_ENV) --apps $(NODE_RUNTIME_PORT)/links $(NODE_APP_FLAGS)

$(NODE_RUNTIME_BUILD)/shebang: tools/shebang.c $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	mkdir -p $(@D)
	$(CC) $(USER_CFLAGS) -c $< -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@

.PHONY: node-npm-exec-image test-node-npm-exec
node-npm-exec-image: $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_BUILD)/npm $(USER_SH) $(USER_ENV)
	$(PYTHON) tools/node_npm_exec.py image --build $(NODE_RUNTIME_BUILD) --npm $(V8_SRC)/deps/npm \
	    --sh $(USER_SH) --env $(USER_ENV) --app $(NODE_RUNTIME_PORT)/npm/cli

test-node-npm-exec: node-npm-exec-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_npm_exec.py test --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) $(NODE_APP_FLAGS)

.PHONY: test-node-scaffold
test-node-scaffold: node-npm-exec-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_scaffold.py --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --app $(NODE_RUNTIME_PORT)/npm/scaffold $(NODE_APP_FLAGS)

.PHONY: test-node-frontend
test-node-frontend: node-npm-exec-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_frontend.py --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --app $(NODE_RUNTIME_PORT)/npm/frontend $(NODE_APP_FLAGS)

include ports/srvros/esbuild/build.mk

.PHONY: node-vite-image test-node-vite
node-vite-image: node-esbuild $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_BUILD)/npm $(USER_SH) $(USER_ENV)
	$(PYTHON) tools/node_npm_exec.py image --build $(NODE_RUNTIME_BUILD) --npm $(V8_SRC)/deps/npm \
	    --sh $(USER_SH) --env $(USER_ENV) --app $(NODE_RUNTIME_PORT)/npm/cli --esbuild $(ESBUILD_DIR)

test-node-vite: node-vite-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_vite.py --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --app $(NODE_RUNTIME_PORT)/npm/frontend $(NODE_APP_FLAGS)

include ports/srvros/rollup/build.mk
include ports/srvros/rolldown/build.mk
include ports/srvros/oxlint/build.mk
include ports/srvros/typescript/build.mk
include ports/srvros/tsgolint/build.mk

.PHONY: test-node-react
test-node-react: node-npm-exec-image node-esbuild node-rollup $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_react.py --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --app $(NODE_RUNTIME_PORT)/npm/react $(NODE_APP_FLAGS)

.PHONY: node-frontend-registry-image test-node-frontend-registry
node-frontend-registry-image: node-esbuild node-tsgolint node-oxlint $(NODE_RUNTIME_BUILD)/node.stripped $(NODE_RUNTIME_BUILD)/npm $(USER_SH) $(USER_ENV)
	$(PYTHON) tools/node_npm_exec.py image --build $(NODE_RUNTIME_BUILD) --npm $(V8_SRC)/deps/npm \
	    --sh $(USER_SH) --env $(USER_ENV) --app $(NODE_RUNTIME_PORT)/npm/cli --native-build build

test-node-frontend-registry: node-frontend-registry-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_react.py --registry --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --app $(NODE_RUNTIME_PORT)/npm/react $(NODE_APP_FLAGS)

.PHONY: test-node-fresh
test-node-fresh: node-frontend-registry-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_react.py --fresh --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --app $(NODE_RUNTIME_PORT)/npm/react $(NODE_APP_FLAGS)

.PHONY: test-node-rolldown
test-node-rolldown: node-frontend-registry-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_react.py --vite8 --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --app $(NODE_RUNTIME_PORT)/npm/react $(NODE_APP_FLAGS)

.PHONY: test-node-typescript
test-node-typescript: node-frontend-registry-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_react.py --typescript7 --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --app $(NODE_RUNTIME_PORT)/npm/react $(NODE_APP_FLAGS)

.PHONY: test-node-incremental
test-node-incremental: node-frontend-registry-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_react.py --incremental --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --app $(NODE_RUNTIME_PORT)/npm/react $(NODE_APP_FLAGS)

.PHONY: test-node-editor
test-node-editor: node-frontend-registry-image $(NODE_RUNTIME_ISO)
	$(PYTHON) tools/node_react.py --editor --build $(NODE_RUNTIME_BUILD) --iso $(NODE_RUNTIME_ISO) \
	    --app $(NODE_RUNTIME_PORT)/npm/react $(NODE_APP_FLAGS)
