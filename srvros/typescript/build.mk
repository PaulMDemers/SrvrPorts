TYPESCRIPT_PORT := ports/srvros/typescript

.PHONY: node-typescript
node-typescript: $(USER_SYSROOT)/.ready $(TYPESCRIPT_PORT)/build.py $(TYPESCRIPT_PORT)/npm.go.in $(ESBUILD_PORT)/build.py \
                 $(ESBUILD_PORT)/overlay.py $(ESBUILD_PORT)/spawn.go.in $(ESBUILD_PORT)/link $(ESBUILD_PORT)/sdk.c $(ESBUILD_PORT)/call.S
	$(PYTHON) $(TYPESCRIPT_PORT)/build.py
