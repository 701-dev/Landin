#!/usr/bin/env bash
# From the repository root, pass refine and a toml-test checkout.
set -eu
refine=$1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
"$refine" compile --library=. scripts/toml/roundtrip.ldn -o "$work/codec"
python3 scripts/toml/conformance.py "$work/codec" "$2"
"$refine" compile --library=. scripts/toml/manifest.ldn -o "$work/manifest"
mkdir -p "$work/project/cmd/hello"
cat > "$work/project/cmd/hello/main.ldn" <<'LANDIN'
public main: () -> (code: i32) =
    code = 0
end main
LANDIN
if printf '%s\n' 'owner="me"' 'program="hello\nkind library"' | "$work/manifest"; then
    echo 'accepted a newline in a program name' >&2
    exit 1
fi
if printf '%s\n' 'owner="1"' 'program="hello"' | "$work/manifest"; then
    echo 'accepted an owner starting with a digit' >&2
    exit 1
fi
"$work/manifest" > "$work/project/landin.package" <<'TOML'
program = "he\u006clo"
owner = 'me'
TOML
"$refine" build --library=. "$work/project"
"$work/project/.landin/build/default/hello"
