#!/bin/sh
# Atalho do Finder para o mesmo iniciador usado no Linux.
set -eu
app_dir=$(CDPATH= cd -P "$(dirname "$0")" && pwd)
exec /bin/sh "$app_dir/FollowLens.sh" "$@"
