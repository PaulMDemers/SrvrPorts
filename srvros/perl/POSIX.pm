# Wait-status subset for build tools, matching SrvrOS sys/wait.h.
package POSIX;
use strict;
use warnings;
use Exporter 'import';
our @EXPORT_OK = qw(WIFEXITED WEXITSTATUS WIFSIGNALED WIFSTOPPED WSTOPSIG WTERMSIG);
our %EXPORT_TAGS = (sys_wait_h => [@EXPORT_OK]);
sub WIFEXITED { ($_[0] & 127) == 0 }
sub WEXITSTATUS { ($_[0] >> 8) & 255 }
sub WIFSIGNALED { my $sig = $_[0] & 127; $sig != 0 && $sig != 127 }
sub WIFSTOPPED { ($_[0] & 255) == 127 }
sub WSTOPSIG { ($_[0] >> 8) & 255 }
sub WTERMSIG { $_[0] & 127 }
1;
