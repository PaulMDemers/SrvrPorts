ROLLDOWN_PORT := ports/srvros/rolldown

.PHONY: node-rolldown
node-rolldown: $(USER_SYSROOT)/.ready $(ROLLDOWN_PORT)/build.py $(ROLLDOWN_PORT)/abi.c | node-rollup
	$(PYTHON) $(ROLLDOWN_PORT)/build.py
