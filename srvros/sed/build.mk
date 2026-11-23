# A separate command preserves the SrvrOS sed used by existing scripts.
GSED_PORT := ports/srvros/sed
GSED_ARCHIVE := ports/upstream/sed/sed-4.10.tar.xz
GSED_DIR := build/ports/gnu-sed
GSED_TARGET := $(GSED_DIR)/target
GSED_DIAGNOSTIC := build/userspace/gsed-diagnostic.elf
GSED_MAKE := -C $(GSED_TARGET) -f Makefile -f $(abspath $(GSED_PORT)/target.mk) \
	GSED_ZIG=$(abspath $(ZIG)) GSED_SDK=$(abspath $(USER_SYSROOT))

$(GSED_DIR)/.ready: $(GSED_ARCHIVE) $(GSED_PORT)/prepare.py $(GSED_PORT)/configure.py $(GSED_PORT)/compiler.py $(GSED_PORT)/profile.c $(GSED_PORT)/profile.h $(wildcard ports/srvros/diffutils/compat/*.h) $(USER_SYSROOT)/.ready
	rm -rf $(GSED_DIR)
	mkdir -p $(GSED_DIR)
	$(PYTHON) $(GSED_PORT)/prepare.py $(GSED_ARCHIVE) $(GSED_DIR)/source
	$(PYTHON) $(GSED_PORT)/configure.py $(GSED_DIR)/source/sed-4.10 $(GSED_TARGET) $(ZIG) $(USER_SYSROOT)
	touch $@

$(GSED_DIR)/runtime.o: $(GSED_PORT)/runtime.c $(GSED_PORT)/profile.h $(GSED_DIR)/.ready
	$(CC) $(USER_CFLAGS) -c $< -o $@

$(GSED_DIR)/runtime-diagnostic.o: $(GSED_PORT)/runtime.c $(GSED_PORT)/profile.h $(GSED_DIR)/.ready
	$(CC) $(USER_CFLAGS) -DSRV_GSED_DIAGNOSTIC -c $< -o $@

$(USER_GSED): $(GSED_DIR)/runtime.o $(GSED_PORT)/target.mk Makefile
	$(MAKE) $(GSED_MAKE) sed/sed
	mkdir -p $(dir $@)
	cp $(GSED_TARGET)/sed/sed $@

$(GSED_DIAGNOSTIC): $(USER_GSED) $(GSED_DIR)/runtime-diagnostic.o
	$(MAKE) $(GSED_MAKE) sed/sed-diagnostic
	cp $(GSED_TARGET)/sed/sed-diagnostic $@
