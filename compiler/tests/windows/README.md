# Windows execution

This directory's `check.py` emits with Linux `refine` and executes on
Windows. It selects every runtime fixture whose `targets:` names its
`--target`, `windows-x86-64` by default or `windows-arm64`, compiles each
at the four ordinary profiles, the two specialization profiles where the
fixture asks for them, and at the baseline and `x86-64-v3`, or `armv8-a`
and `armv8.1-a`, where its `levels:` names the higher level, and holds each
program's exit status, output and trap line to its fixture. The complete
lane, or its first shard, also builds `compiler/tests/projects/three` with
`refine build --target=TARGET`, once by default and once at its `big`
profile, and holds `hello.exe` to the statuses 2 and 42 (D6373), and
`compiler/tests/projects/fetched` from its `vendor/` with no cache, holding
its `hello.exe` to 21 (D6395); a lane filtered by `--case` or using
Microsoft's link builds fixtures alone.

The gate splits the lane in two jobs. `windows-emit` runs on Ubuntu with the
checked release compiler and `--prepare-only`, linking with Clang 19, LLD
and nixpkgs' MinGW-w64 import libraries under the name
`x86_64-w64-mingw32-clang`, which is llvm-mingw's: the flake's driver of
that name, the one `nix develop` holds; `windows-runtime`
runs the bundle with `--prepared=DIR` on GitHub's `windows-2025` image,
from a checkout of the same commit and with nothing else but Python. The
bundle also carries this directory's script and the three it imports at
their own paths under `lane/`, as `--prepare-only` writes them, for a
Windows host with no checkout. No tracked path is one Git for Windows
refuses: `check.py` at the root holds every path to that, and a test that
needs such a name writes it at run time. An emitted bundle is not an
execution verdict.

Windows arm64 has the same two jobs, `windows-arm64-emit` and
`windows-arm64-runtime`, the second on GitHub's `windows-11-arm` image.
Ubuntu packages no arm64 MinGW-w64, so the emission job takes the import
libraries from the `aarch64-w64-mingw32` directory of the pinned llvm-mingw
arm64 release, checked against its sha256 (D2348), and links with Clang 19
and LLD under the name `aarch64-w64-mingw32-clang`.

A fixture's `status` is what a POSIX parent reads, the low byte of what
`main` returned; Windows keeps all 32 bits, so the lane compares the low
byte. A failed check ends a Windows program with the trap instruction and
no handler, `ud2` on x86-64 and `brk #1` on arm64, whose exit code is
`STATUS_ILLEGAL_INSTRUCTION`, 0xC000001D, and the lane requires exactly
that for a fixture marked `traps: yes`; one also marked `protected: yes`
is ended by a refused write to read-only memory (D3014), and the lane
requires `STATUS_ACCESS_VIOLATION`, 0xC0000005, instead.
Before it runs anything the lane sets the error mode its programs inherit
and joins a job object that ends a process an exception ends without
asking Windows Error Reporting, which every child joins with it. The error
mode alone keeps WER's dialog away but not WER: with several traps at once
most still started a `WerFault` that ran for seconds, enough to push an
outcome past its limit on a host where WER is on, as it is off on GitHub's
images (D2474).

The selection refuses a fixture naming the target that asks for what
the lane does not run: a C library (`link:`), a C archive or shared
object, or library directories, and C peers outside the ABI kind. The
bundle carries the files a fixture names in `run_files` and `stdin` under `inputs/`, and a
program is given the copies. Each outcome runs in a working directory of
its own under the bundle's `work/`, holding copies of those files too,
since the profiles of one fixture run at once and a fixture may make files
where it runs (D2273).

`--kind=abi` selects the ABI fixtures whose `targets:` name the target
instead, each with an independently compiled C peer (D2473). A C peer's
program is the C runtime's, whose `main` calls into the Landin code, so
emission writes each fixture's assembly and copies its peer's sources,
and execution compiles each peer with `--cc`, llvm-mingw's Clang for the
target, `-std=c11 -O2 -Wall -Wextra -Werror` and the fixture's `c-args`,
then links it with the assembly, the C runtime llvm-mingw carries and the
import libraries `platform/windows` names, dropping what nothing reaches.
The flake's MinGW drivers have the import libraries but no C headers or
runtime, so the link runs where llvm-mingw's own Clang is: in the gate,
`windows-emit` and `windows-arm64-emit` prepare the bundle and
`windows-runtime` and `windows-arm64-runtime` run it with the pinned
llvm-mingw release for Windows, checked against its sha256. A complete
selection must hold FreeBSD's required C peers, those of
`compiler/tests/freebsd/check.py`'s `ABI_REQUIRED`. On a Windows host:

