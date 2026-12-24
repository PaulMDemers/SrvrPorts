ifelse(patsubst(`dir/sub/file.c', `^.*/\([^/]+\)/*$', `\1'), `file.c', `', `m4exit(1)')dnl
changequote([,])dnl
define([sum],[eval($1 + $2)])dnl
ifelse(sum(19, 23), [42], [M4_SMOKE_OK], [m4exit(1)])
patsubst([abXXcd], [X+], [-])
