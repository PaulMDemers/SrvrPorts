OXLINT_PORT := ports/srvros/oxlint

.PHONY: node-oxlint
node-oxlint: $(USER_SYSROOT)/.ready $(OXLINT_PORT)/build.py $(OXLINT_PORT)/cli.patch \
             $(OXLINT_PORT)/abi.c $(OXLINT_PORT)/child.rs $(ROLLDOWN_PORT)/build.py $(ROLLDOWN_PORT)/abi.c | node-rolldown
	$(PYTHON) $(OXLINT_PORT)/build.py