```sh
python compiler\tests\windows\check.py --kind=abi --prepared=DIR ^
    --cc=LLVM-MINGW\bin\x86_64-w64-mingw32-clang.exe --output=EVIDENCE
```

The hosted providers are written over `platform/windows` on Windows
(D2270 to D2272), so a fixture over `hosted/` names the target unless it
needs POSIX itself: a fixture that imports `platform/posix`, starts
`/bin/sh`, opens `/dev/null` or holds an errno's POSIX number does not.
A Windows-only fixture, `runtime/windows-run-programs`, starts the command
processor in place of a shell, and `runtime/windows-level-check` holds the
entry's check of the processor's level, which every image above the
baseline makes before it reads its command line (D2475).

## Running it locally

On Linux, `nix develop` gives the drivers: its `x86_64-w64-mingw32-clang`
is the flake's Clang 19 for MinGW with LLD and nixpkgs' MinGW-w64 import
libraries, and its `aarch64-w64-mingw32-clang` the same Clang over the
pinned llvm-mingw release's arm64 import libraries. nixpkgs' Wine runs
x86-64 programs:

```sh
nix develop
nix shell nixpkgs#wine64 -c python3 compiler/tests/windows/check.py \
    --refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine" \
    --runner=wine --output="$(mktemp -d)/windows"
```

The lane makes a Wine prefix of its own under the output directory and
turns off Wine's debugger there, which Wine would otherwise start for every
trap, and it leaves out the one line Wine writes when a trap ends a program,
which Windows does not. Wine is development feedback: the gate's Windows
runner is the verdict. `--case=NAME`, the fixture directory's bare name,
repeats and is visibly filtered; `--prepare-only` and `--prepared=DIR`
split the stages as the gate does, and on Windows the second needs no
`--runner`. A lane runs every build, and every outcome of the builds that
succeeded, before it reports, then lists every failed build and every
failed outcome, one line each, and exits 1; `--prepare-only` fails on a
failed build after writing the rest. Each transcript, status file and
`summary.json` is in the output directory.

The same shell runs the link checks each emission job runs first, on
every target whose driver is on PATH: an image named without `.exe`, a
failed link, and two `--debug=full` links that must be the same bytes
(D2485, D2486):
`LANDIN_REFINE=REFINE python3 -m unittest scripts.tests.test_cli_native.NativeWindowsLink`.

An arm64 Windows program runs on an arm64 Windows machine, as "On a
Windows host" below says. A Windows 11 arm64 guest under KVM on an arm64
Linux host is one: it has run the whole `windows-arm64-runtime` corpus,
the ABI kind and the LLDB source sessions from their bundles, but its
LLDB lost a single step every few dozen, so the stack switch's stepping
session timed out there; on the gate's runner the same LLDB loses about
one in five thousand, which the lane's second attempt below absorbs. Wine runs
an arm64 program only on an arm64 Linux host, and has not been tried.
On an x86-64 host `--target=windows-arm64 --prepare-only` emits and links
the whole corpus, which finds every refusal and link failure; the gate's
arm64 runner is the execution verdict.

On a Windows host with llvm-mingw or MSYS2's CLANG64 toolchain, `refine`
itself is not yet built for Windows, so emission stays on Linux.

## Debugger sessions

`debug.py` runs the Windows debugger's sessions (D2292): LLDB as
llvm-mingw's release for Windows ships it, `lldb.exe` and `lldb-dap.exe`,
over the CodeView and PDB of `--debug=full` images. It compiles
`compiler/tests/freebsd/debug.ldn` at the four profiles and holds each
LLDB batch session to `compiler/tests/debugging/lldb_batch.py`'s verdict,
the one FreeBSD's and Linux's LLDB lanes hold: the source-line stop, the
frames, the locals and the caller's, the step out and the exit status. It
compiles `compiler/tests/dap/main.ldn`, the program every DAP lane debugs,
and runs `compiler/tests/dap/session.py`'s session through `refine dap`
relaying `lldb-dap.exe`, the program's own output among its checks.

It compiles the stack switch's workload, `runtime/stack-switch-frames`, at
the same profiles and runs `compiler/tests/debugging/switch_frames.py`'s
session over each, as FreeBSD's lane does: plain LLDB commands that stop in
the second fibre, then step two switches an instruction at a time and hold
the leaving and resumed fibres' frames at every instruction (D469). The
count of the switch routine's instructions comes from the assembly
`--debug=full` keeps beside the image, `NAME.exe.s`, since a PE image's
symbols are in its PDB; the session breaks on the routine by name, which is
how LLDB finds a PDB's procedure, and asks for the instruction at every stop
(D2481). Each session's verdict is in `switch-frames.json` beside the
transcripts.

