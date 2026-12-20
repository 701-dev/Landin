#!/bin/sh
#  Install Landin's compiler, refine, from a release archive.
#
#    curl -fsSL https://www.701.dev/install.sh | sh
#    curl -fsSL https://www.701.dev/install.sh | sh -s -- --version 0.2.11 --dir ~/opt/landin
#
#  It names the release archive for the host it runs on, downloads it and
#  the .sha256 published beside it, refuses an archive whose digest
#  differs, unpacks it into a directory of its own and says what to put on
#  PATH.  It asks for nothing and changes nothing outside that directory:
#  no shell profile is edited and nothing is run as root.
#
#  The archive holds bin/refine, the commands it runs from libexec/landin
#  and the standard library under lib/landin, which refine finds beside
#  itself.  docs/install.md, "Installing Landin", names the other routes:
#  Homebrew, a container, nix and building from source.
#
#  This is the copy in the repository, https://github.com/701-dev/Landin,
#  file install.sh; the site serves it unchanged.  Read it before you pipe
#  it into a shell.
#
#  Options:
#    --version VERSION  install that release, 0.2.11 or v0.2.11; the
#                       newest release when not given
#    --dir DIR          install into DIR; $HOME/.landin when not given.  A
#                       DIR holding an earlier install and nothing else is
#                       replaced; any other DIR that is not empty, a
#                       shared prefix such as /usr/local among them, is
#                       refused.
#    --platform NAME    install the archive for NAME rather than for this
#                       host: x86_64-linux, aarch64-linux, aarch64-darwin
#                       or x86_64-freebsd.  The FreeBSD archive is
#                       published from the release after 0.2.11.
#    --variant NAME     on Linux, static or dynamic; static when not given.
#                       The static archive's refine has glibc linked into
#                       it and runs on any Linux.  The dynamic one uses the
#                       system's glibc, which must be 2.38 or later.
#                       Releases of 0.2.11 and earlier have the dynamic
#                       one alone, under the static one's name.
#    --list             print the archive and checksum names the release
#                       publishes for every platform, and install nothing
#    --help             print this text
#
#  The macOS archive needs macOS 26 or later, and on an earlier macOS the
#  script refuses before downloading anything.
#
#  LANDIN_RELEASES names where releases are read from, by default
#  https://github.com/701-dev/Landin/releases: VERSION's archive is
#  $LANDIN_RELEASES/download/vVERSION/landin-VERSION-PLATFORM.tar.gz, and
#  $LANDIN_RELEASES/latest redirects to the newest release's tag.

set -eu

releases=${LANDIN_RELEASES:-https://github.com/701-dev/Landin/releases}
repository=701-dev/Landin
platforms="x86_64-linux aarch64-linux aarch64-darwin x86_64-freebsd"
#  The oldest macOS the macOS archive runs on, the major version of its
#  refine's `minos`, which the release workflow checks against this line.
macos_minimum=26

say() { printf 'install.sh: %s\n' "$*"; }
refuse() { printf 'install.sh: %s\n' "$*" >&2; exit 1; }

usage() {
    sed -n '/^#  Options:/,/^set -eu/p' "$0" | sed '$d; s/^#  \{0,1\}//'
}

other_routes() {
    cat >&2 <<EOF
install.sh: the release archives serve Linux on x86-64 and arm64, macOS
install.sh: $macos_minimum or later on Apple Silicon, and FreeBSD on x86-64.
install.sh: Elsewhere, install Landin
install.sh: with nix:     nix profile install github:$repository
install.sh: or build it from source, as "Installing Landin" says:
install.sh:   https://github.com/$repository/blob/main/docs/install.md#from-source
EOF
}

version=
dir=
platform=
variant=
list=no
native=no
while [ "$#" -gt 0 ]; do
    case $1 in
        --version) [ "$#" -ge 2 ] || refuse "--version needs a version, such as 0.2.11"
                   version=$2; shift 2 ;;
        --version=*) version=${1#--version=}; shift ;;
        --dir) [ "$#" -ge 2 ] || refuse "--dir needs a directory"
               dir=$2; shift 2 ;;
        --dir=*) dir=${1#--dir=}; shift ;;
        --platform) [ "$#" -ge 2 ] || refuse "--platform needs one of: $platforms"
                    platform=$2; shift 2 ;;
        --platform=*) platform=${1#--platform=}; shift ;;
        --variant) [ "$#" -ge 2 ] || refuse "--variant needs static or dynamic"
                   variant=$2; shift 2 ;;
        --variant=*) variant=${1#--variant=}; shift ;;
        --list) list=yes; shift ;;
        --help|-h)
            if [ -f "$0" ] && grep -q '^#  Options:' "$0" 2>/dev/null; then
                usage
            else
                echo "usage: install.sh [--version VERSION] [--dir DIR] [--platform NAME] [--variant static|dynamic] [--list]"
                echo "The script's own text explains each: https://www.701.dev/install.sh"
            fi
            exit 0 ;;
        *) refuse "unknown option $1; --help lists the options" ;;
    esac
