set -e
/build/sdk/bootstrap/workcc -I. -DHAVE_CONFIG_H -r -o edit.o chars.c cut.c files.c global.c help.c move.c nano.c
/build/sdk/bootstrap/workcc -I. -DHAVE_CONFIG_H -r -o ui.o prompt.c search.c text.c utils.c winio.c terminal.c srvros.c
/build/sdk/bootstrap/workcc -o nano edit.o ui.o