On arm64 LLDB now and then loses a `thread step-inst`: the thread runs on
as if continued, to the next switch's breakpoint or to the program's exit,
about one session in fifty on the gate's runner. Every step the session
makes stays in the switch routine or returns from it, where no breakpoint
is, so a step that ends at a breakpoint or at the exit is a lost one, and
the lane runs that session again, up to three times in all (D2970), on
every gate, and records it as noise the job retried (D4391). It keeps each
lost attempt's transcript as `LABEL.lost-N.transcript`, names the lost
steps in `switch-frames.json`, and holds the last attempt's stops as it
holds every other session's.

`debug.py` also compiles `compiler/tests/debugging/registers.ldn` at `speed`, where
D339 copies `inline_leaf` into `inline_outer`, and runs the copy session:
a stop at a line inside the copy, which must be `inline_leaf`'s frame with
its own `base` and `doubled` above `inline_outer`'s with its `first`, and
the backtrace `inline_leaf`, `inline_outer`, `main` (D2964).

The gate splits it as it splits the corpus: `windows-emit` adds
`--prepare-only` and keeps a second bundle, and `windows-debugger` runs it
on `windows-2025`, the LLDB sessions natively with `--prepared=DIR`, then
the `refine dap` session from WSL on the same runner with `--prepared=DIR
--dap`, since `refine` runs on Linux: WSL starts `lldb-dap.exe` as a
Windows program, which `refine dap` reaches through a PowerShell relay
over a loopback connection only it can make (D5679), since over the
standard streams WSL gives it the adapter deadlocks in about half of all
sessions (D2351). The job fetches llvm-mingw's archive and checks it against
the sha256 `environments/pins.sh` names. The DAP program is compiled from
`/tmp/landin-windows-dap/main.ldn`, a path WSL recreates, because a
debugger finds a breakpoint's source by the path the program recorded.

`windows-arm64-emit` and `windows-arm64-debugger` do the same for
`--target=windows-arm64` on `windows-11-arm`, with llvm-mingw's arm64
release and the Linux arm64 release `refine` from `arm64-release-build`.
The runner enables WSL 1, which the setup action installs, but the
action's distribution is x86-64's, which WSL 1 on arm64 cannot run; the
job imports Ubuntu's arm64 base system from its pinned archive instead and
installs Python there (D2348).

Locally, Wine runs both, the Windows debugger debugging a Windows program
under Wine. `--lldb` and `--lldb-dap` take a command, so a wrapper that
runs the release's executables under Wine serves:

```sh
nix develop
dir=$(mktemp -d)
curl -fsSL -o "$dir/llvm-mingw.zip" \
  https://github.com/mstorsjo/llvm-mingw/releases/download/20261117/llvm-mingw-20261117-ucrt-x86_64.zip
sha256sum "$dir/llvm-mingw.zip"   # the sha256 environments/pins.sh names
unzip -q "$dir/llvm-mingw.zip" -d "$dir"
wine=$(nix build --no-link --print-out-paths nixpkgs#wine64)/bin/wine
for tool in lldb lldb-dap; do
  printf '#!/bin/sh\nexport WINEPREFIX=%s/wine WINEDEBUG=-all\nexec %s %s/llvm-mingw-20261117-ucrt-x86_64/bin/%s.exe "$@"\n' \
    "$dir" "$wine" "$dir" "$tool" > "$dir/$tool-wine"
  chmod +x "$dir/$tool-wine"
done
python3 compiler/tests/windows/debug.py \
    --refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine" \
    --lldb="$dir/lldb-wine" --lldb-dap="$dir/lldb-dap-wine" \
    --output="$dir/debugger"
```

LLDB's embedded Python writes a traceback at start under Wine, which is
harmless. Wine puts a recorded POSIX path on its `Z:` drive where Windows
puts it on the current one; `refine dap` reads either back (D2292). Wine is
development feedback: the gate's Windows runner is the verdict.

## Microsoft's link

`--link=microsoft` runs the same corpus through Microsoft's toolchain, the
optional second one (D2327). refine cannot run where Microsoft's linker
does, so emission gives refine a recording driver named for the target's
Microsoft triple, `x86_64-pc-windows-msvc-clang` or, under
`--target=windows-arm64`, `aarch64-pc-windows-msvc-clang` (D2387), the
name that selects the policy; it keeps each assembly and the link command
refine chose, beside the executables' places in the bundle. Execution runs
each command with `--driver`, a Clang, before it runs the program: it
asks the driver for its commands with `-###` and runs each itself, so that
`LABEL.link.log` keeps the driver's account, each command, all it wrote
and its exit status, the linker's own included, which Clang's driver
reports only as a signal when `link.exe` crashes (D4392). Where the gate
allows a retry, a link that exits non-zero runs again, each failed
attempt's log kept as `LABEL.attempt-N.link.log` (D4393). In the gate
`windows-emit` and `windows-arm64-emit` prepare this bundle too, and the
`windows-microsoft` job runs x86-64's on `windows-2025` and
`windows-arm64-microsoft` arm64's on `windows-11-arm`, each with the
Clang of llvm-mingw's pinned release and `--expect-linker=link.exe`, so a
link that reached any linker but Visual Studio's fails.

