#!/bin/sh
# Use the repository's oracles with a separately built driver. Keep
# internal cases and recording on the normal test.sh path.
set -eu
usage() {
    echo 'usage: scripts/fixture-compiler.sh PATH/TO/refine (--all | --fixture=CLASS/NAME ...)'
    echo 'Runs shared fixtures on the native host. --all includes recorded reports,'
    echo 'positive emission, negative checks, runtime and ABI execution.'
}
case "${1:-}" in
    --help|-h) usage; exit 0 ;;
    ''|-*) usage >&2; exit 2 ;;
esac
. "$(dirname -- "$0")/env.sh"
landin_build_lock mode "$@"

case "$1" in
    /*) compiler=$1 ;;
    *) compiler=$PWD/$1 ;;
esac
shift
if [ ! -f "$compiler" ] || [ ! -x "$compiler" ]; then
    echo "landin: name an executable compiler, got $compiler" >&2
    exit 2
fi
if [ "$#" -eq 1 ] && [ "$1" = --all ]; then
    # The corpus cases run recorded negatives. The remaining negatives
    # have a focused driver oracle in selected fixtures execute.
    set -- '--case=fixture execution/recorded expectations hold' \
        '--case=fixture execution/every positive fixture is emitted' \
        '--case=fixture execution/runtime fixtures execute'
    for meta in "$LANDIN_ROOT"/compiler/tests/fixtures/negative/*/fixture.meta; do
        directory=${meta%/fixture.meta}
        set -- "$@" "--fixture=negative/${directory##*/}"
    done
else
    if [ "$#" -eq 0 ]; then usage >&2; exit 2; fi
    for argument do
        case "$argument" in
            --fixture=?*/?*) ;;
            *) usage >&2; exit 2 ;;
        esac
    done
fi

LANDIN_BUILD_INCREMENTAL=yes
export LANDIN_BUILD_INCREMENTAL
"$LANDIN_ROOT/scripts/build.sh" -q
cd "$LANDIN_ADA_DIR"
# The harness places temporary executables beside LANDIN_REFINE. A
# private launcher keeps them out of the installation under comparison
# and exec preserves the actual driver's path for library discovery.
scratch=$(mktemp -d "$LANDIN_BUILD_DIR/fixture-compiler.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
LANDIN_REFINE="$scratch/refine"
export LANDIN_REFINE
python3 - "$compiler" "$LANDIN_REFINE" <<'PY'
from pathlib import Path
import shlex
import sys
driver, launcher = sys.argv[1:]
Path(launcher).write_text('#!/bin/sh\nexec ' + shlex.quote(driver) + ' "$@"\n')
PY
chmod +x "$LANDIN_REFINE"
echo "FILTERED fixture compiler=$compiler"
landin_test_allocator_environment
"$LANDIN_BUILD_DIR/bin/landin_tests" "$@"
