"""From the repository root, compare the two scanner paths on Linux amd64."""
import argparse
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import time

TRIAL = Path('compiler/trial')
FIXTURES = Path('compiler/tests/fixtures')


def run(command, output, source=None, expected=0, rss=False, stderr=None):
    with open(source or os.devnull, 'rb') as inp, output.open('wb') as out:
        usage = output.with_suffix('.rss')
        if rss:
            command = ['time', '-q', '-f', '%M', '-o', usage, *command]
        start = time.perf_counter()
        job = subprocess.run(command, stdin=inp, stdout=out, stderr=stderr)
        elapsed = time.perf_counter() - start
        if job.returncode != expected:
            raise RuntimeError(f'{command} returned {job.returncode}')
    return elapsed * 1000, int(usage.read_text()) if rss else 0


def corpus():
    for path in [*sorted(TRIAL.glob('*/*.ldn')), Path('core/text/locations/index.ldn'),
                 FIXTURES / 'runtime/core-text-byte-positions/main.ldn']:
        yield str(path), path.read_bytes(), False
    for name in ['missing-colon-is-written',
                 'binding-missing-its-name-is-reported-on-its-line']:
        path = FIXTURES / 'negative' / name / 'program.ldn'
        yield name, path.read_bytes(), True
    yield 'layout', b'--- doc  \r\nf: () -> none = -- tail\t\rend f\n', False
    yield 'recovery', b'-- edit\r\nf: (x u8) -> none =\r    foo(1,,2)\nend f\n', True
    yield 'eof', b'f: () -> none =\r\n    foo(\r\n', True
    large = b''.join(f'f{i}: () -> (v: usize) =\n    v = {i}\nend f{i}\n'.encode()
                     for i in range(2500))
    yield 'large', large, False
    yield 'large-edit', large.replace(b'v = 1250\n', b'v = )250\n'), True


def compare(refine, adapter, root):
    module = root / 'module'
    module.mkdir()
    shutil.copy(TRIAL / 'front/parser.ldn', module)
    shutil.copy(TRIAL / 'stage/scan/main.ldn', module)
    scanner = root / 'scan'
    build = [refine, 'compile', '--root=.', '--library=.', '--link=libc',
             module, '-o', scanner]
    builds = []
    for i in range(6):
        scanner.unlink(missing_ok=True)
        builds.append(run(build, root / 'build.log', rss=i == 0))
    print('scanner build median ms, RSS KiB, scanner bytes, adapter bytes',
          round(statistics.median(t for t, _ in builds[1:]), 2),
          max(m for _, m in builds), scanner.stat().st_size, adapter.stat().st_size)

    source, records = root / 'input.ldn', root / 'records'
    reference, trial = root / 'reference', root / 'trial'

    def measure(experimental, quiet=False, rss=False):
        command = [adapter, source]
        duration = peak = 0
        if experimental:
            duration, peak = run([scanner], records, source, rss=rss)
            command.append(records)
        if quiet:
            if not experimental:
                command.append('-')
            command.append('quiet')
        output = trial if experimental else reference
        if not quiet:
            run(command, output)
            return
        with tempfile.TemporaryFile() as timings:
            elapsed, memory = run(command, output, rss=rss, stderr=timings)
            timings.seek(0)
            read, stream, parse = (float(t) * 1000 for t in timings.read().split())
        return dict(total=duration + elapsed, peak=max(peak, memory),
                    scanner=duration, read=read, stream=stream, parse=parse)

    print('case bytes tokens nodes diagnostics record-bytes dump-bytes '
          'reference-ms trial-ms reference-KiB trial-KiB '
          'ada-lex-ms ada-parse-ms scanner-ms read-ms import-ms trial-parse-ms')
    for name, data, malformed in corpus():
        source.write_bytes(data)
        samples = {False: [], True: []}
        measure(False)
        measure(True)
        result = reference.read_bytes()
        if result != trial.read_bytes():
            raise SystemExit(f'{name}: scanner paths disagree')
        for i in range(7 if name.startswith('large') else 2):
            for mode in (False, True) if i % 2 == 0 else (True, False):
                samples[mode].append(measure(mode, quiet=True, rss=i == 0))
            if reference.read_bytes() != trial.read_bytes():
                raise SystemExit(f'{name}: scanner paths disagree')
        nodes, diagnostics = (int(re.search(rb'^' + label + rb' (\d+)$', result,
                                            re.MULTILINE)[1])
                              for label in (b'nodes', b'diagnostics'))
        tokens = len(re.findall(rb'^T ', result, re.MULTILINE))
        spaces = len(re.findall(rb'^S ', result, re.MULTILINE))
        if (bool(diagnostics) != malformed
                or records.stat().st_size != tokens * 13 + spaces * 7):
            raise SystemExit(f'{name}: unexpected diagnostic or token count')
        # The first pair uses GNU time for RSS. Exclude it from every
        # latency median, including the end-to-end wall clock.
        def median(mode, field):
            return round(statistics.median(row[field] for row in samples[mode][1:]), 2)

        print(name, len(data), tokens, nodes, diagnostics, records.stat().st_size,
              len(result), median(False, 'total'), median(True, 'total'),
              samples[False][0]['peak'], samples[True][0]['peak'],
              median(False, 'stream'), median(False, 'parse'),
              median(True, 'scanner'), median(True, 'read'),
              median(True, 'stream'), median(True, 'parse'))

    # A known limit must remain visible until the scanner learns shifts.
    source.write_bytes(b'f: () -> (v: u32) =\n    v = 4 >> 1\nend f\n')
    measure(False)
    measure(True)
    if (b'T GREATER_GREATER ' not in reference.read_bytes()
            or trial.read_bytes().count(b'T GREATER ') != 2):
        raise SystemExit('revisit the shift counterexample')
    print('confirmed shift mismatch')
    for oversized in (b'x' * 524289, b'\n' * 32768):
        source.write_bytes(oversized)
        run([scanner], records, source, expected=2)
        if records.stat().st_size:
            raise SystemExit('partial output on exhaustion')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('refine', type=Path)
    parser.add_argument('adapter', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        compare(args.refine.resolve(), args.adapter.resolve(), Path(work))
