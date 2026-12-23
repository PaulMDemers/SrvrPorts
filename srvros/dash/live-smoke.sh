# A configure-style compiler and execution probe, run in the fresh source tree.
set -e
cat > conftest.c <<'EOF'
#include <stdio.h>
int main(void) {
    printf("%d\n", 6 * 7);
    return 0;
}
EOF
cc -o conftest conftest.c
result=$(./conftest)
test "$result" = 42
printf '%s\n' DASH_LIVE_OK