done

command -v curl > /dev/null 2>&1 \
    || refuse "curl is needed to download the release; install it and run this again"

#  The archive this host runs, by the names the release workflow publishes.
host_platform() {
    system=$(uname -s)
    reported=$(uname -m)
    machine=$reported
    case $machine in
        x86_64|amd64) machine=x86_64 ;;
        aarch64|arm64) machine=aarch64 ;;
    esac
    case "$system/$machine" in
        Linux/x86_64|Linux/aarch64) echo "$machine-linux" ;;
        FreeBSD/x86_64) echo x86_64-freebsd ;;
        Darwin/aarch64)
            running=$(sw_vers -productVersion 2>/dev/null || echo unknown)
            case ${running%%.*} in
                ''|*[!0-9]*) ;;
                *) if [ "${running%%.*}" -lt "$macos_minimum" ]; then
                       say "the macOS archive needs macOS $macos_minimum or later; this Mac runs macOS $running" >&2
                       other_routes; exit 1
                   fi ;;
            esac
            echo aarch64-darwin ;;
        Darwin/x86_64)
            say "no release archive serves macOS on an Intel processor" >&2
            other_routes; exit 1 ;;
        *)
            say "no release archive serves $system on $reported" >&2
            other_routes; exit 1 ;;
    esac
}

if [ -n "$platform" ]; then
    case " $platforms " in
        *" $platform "*) ;;
        *) refuse "no release archive is named for $platform; the platforms are: $platforms" ;;
    esac
elif [ "$list" = no ]; then
    platform=$(host_platform)
    native=yes
fi

#  The newest release: $releases/latest redirects to .../tag/vVERSION.
version=${version#v}
if [ -z "$version" ]; then
    latest=$(curl -fsSL -o /dev/null -w '%{url_effective}' "$releases/latest") \
        || refuse "could not reach $releases/latest to find the newest release"
    case $latest in
        */tag/v*) version=${latest##*/tag/v} ;;
        *) refuse "$releases/latest led to $latest, which names no release tag; name one with --version" ;;
    esac
fi
case $version in
    ''|*[!0-9.]*|.*|*.|*..*) refuse "$version is not a release version, such as 0.2.11" ;;
esac

case $variant in
    ''|static|dynamic) ;;
    *) refuse "--variant is static or dynamic, not $variant" ;;
esac
case "$platform/$variant" in
    *-darwin/?*) refuse "--variant chooses between the Linux archives; macOS has one" ;;
    *-freebsd/?*) refuse "--variant chooses between the Linux archives; FreeBSD has one" ;;
esac

