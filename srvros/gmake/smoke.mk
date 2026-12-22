.PHONY: smoke fail
sources := $(wildcard probe*.c)
objects := $(sources:.c=.o)

smoke: probe
	@./$<
	@echo GMAKE_SMOKE_OK > smoke.txt
	@cat smoke.txt

probe: $(objects)
	$(CC) -o $@ $^

%.o: %.c
	$(CC) -c -o $@ $<

fail:
	@false
	@echo GMAKE_UNREACHABLE
