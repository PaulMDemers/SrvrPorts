# Use the release's XS compiler without the command-line option parser
# or tied STDOUT. Neither is needed for the four fixed static extensions.
use strict;
use warnings;
$| = 1;
my ($name) = @ARGV;
die "usage: generate-xs.pl MODULE\n"
    unless defined $name && $name =~ /^(Glob|Fcntl|ListUtil|IO)$/;
print "XS_LOADING $name\n";
require ExtUtils::ParseXS;
my $compiler = ExtUtils::ParseXS->new;
print "XS_COMPILING $name\n";
$compiler->process_file(filename => "$name.xs", output => "regenerated/$name.c",
                        typemap => ['lib/ExtUtils/typemap'], linenumbers => 0,
                        prototypes => 0, argtypes => 0);
die "XS failed for $name\n" if $compiler->report_error_count || !-s "regenerated/$name.c";
print "XS_WRITTEN $name\n";
