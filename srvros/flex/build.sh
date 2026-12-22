set -e
/build/sdk/bootstrap/workcc -I. -DHAVE_CONFIG_H -r -o front.o buf.c ccl.c dfa.c ecs.c filter.c gen.c
/build/sdk/bootstrap/workcc -I. -DHAVE_CONFIG_H -r -o parse.o main.c misc.c nfa.c options.c parse.c regex.c
/build/sdk/bootstrap/workcc -I. -DHAVE_CONFIG_H -r -o scan.o scan.c scanflags.c scanopt.c skel.c sym.c
/build/sdk/bootstrap/workcc -I. -DHAVE_CONFIG_H -o flex tables.c tables_shared.c tblcmp.c yylex.c front.o parse.o scan.o
