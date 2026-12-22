mkdir -p regenerated
./miniperl -Ilib xs-probe.pl
./miniperl -Ilib xsubpp -v
./miniperl -Ilib generate-xs.pl Glob
./miniperl -Ilib generate-xs.pl Fcntl
./miniperl -Ilib generate-xs.pl ListUtil
./miniperl -Ilib generate-xs.pl IO