#  The names the release workflow publishes: on Linux the static archive
#  under the platform's name and the dynamic one with -dynamic after it.
if [ "$list" = yes ]; then
    for one in $platforms; do
        for suffix in '' -dynamic; do
            case "$one/$suffix" in *-linux/*|*/) ;; *) continue ;; esac
            echo "landin-$version-$one$suffix.tar.gz"
            echo "landin-$version-$one$suffix.tar.gz.sha256"
        done
    done
    exit 0
fi

suffix=
if [ "$variant" = dynamic ]; then
    suffix=-dynamic
fi
archive="landin-$version-$platform$suffix.tar.gz"
url="$releases/download/v$version/$archive"

if [ -z "$dir" ]; then
    [ -n "${HOME:-}" ] || refuse "HOME is not set; name a directory with --dir"
    dir="$HOME/.landin"
fi
case $dir in
    /*) ;;
    *) dir="$(pwd)/$dir" ;;
esac
if [ -e "$dir" ] && [ ! -d "$dir" ]; then
    refuse "$dir is not a directory"
fi
#  An earlier install holds what an archive does and nothing else, since
#  replacing it deletes the whole directory.  A shared prefix holding one
#  among other files, /usr/local or ~/.local with an archive unpacked into
#  it by hand, is refused.  holds_only DIR NAME... fails when DIR holds an
#  entry not named, which it leaves in $stranger.
holds_only() {
    holder=$1
    shift
    for entry in "$holder"/* "$holder"/.[!.]* "$holder"/..?*; do
        [ -e "$entry" ] || [ -L "$entry" ] || continue
        known=no
        for name in "$@"; do
            [ "${entry##*/}" = "$name" ] && known=yes
        done
        [ "$known" = yes ] || { stranger=$entry; return 1; }
    done
}
replacing=no
stranger=
if [ -d "$dir" ] && [ -n "$(ls -A "$dir")" ]; then
    if [ -x "$dir/bin/refine" ] && [ -d "$dir/lib/landin" ]; then
        if holds_only "$dir" bin lib libexec LICENSE LICENSE-MIT LICENSE-APACHE \
                LICENSE-GLIBC NOTICE-GLIBC \
            && holds_only "$dir/bin" refine \
            && holds_only "$dir/lib" landin \
            && holds_only "$dir/libexec" landin; then
            replacing=yes
        else
            refuse "$dir holds an install of refine, and also $stranger, which an install does not hold; replacing the install would delete it.  Name a directory of Landin's own with --dir"
        fi
    else
        refuse "$dir is not empty and holds no earlier install; name another with --dir"
    fi
fi

if command -v sha256sum > /dev/null 2>&1; then
    digest() { sha256sum "$1" | cut -d' ' -f1; }
elif command -v shasum > /dev/null 2>&1; then
    digest() { shasum -a 256 "$1" | cut -d' ' -f1; }
elif command -v sha256 > /dev/null 2>&1; then
    digest() { sha256 -q "$1"; }
else
    refuse "sha256sum, shasum or sha256 is needed to check the archive; install one and run this again"
fi

parent=$(dirname "$dir")
mkdir -p "$parent"
work=$(mktemp -d "$parent/.landin-install.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM

asked="a release${suffix:+ with a dynamic archive}"
case $platform in
    *-freebsd) asked="a release with a FreeBSD archive, one after 0.2.11" ;;
esac
say "downloading Landin $version for $platform"
say "  $url"
curl -fSL --progress-bar -o "$work/$archive" "$url" \
    || refuse "could not download $url; is $version $asked? $releases lists them"
curl -fsSL -o "$work/$archive.sha256" "$url.sha256" \
    || refuse "could not download $url.sha256"

expected=$(cut -d' ' -f1 < "$work/$archive.sha256")
named=$(sed -n 's/^[0-9a-f]*  *\**//p' < "$work/$archive.sha256")
case $expected in
    *[!0-9a-f]*|'') refuse "$archive.sha256 holds no SHA-256 digest" ;;
