set -e
/build/sdk/bootstrap/workcc -DHAVE_CONFIG_H -I. -r -o m4core.o builtin.c debug.c eval.c format.c freeze.c input.c
/build/sdk/bootstrap/workcc -DHAVE_CONFIG_H -I. -r -o m4lib.o getopt.c getopt1.c obstack.c regex.c srvros.c
/build/sdk/bootstrap/workcc -DHAVE_CONFIG_H -I. -o m4 m4.c macro.c output.c path.c symtab.c m4core.o m4lib.o