The gate also names the Microsoft tools themselves (D2969):
`--msvc-toolset=` and `--windows-sdk=` take the versions
`environments/pins.sh` names, `LANDIN_MSVC_TOOLSET_VERSION` and
`LANDIN_WINDOWS_SDK_VERSION`. The lane finds that MSVC toolset, with a
`link.exe` for the target, among the Visual Studio installations
`vswhere.exe` lists, and that SDK's import libraries under `Windows
Kits\10`, and gives Clang `-Xmicrosoft-visualc-tools-root` and the
`-Xmicrosoft-windows-sdk-` options, which llvm-mingw's Clang needs: built
without Visual Studio's setup interface, it finds no installation by
itself. Each link must then run that toolset's `link.exe` and read that
SDK's libraries, since Clang takes another SDK without a word when the one
named is missing. `summary.json` names the driver's version, the Visual
Studio installation, the toolset, the SDK, the linker's own version and
every linker that ran.

Microsoft's licence keeps these tools on the runner image, which GitHub
updates, so a job can find a pinned version gone. It then refuses before
it links, naming the toolsets or SDKs the image carries. To move the pin,
choose one of those, change it in `environments/pins.sh` and
`compiler/ada/TOOLCHAIN.md`, which `python3 check.py` holds to agree, and
let both jobs show the corpus passing with it. Pinned at Visual Studio
2022's last toolset, which Visual Studio 2026 installs beside its own and
does not update, the job should rarely meet this.

Locally, LLVM's `lld-link` stands in for `link.exe` and MinGW-w64's
import libraries for the Windows SDK's. `nix develop` puts `lld-link`
beside `clang-19`, which is the bare Clang when a command names its
target, as refine's does here; nixpkgs' `clang` is a wrapper for Linux
that adds options the MSVC target refuses. `lld-link` reads an import
library by the name Microsoft gives it, `NAME.lib`, from the directories
`LIB` names, so a directory of copies serves:

```sh
nix develop
lib="$(mktemp -d)"
for name in kernel32 bcrypt synchronization ws2_32 iphlpapi; do
    cp "$(x86_64-w64-mingw32-clang -print-file-name=lib$name.a)" "$lib/$name.lib"
done
nix shell nixpkgs#wine64 -c env LIB="$lib" python3 compiler/tests/windows/check.py \
    --refine="$PWD/compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine" \
    --link=microsoft --linker=lld --driver=clang-19 --runner=wine \
    --output="$(mktemp -d)/windows-microsoft"
```

The names are the `linker.library` lines of `platform/windows`. This
checks refine's link command, the assembly under Clang's MSVC target and
the programs, but not Microsoft's linker, which only the gate's Windows
runner has. For arm64 the same libraries come from llvm-mingw's
`aarch64-w64-mingw32` directory and the command adds
`--target=windows-arm64`; the links run, but nothing local runs the
programs, so the `windows-arm64-microsoft` job is the only verdict.

## On a Windows host

refine runs on Linux, so emission stays there and a Windows machine runs
the bundles, as the gate's jobs do. Each `--prepare-only` output carries
its lane under `lane/`; copy the output directory to the Windows machine
and run, from Windows' own Python, either that lane or a checkout's of the
same commit:

```sh
python DIR\lane\compiler\tests\windows\check.py --prepared=DIR --output=EVIDENCE
```

with `--target=windows-arm64` for an arm64 bundle. A `--link=microsoft`
bundle also needs `--driver=` a Clang for the MSVC target,
`--expect-linker=link.exe`, and Visual Studio's C++ build tools for the
architecture and the Windows SDK. LLVM's Windows release finds them
without a developer prompt; llvm-mingw's Clang, as the gate runs, needs
`--msvc-toolset=` and `--windows-sdk=` naming versions the machine has. The debugger bundle runs with
`debug.py --prepared=DIR --lldb=PATH\lldb.exe`, llvm-mingw's LLDB for
Windows; its `--dap` step runs in WSL 1, with a Linux `refine` there and
the bundle and `lldb-dap.exe` at their `/mnt/c` paths, as the gate's
`windows-debugger` job does.
