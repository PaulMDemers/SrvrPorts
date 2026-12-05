# WPE 2.54.2 SrvrOS diagnostic checkpoint

This draft preserves the experimental WPE consumer changes. The existing
JavaScriptCore-only port and its build remain the supported repository recipe.
The browser still needs a single runtime build and a presented native frame.

The [upstream WPE WebKit 2.54.2 release](https://wpewebkit.org/releases/wpewebkit-2.54.2.tar.xz)
has SHA-256 f3284e19e47fcb5ac8c63c2e1c113dbd65b2423eb8a545f5b345707829004f56.
[Source delta](source-delta.json) records the 39 changes in the retained
diagnostic source tree under CMakeLists.txt, Source and Tools. The consolidated
patch reapplied to original archive bytes with zero fuzz. The reconstructed
files all matched the retained tree byte for byte. Leave the original archive
and the JavaScriptCore-only patch order intact.

The [recorded options](profile.json) include the no-JIT, no-Wasm diagnostic
profile, the required local package prefix and the selected provider hashes.
The Skia hook expects the separately staged Skia math and charconv inputs in
their retained layout. The corresponding archives remain in the build
checkpoint. A portable package recipe for the complete WPE graph remains open.

The [qualification record](qualification.json) binds the UI-process compile
and both helper links to the shared-memory candidate SDK. Main contains the
four C++ SDK linkage corrections in [OS #581](https://github.com/PaulMDemers/SrvrOS/pull/581).
[OS #551](https://github.com/PaulMDemers/SrvrOS/pull/551) owns the anonymous memory
ABI used by this experimental consumer. A single matched WPE build with startup,
CPU display selection, native presentation and shutdown remains pending.

The separate normal thread-context patch applies after the WPE diagnostic
source patch, using only the matching eca66311 runtime candidate. The
qualifying shell also used the existing random-entropy.patch and
random-native-linkage.patch and a Q35 guest with RDRAND. It printed 42 and
passed the four GC modes under UID zero. Installed-account admission and the
integrated browser proof are still pending.
