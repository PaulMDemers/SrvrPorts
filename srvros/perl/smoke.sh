set -e
./miniperl -Ilib -Mstrict -Mwarnings -e 'print "MINIPERL_OK\n"'
./perl -Ilib smoke.pl
