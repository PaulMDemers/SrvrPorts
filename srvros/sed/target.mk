# Use the same static link mode as the OS. Zig's C driver cannot pass --wrap.
sed_sed_LINK = $(GSED_ZIG) ld.lld -m elf_x86_64 -nostdlib -static \
	-z max-page-size=0x1000 --gc-sections --wrap=srv_sbrk \
	-T $(GSED_SDK)/lib/app.ld $(GSED_SDK)/lib/crt0.o -o $@
sed_sed_LDADD += ../runtime.o $(GSED_SDK)/lib/libsrvros.a
sed/sed$(EXEEXT): ../runtime.o

sed/sed-diagnostic$(EXEEXT): $(sed_sed_OBJECTS) $(sed_sed_DEPENDENCIES) ../runtime-diagnostic.o
	$(AM_V_CCLD)$(sed_sed_LINK) $(sed_sed_OBJECTS) $(filter-out ../runtime.o $(GSED_SDK)/lib/libsrvros.a,$(sed_sed_LDADD)) ../runtime-diagnostic.o $(GSED_SDK)/lib/libsrvros.a $(LIBS)
