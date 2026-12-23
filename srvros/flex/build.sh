set -e
case "x$1" in
    x) cc=/build/sdk/bootstrap/workcc ;;
    *) cc=$1 ;;
esac
$cc -I. -DHAVE_CONFIG_H -r -o front.o buf.c ccl.c dfa.c ecs.c filter.c gen.c
$cc -I. -DHAVE_CONFIG_H -r -o parse.o main.c misc.c nfa.c options.c parse.c regex.c
$cc -I. -DHAVE_CONFIG_H -r -o scan.o scan.c scanflags.c scanopt.c skel.c sym.c
$cc -I. -DHAVE_CONFIG_H -o flex tables.c tables_shared.c tblcmp.c yylex.c front.o parse.o scan.o
