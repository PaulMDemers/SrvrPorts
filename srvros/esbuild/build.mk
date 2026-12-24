ESBUILD_PORT := ports/srvros/esbuild
ESBUILD_DIR := build/esbuild

.PHONY: node-esbuild
node-esbuild: $(USER_SYSROOT)/.ready $(ESBUILD_PORT)/build.py $(ESBUILD_PORT)/overlay.py $(ESBUILD_PORT)/spawn.go.in \
              $(ESBUILD_PORT)/link $(ESBUILD_PORT)/sdk.c $(ESBUILD_PORT)/call.S
	$(PYTHON) $(ESBUILD_PORT)/build.py
