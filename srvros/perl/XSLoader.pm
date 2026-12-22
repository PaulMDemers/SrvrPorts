package XSLoader;
use strict;
use warnings;

# Static bootstrap entries registered by perlmain.c. No dynamic loading.
sub load {
    my $module = @_ ? $_[0] : caller;
    my $boot = $module->can('bootstrap')
        or die "$module is not statically linked into this interpreter";
    @_ = ($module) unless @_;
    goto &$boot;
}
1;
