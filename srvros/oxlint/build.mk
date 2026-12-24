OXLINT_PORT := ports/srvros/oxlint

.PHONY: node-oxlint
node-oxlint: $(USER_SYSROOT)/.ready $(OXLINT_PORT)/build.py $(OXLINT_PORT)/cli.patch $(ROLLDOWN_PORT)/build.py $(ROLLDOWN_PORT)/abi.c | node-rolldown
	$(PYTHON) $(OXLINT_PORT)/build.py
