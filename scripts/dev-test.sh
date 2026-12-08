#!/bin/sh
#  Fast developer tests over GPRbuild's checksum-based incremental objects.
#  A focused run is feedback; the candidate's gate runs the complete suite
#  and every other host's lanes.

set -eu

#  --base=REV prints the local checks for the change since REV, from the
#  gate's lane table and what the tests read, with --run runs them, and
#  with --uncovered says which lanes no passed run of these inputs has
#  covered (scripts/local_selection.py).
case "${1:-}" in
    --base | --base=*)
        exec python3 "$(dirname -- "$0")/local_selection.py" "$@"
        ;;
esac

LANDIN_BUILD_INCREMENTAL=yes
export LANDIN_BUILD_INCREMENTAL

#  Each run is recorded with the tree it tested, its arguments and its
#  status, which `--base=REV --uncovered` reads; a run that cannot be
#  recorded still runs.
here=$(dirname -- "$0")
tree=$(python3 "$here/local_selection.py" --tree 2>/dev/null) || tree=
status=0
"$here/test.sh" "$@" || status=$?
if [ -n "$tree" ]; then
    python3 "$here/local_selection.py" --record-run="$tree" --status="$status" -- "$@" \
        2>/dev/null || true
fi
exit "$status"
