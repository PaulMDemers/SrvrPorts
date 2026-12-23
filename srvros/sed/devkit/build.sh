set -e
case "x$1" in
    x) cc=/build/sdk/bootstrap/workcc ;;
    *) cc=$1 ;;
esac
$cc -I. -DHAVE_CONFIG_H -r -o lib.o getopt.c getopt1.c obstack.c regex.c strverscmp.c utils.c
$cc -I. -DHAVE_CONFIG_H -r -o scripts.o sed.c compile.c execute.c fmt.c mbcs.c regexp.c
$cc -o sed lib.o scripts.o
./sed --version
