#!/usr/bin/env sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ports_root=$(CDPATH= cd -- "$script_dir/../.." && pwd)
node_dir="$ports_root/upstream/node"

if [ ! -e "$node_dir/.git" ]; then
  echo "Node submodule is not initialized. From a fresh SrvrPorts root run: git submodule update --init --depth 1 -- upstream/node" >&2
  exit 1
fi

expected_commit=$(git -C "$ports_root" ls-tree HEAD -- upstream/node | awk '$1 == "160000" { print $3 }')
if [ -z "$expected_commit" ]; then
  echo "Node submodule is not pinned in this SrvrPorts revision" >&2
  exit 1
fi

actual_commit=$(git -C "$node_dir" rev-parse HEAD)
if [ "$actual_commit" != "$expected_commit" ]; then
  echo "Node checkout $actual_commit does not match SrvrPorts pin $expected_commit" >&2
  exit 1
fi

patch_file="$script_dir/patches/0001-add-srvros-gyp-configure-probe.patch"
if git -C "$node_dir" apply --check --ignore-space-change --ignore-whitespace "$patch_file" 2>/dev/null; then
  git -C "$node_dir" apply --ignore-space-change --ignore-whitespace "$patch_file"
  printf 'Applied %s\n' "${patch_file##*/}"
elif git -C "$node_dir" apply --reverse --check --ignore-space-change --ignore-whitespace "$patch_file" 2>/dev/null; then
  printf 'Already applied %s\n' "${patch_file##*/}"
else
  echo "Cannot apply $patch_file to the pinned Node source; inspect the pin and patch" >&2
  exit 1
fi
