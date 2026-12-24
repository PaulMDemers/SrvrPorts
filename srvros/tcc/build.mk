# Freestanding C compiler/linker for SrvrOS Node-API modules.
NODE_TCC_PORT := ports/srvros/tcc
NODE_TCC_BUILD := build/tcc
TCC_ARCHIVE := tcc_0.9.27+git20200814.62c30a4a.orig.tar.bz2
TCC_SHA256 := d63c113bcdd657f51c8ee197a0b0a24203603313e19a52b5f678d40ab7f5df35

$(NODE_TCC_BUILD)/$(TCC_ARCHIVE):
	mkdir -p $(@D)
	curl -fLsS --retry 3 https://deb.debian.org/debian/pool/main/t/tcc/$(TCC_ARCHIVE) -o $@.tmp
	echo "$(TCC_SHA256)  $@.tmp" | sha256sum -c -
	mv $@.tmp $@

$(NODE_TCC_BUILD)/tcc: $(NODE_TCC_BUILD)/$(TCC_ARCHIVE) $(NODE_TCC_PORT)/config.h $(NODE_TCC_PORT)/guest.patch $(NODE_TCC_PORT)/build.mk $(USER_LIB_A) $(USER_CRT0_OBJ) userspace/app.ld
	echo "$(TCC_SHA256)  $<" | sha256sum -c -
	mkdir -p $(@D)/src
	tar -xjf $< -C $(@D)/src
	patch --batch --fuzz=0 -d $(@D)/src -p1 < $(NODE_TCC_PORT)/guest.patch
	cp $(NODE_TCC_PORT)/config.h $(@D)/src/
	$(CC) $(filter-out -mno-80387 -MMD -MP -O2 -g,$(USER_CFLAGS)) -Wno-sign-compare -Wno-unused-parameter -O1 -D__SRVROS__ -c $(@D)/src/tcc.c -o $@.o
	$(LD) $(USER_APP_LDFLAGS) $(USER_CRT0_OBJ) $@.o $(USER_LIB_A) -o $@
