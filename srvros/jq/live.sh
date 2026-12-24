set -e
cp "$1/config.h" "$1/libgen.h" "$1/dirname.c" "$1/entropy.c" .
cc -o embed "$1/embed.c"
./embed < src/builtin.jq > src/builtin.inc
echo '#define JQ_VERSION "1.8.2"' > src/version.h
echo '#define JQ_CONFIG "SrvrOS static; decNumber; without Oniguruma"' > src/config_opts.inc
for unit in main builtin bytecode compile execute jq_test jv jv_alloc jv_aux jv_dtoa jv_file jv_parse jv_print jv_unicode linker locfile util jv_dtoa_tsd lexer parser; do cat config.h src/$unit.c > $unit.c; done
for unit in decContext decNumber; do cat config.h vendor/decNumber/$unit.c > $unit.c; done
cc -I. -Isrc -Ivendor -Ivendor/decNumber -r -o jq0.o main.c builtin.c bytecode.c compile.c execute.c
cc -I. -Isrc -Ivendor -Ivendor/decNumber -r -o jq1.o jq_test.c jv.c jv_alloc.c jv_aux.c jv_dtoa.c
cc -I. -Isrc -Ivendor -Ivendor/decNumber -r -o jq2.o jv_file.c jv_parse.c jv_print.c jv_unicode.c linker.c
cc -I. -Isrc -Ivendor -Ivendor/decNumber -r -o jq3.o locfile.c util.c jv_dtoa_tsd.c lexer.c parser.c
cc -I. -Isrc -Ivendor -Ivendor/decNumber -r -o jq4.o decContext.c decNumber.c dirname.c entropy.c
cc -o jq jq0.o jq1.o jq2.o jq3.o jq4.o /build/devkit-alloc.o
echo '[2,3,7]' > sample
./jq -M 'map(. * 2) | add' sample > result
echo 24 > expected
cmp expected result
echo JQ_LIVE_OK
