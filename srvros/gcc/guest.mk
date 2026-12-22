include Makefile
.PHONY: list-guest source-guest
list-guest:
	@echo $(C_OBJS) > c.objects
	@echo $(CXX_OBJS) > cp.objects
	@echo main.o $(OBJS) > backend.objects
	@echo $(LIBS)
	@echo $(ALL_CPPFLAGS)
source-guest: $(simple_generated_c) $(simple_generated_h) genrtl.c genrtl.h gtype-desc.c tm-preds.h tm-constrs.h insn-preds.c insn-modes.c insn-modes.h insn-constants.h options.h options.c tree-check.h config.h tm.h tm_p.h bconfig.h multilib.h configargs.h gcov-iov.h
