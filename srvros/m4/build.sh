set -e
case "x$1" in
    x) cc=/build/sdk/bootstrap/workcc ;;
    *) cc=$1 ;;
esac
$cc -DHAVE_CONFIG_H -I. -r -o m4core.o builtin.c debug.c eval.c format.c freeze.c input.c
$cc -DHAVE_CONFIG_H -I. -r -o m4lib.o getopt.c getopt1.c obstack.c regex.c srvros.c
$cc -DHAVE_CONFIG_H -I. -o m4 m4.c macro.c output.c path.c symtab.c m4core.o m4lib.o
