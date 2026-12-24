# Exercise the installed SDK, including the pre-existing browser port fixtures.
CXX_TESTS := cxxthreads tlsfirst rttiprobe fsprobe algorithmprobe sdkprobe
CXX_TEST_ELFS := $(addprefix $(CXX_BUILD)/,$(addsuffix .elf,$(CXX_TESTS)))
$(CXX_BUILD)/cxxthreads.elf: $(CXX_BUILD)/guest.o $(CXX_BUILD)/main_tls.o
$(CXX_BUILD)/tlsfirst.elf: $(CXX_BUILD)/tlsfirst.o
$(CXX_BUILD)/rttiprobe.elf: $(CXX_BUILD)/rtti_guest.o
$(CXX_BUILD)/fsprobe.elf: $(CXX_BUILD)/filesystem_guest.o
$(CXX_BUILD)/algorithmprobe.elf: $(CXX_BUILD)/algorithm_guest.o
$(CXX_BUILD)/sdkprobe.elf: $(CXX_BUILD)/sdk_guest.o

$(CXX_BUILD)/%.o: $(CXX_PORT)/%.cc $(SDK_CXX_RSP)
	@mkdir -p $(dir $@)
	$(CXX) @$(SDK_CXX_RSP) -Wno-main -O1 -MMD -MP -c $< -o $@

$(CXX_TEST_ELFS): $(SDK_CXX_LINK)
	$(LD) $(filter %.o,$^) @$(SDK_CXX_LINK) -o $@

$(CXX_BUILD)/tests.exfat: $(CXX_TEST_ELFS) $(USER_CXXPROBE) $(USER_CXXSTLPROBE) $(USER_LIBCPROBE) tools/mk_exfat_image.py
	$(PYTHON) tools/mk_exfat_image.py $@ cxxprobe=$(USER_CXXPROBE) cxxstlprobe=$(USER_CXXSTLPROBE) libcprobe=$(USER_LIBCPROBE) $(foreach t,$(CXX_TESTS),$(t)=$(CXX_BUILD)/$(t).elf)

.PHONY: test-cxx-sdk
test-cxx-sdk: $(CXX_BUILD)/tests.exfat $(IMAGE)
	$(PYTHON) tools/cxx_sdk_smoke.py --disk $(CXX_BUILD)/tests.exfat --iso $(IMAGE)

-include $(wildcard $(CXX_BUILD)/*.d)