esac
[ "${#expected}" -eq 64 ] || refuse "$archive.sha256 holds no SHA-256 digest"
[ "$named" = "$archive" ] || refuse "$archive.sha256 names $named, not $archive"
actual=$(digest "$work/$archive")
if [ "$actual" != "$expected" ]; then
    refuse "$archive does not match its checksum: it is $actual, and $archive.sha256 says $expected.  Nothing was installed; download it again, and if it still differs report it at https://github.com/$repository/issues"
fi
say "checksum matches $archive.sha256"

mkdir "$work/prefix"
tar -xzf "$work/$archive" -C "$work/prefix" \
    || refuse "could not unpack $archive; nothing was installed"
[ -x "$work/prefix/bin/refine" ] && [ -d "$work/prefix/lib/landin" ] \
    || refuse "$archive holds no bin/refine and lib/landin; nothing was installed"

#  The static Linux archive's refine, from 0.2.12, has glibc linked into
#  it and starts on any Linux, musl and NixOS ones among them.  The
#  dynamic archive and the archives of 0.2.11 and earlier do not: they ask for glibc 2.38 or later and its loader at the
#  standard path.  An archive for this host whose refine does not start
#  here is refused rather than installed.
if [ "$native" = yes ]; then
    if ! started=$("$work/prefix/bin/refine" version 2>&1); then
        say "refine $version from $archive does not start on this host; nothing was installed." >&2
        printf '%s\n' "$started" | sed -n '1,3s/^/install.sh:   /p' >&2
        case $platform in
            *-linux)
                if [ "$variant" = dynamic ]; then
                    say "The dynamic Linux archive needs glibc 2.38 or later and its loader;" >&2
                    say "the static one, without --variant, starts on any Linux." >&2
                else
                    say "The Linux archives of 0.2.11 and earlier need glibc 2.38 or later and its loader;" >&2
                    say "a later release's archive starts on any Linux." >&2
                fi ;;
        esac
        other_routes; exit 1
    fi
fi

#  The new install is complete before the old one is moved aside, so an
#  interrupted run leaves one or the other: an interruption between the
#  two moves puts the earlier install back before the work directory it
#  was moved into is deleted.
if [ "$replacing" = yes ]; then
    trap 'if [ ! -e "$dir" ] && [ -d "$work/earlier" ]; then mv "$work/earlier" "$dir"; fi; rm -rf "$work"' EXIT
    mv "$dir" "$work/earlier"
elif [ -d "$dir" ]; then
    rmdir "$dir"
fi
mv "$work/prefix" "$dir"
say "installed refine $version in $dir"

if command -v gh > /dev/null 2>&1; then
    cat <<EOF
install.sh: The checksum says the archive arrived whole, not who built it.
install.sh: With the GitHub CLI you can check that the release workflow did:
  gh release download v$version --repo $repository --pattern $archive
  gh attestation verify $archive --repo $repository \\
    --signer-workflow $repository/.github/workflows/release.yml \\
    --source-ref refs/tags/v$version --deny-self-hosted-runners
EOF
fi

case ":${PATH:-}:" in
    *":$dir/bin:"*)
        say "$dir/bin is on your PATH already; run: refine version" ;;
    *)
        cat <<EOF
install.sh: To run refine, put $dir/bin on your PATH.  For this shell:
  export PATH="$dir/bin:\$PATH"
install.sh: and add that line to your shell's startup file, such as
install.sh: ~/.profile, ~/.bashrc or ~/.zshrc, for the next ones.
install.sh: Then run: refine version
EOF
        ;;
esac
case $platform in
    *-linux) say "refine run links with the system's GCC driver, gcc; install it if you have none." ;;
    *-darwin) say "refine run links with Xcode's command-line tools: xcode-select --install" ;;
    *-freebsd) say "refine run links with the base system's cc and binutils' as: pkg install binutils" ;;
esac
