#!/bin/bash
# The complete source for a release, with the submodules (GitHub's own archives leave them out):
#   bash tools/source_archive.sh 3.7.0   ->  scidavis-3.7.0-source.tar.gz of what is committed
set -e
cd "$(dirname "$0")/.."
v=${1:?usage: source_archive.sh VERSION}
if git submodule status --recursive | grep -q '^[-+U]'; then
  echo "submodules are not at their recorded versions: git submodule update --init" >&2; exit 1
fi
git ls-files --recurse-submodules | tar -czf "scidavis-$v-source.tar.gz" --transform "s|^|scidavis-$v/|" -T -
