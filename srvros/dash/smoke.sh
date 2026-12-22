set -e
export PATH=/devkit/sdk/bin:/fat/bin:/
count=0
for item in one two three
do
    case "$item" in
        one|three) count=$((count + 1)) ;;
    esac
done
[ "$count" -eq 2 ]
probe () {
    printf '%s\n' "$1" | /fat/bin/cat
}
answer=$(probe 42)
[ "$answer" = 42 ]
if /fat/bin/false; then exit 1; fi
printf '%s\n' DASH_SMOKE_OK
