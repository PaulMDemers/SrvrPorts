set -e
case "x$1" in
    xlive) cc=/fat/bin/cc ;;
    x) cc=/build/sdk/bootstrap/workcc ;;
    *) exit 2 ;;
esac
$cc -r -o run.o build.c deps.c env.c graph.c htab.c log.c
$cc -r -o main.o parse.c samu.c scan.c tool.c tree.c util.c os-posix.c
$cc -o samu run.o main.o
./samu --version
