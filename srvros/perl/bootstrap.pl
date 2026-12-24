# Run in the verified release with the newly built miniperl.
use strict;
use warnings;

sub read_source {
    my ($path) = @_;
    open my $f, '<', $path or die "$path: $!";
    local $/;
    my $data = <$f>;
    close $f or die "$path: $!";
    return $data;
}

sub save_source {
    my ($path, $text) = @_;
    open my $f, '>', $path or die "$path: $!";
    print {$f} $text or die "$path: $!";
    close $f or die "$path: $!";
}

# Preserve the upstream constant generators without invoking MakeMaker.
my $constant = "use ExtUtils::Constant 0.23 'WriteConstants';\n";
my $fcntl = read_source('Fcntl.PL');
$fcntl =~ s/\A.*?(?=my \@names)//s or die "unexpected Fcntl generator";
save_source('Fcntl.PL', $constant . $fcntl);
my $glob = read_source('Glob.PL');
$glob =~ s/\A.*?WriteConstants\(//s or die "unexpected Glob generator";
save_source('Glob.PL', $constant .
    "WriteConstants(C_FILE => 'glob-c.inc', XS_FILE => 'glob-xs.inc',\n" . $glob);

# Match stage.py's subset of Errno_pm.PL using the live SDK header.
my $source = read_source('Errno.PL');
my ($header) = $source =~ /(package Errno;.*?)\nEDQ/s;
my ($version) = $source =~ /^(our \$VERSION = .*?;)/m;
my ($constants) = $source =~ /(    \);\n    # Generate proxy.*?)our %EXPORT_TAGS/s;
my ($tied) = $source =~ /(sub TIEHASH.*?)__END__/s;
die "unexpected Errno generator" unless $header && $version && $constants && $tied;
my $text = "$header\n$version\nmy %err;\nBEGIN {\n    %err = (\n";
my %values;
my $errno = read_source('errno.h.in');
while ($errno =~ /^#define (E\w+) (\w+)$/mg) {
    my ($key, $value) = ($1, $2);
    unless ($value =~ /^\d+$/) {
        die "unknown errno alias $value" unless exists $values{$value};
        $value = $values{$value};
    }
    $values{$key} = $value;
    $text .= "        $key => $value,\n";
}
die "missing SDK errno definitions" unless $values{ENOENT} == 2;
$text .= $constants . 'our %EXPORT_TAGS = (POSIX => [@EXPORT_OK]);' . "\n$tied\n1;\n";
save_source('lib/Errno.pm', $text);
