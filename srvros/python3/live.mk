# One guest compiler per translation unit, then short partial links.
CC = cc
CFLAGS = -DPy_BUILD_CORE_BUILTIN -I. -IInclude -IInclude/internal -IModules/_io -IParser -I../zlib
HEAP = /build/devkit-alloc.o
units := $(filter %.c,$(file <$(RECIPE)/live.files)) Modules/config.c
objects := $(units:.c=.o)
ifneq ($(words $(objects)),159)
$(error unexpected CPython source selection)
endif
groups := a.o b.o c.o d.o e.o f.o g.o h.o i.o j.o k.o l.o m.o n.o o.o p.o q.o r.o s.o t.o

python3: $(groups) $(HEAP) ../sqlite/libsqlite3.a ../zlib/libz.a
	$(CC) -o $@ $^ $(LDLIBS)

Modules/_sqlite/%.o: CFLAGS += -I../sqlite -IModules/_sqlite -DSQLITE_OMIT_LOAD_EXTENSION
%.o: %.c pyconfig.h
	$(CC) $(CFLAGS) -c -o $@ $<

a.o: $(wordlist   1,  8,$(objects))
b.o: $(wordlist   9, 16,$(objects))
c.o: $(wordlist  17, 24,$(objects))
d.o: $(wordlist  25, 32,$(objects))
e.o: $(wordlist  33, 40,$(objects))
f.o: $(wordlist  41, 48,$(objects))
g.o: $(wordlist  49, 56,$(objects))
h.o: $(wordlist  57, 64,$(objects))
i.o: $(wordlist  65, 72,$(objects))
j.o: $(wordlist  73, 80,$(objects))
k.o: $(wordlist  81, 88,$(objects))
l.o: $(wordlist  89, 96,$(objects))
m.o: $(wordlist  97,104,$(objects))
n.o: $(wordlist 105,112,$(objects))
o.o: $(wordlist 113,120,$(objects))
p.o: $(wordlist 121,128,$(objects))
q.o: $(wordlist 129,136,$(objects))
r.o: $(wordlist 137,144,$(objects))
s.o: $(wordlist 145,152,$(objects))
t.o: $(wordlist 153,159,$(objects))
$(groups):
	$(CC) -r -o $@ $^
