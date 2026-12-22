# Optional guest developer disk. The normal exFAT image and initramfs stay unchanged.
TCC_PORT := ports/srvros/tinycc
TCC_BUILD := build/ports/tinycc
TCC_SRC := $(TCC_BUILD)/tcc-0.9.27
TCC_SDK := $(TCC_BUILD)/sdk
TCC_ELF := $(TCC_BUILD)/cc.elf

$(TCC_BUILD)/.prepared: ports/upstream/tinycc/tcc-0.9.27.tar.bz2 $(TCC_PORT)/prepare.py $(TCC_PORT)/srvros.patch $(TCC_PORT)/config.h
	$(PYTHON) $(TCC_PORT)/prepare.py
	touch $@

$(TCC_BUILD)/libtcc.o: $(TCC_BUILD)/.prepared $(USER_SYSROOT_HEADERS) $(ZIG)
	$(CC) $(USER_CFLAGS) -w -c $(TCC_SRC)/libtcc.c -o $@

$(TCC_BUILD)/cc.o: $(TCC_PORT)/cc.c $(TCC_BUILD)/.prepared $(USER_SYSROOT_HEADERS) $(ZIG)
	$(CC) $(USER_CFLAGS) -I $(TCC_SRC) -c $< -o $@

$(TCC_ELF): $(TCC_BUILD)/cc.o $(TCC_BUILD)/libtcc.o $(USER_CRT0_OBJ) $(USER_LIB_OBJ) userspace/app.ld
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $(TCC_BUILD)/cc.o $(TCC_BUILD)/libtcc.o $(USER_LIB_OBJ) -o $@

$(TCC_BUILD)/va.o: $(TCC_BUILD)/.prepared $(ZIG)
	$(CC) $(USER_CFLAGS) -c $(TCC_SRC)/lib/va_list.c -o $@

$(TCC_BUILD)/runtime.o: $(USER_CRT0_OBJ) $(USER_LIB_A) $(DESK_RUNTIME_A) $(DESK_WIDGETS_A) $(TCC_BUILD)/va.o $(TCC_PORT)/runtime.ld
	$(LD) -m elf_x86_64 -r -S -T $(TCC_PORT)/runtime.ld -o $@ $(USER_CRT0_OBJ) $(TCC_BUILD)/va.o --whole-archive $(USER_LIB_A) $(DESK_RUNTIME_A) $(DESK_WIDGETS_A)

$(TCC_BUILD)/.sdk: $(USER_SYSROOT)/.ready $(TCC_BUILD)/runtime.o $(TCC_PORT)/stdint.h $(wildcard examples/hello-bundle/* userspace/widgets/include/srvros/*.h)
	rm -rf $(TCC_SDK)
	mkdir -p $(TCC_SDK)
	cp -R $(USER_SYSROOT)/include $(TCC_SDK)/
	cp userspace/widgets/include/srvros/*.h $(TCC_SDK)/include/srvros/
	cp $(TCC_SRC)/include/std*.h $(TCC_PORT)/stdint.h $(TCC_SDK)/include/
	cp $(TCC_BUILD)/runtime.o $(TCC_SRC)/COPYING $(TCC_SDK)/
	cp -R examples/hello-bundle $(TCC_SDK)/hello
	touch $@

.PHONY: dev-image
dev-image: build/srvros-dev.exfat
build/srvros-dev.exfat: $(TCC_ELF) $(TCC_BUILD)/.sdk
build/srvros-dev.exfat: private DEV_ARGS := --sdk=$(TCC_SDK) cc=$(TCC_ELF)

$(TCC_BUILD)/host-cc: $(TCC_BUILD)/.prepared $(TCC_PORT)/cc.c
	$(HOST_CC) -O2 -I $(TCC_SRC) -DSDK='"$(TCC_SDK)"' $(TCC_PORT)/cc.c $(TCC_SRC)/libtcc.c -lm -o $@

.PHONY: test-native-cc
test-native-cc: $(TCC_BUILD)/host-cc $(TCC_BUILD)/.sdk
	$(PYTHON) $(TCC_PORT)/test_host.py $(TCC_BUILD)/host-cc

BOOTSTRAP_INPUTS := $(wildcard $(TCC_PORT)/bootstrap/*.S $(TCC_PORT)/bootstrap/*.h) \
    $(TCC_PORT)/bootstrap/stage.py $(TCC_PORT)/cc.c userspace/lib/crt0.S \
    $(USER_LIB_C) $(USER_LIB_S) $(DESK_WIDGETS_SRC) $(DESK_RUNTIME_SRC) \
    $(wildcard userspace/lib/src/*.h userspace/widgets/render/* userspace/widgets/src/*.h userspace/desktop_runtime/*.h)
$(TCC_BUILD)/.bootstrap-source: $(TCC_BUILD)/.sdk $(TCC_BUILD)/.prepared $(BOOTSTRAP_INPUTS)
	$(PYTHON) $(TCC_PORT)/bootstrap/stage.py $(TCC_SRC)
	touch $@
build/srvros-dev.exfat: $(TCC_BUILD)/.bootstrap-source
