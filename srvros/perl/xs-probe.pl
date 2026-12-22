use strict;
use warnings;
$| = 1;
for my $module (qw(Cwd Config File::Basename File::Spec Symbol ExtUtils::ParseXS::Constants
                   ExtUtils::ParseXS::CountLines ExtUtils::ParseXS::Utilities
                   ExtUtils::ParseXS::Eval ExtUtils::ParseXS ExtUtils::Typemaps Getopt::Long)) {
    my $file = $module . '.pm';
    $file =~ s!::!/!g;
    print "XS_REQUIRE $file\n";
    require $file;
}
print "XS_CWD\n";
my $pwd = Cwd::cwd();
print "XS_TYPEMAP $pwd\n";
my $map = ExtUtils::ParseXS::Utilities::process_typemaps(['lib/ExtUtils/typemap'], $pwd);
die "typemap missing" unless $map;
print "XS_TYPEMAP_OK\n";
