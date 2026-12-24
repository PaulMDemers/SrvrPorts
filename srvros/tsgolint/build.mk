TSGOLINT_PORT := ports/srvros/tsgolint

# Share the Go toolchain and SDK objects. Serialize with node-typescript.
.PHONY: node-tsgolint
node-tsgolint: node-typescript $(TSGOLINT_PORT)/build.py
	$(PYTHON) $(TSGOLINT_PORT)/build.py
