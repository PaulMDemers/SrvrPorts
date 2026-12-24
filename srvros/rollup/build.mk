ROLLUP_PORT := ports/srvros/rollup

.PHONY: node-rollup
node-rollup: $(USER_SYSROOT)/.ready $(ROLLUP_PORT)/build.py $(ROLLUP_PORT)/abi.c
	$(PYTHON) $(ROLLUP_PORT)/build.py
