#!/usr/bin/env bash
# Run only on a native Linux x86-64 host. The pinned dudect uses RDTSC.
set -euo pipefail

if (( $# == 0 )); then
    echo "usage: $0 [--aead|--curve] OBJECT [extra linker arguments ...]" >&2
    exit 2
fi
if [[ $(uname -sm) != "Linux x86_64" ]]; then
    echo "Run the dudect smoke on native Linux x86-64." >&2
    exit 2
fi

source=timing.c
if [[ $1 == --aead ]]; then
    source=timing_aead.c
    shift
elif [[ $1 == --curve ]]; then
    source=timing_curve.c
    shift
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
revision=dc269651fb2567e46755cfb2a13d3875592968b5
digest=3fb3b2bd7f9e17ae34b7c92518c1311c67342c56facc80da925d85f121b649da
if [[ -n ${DUDECT_HEADER:-} ]]; then
    cp -- "$DUDECT_HEADER" "$work/dudect.h"
else
    curl -fsSL --max-time 60 -o "$work/dudect.h" \
        "https://raw.githubusercontent.com/oreparaz/dudect/$revision/src/dudect.h"
fi
(cd "$work"; echo "$digest  dudect.h" | sha256sum --check)
"${CC:-cc}" -std=c11 -O2 -Wall -Wextra -I"$work" \
    "$(dirname "$0")/$source" "$@" -lm -o "$work/timing"
"$work/timing"
