#!/usr/bin/env python3
"""Write the SuiteSparse matrices the sparse-collection fixtures solve.

Each matrix of the SuiteSparse Matrix Collection named in MATRICES below is
fetched as the collection publishes it, a Matrix Market file in a gzipped
tar, from its URL and refused unless it has the SHA-256 pinned beside it.
Its triplets are written as Landin source, one test-support module a
matrix, compiler/tests/sparse/collection/GROUP_NAME/matrix.ldn, which the
fixtures import from the repository's root: the order, whether the file
gives only the lower triangle of a symmetric matrix, and the rows, columns
and values of the triplets in the file's order, counted from 0.  Nothing
else is changed: a value is the nearest f64 to the file's decimal, written
as the shortest Landin float literal that reads back to it.

    python3 scripts/sparse_matrices.py --fetch        # fetch, verify, write
    python3 scripts/sparse_matrices.py --check        # the modules are current
    python3 scripts/sparse_matrices.py --cache DIR    # archives from DIR

The archives are cached in $LANDIN_INPUTS/suitesparse, or
~/.cache/landin/inputs/suitesparse, and verified every time they are read;
--check reads only the cache and fails naming what is missing.  The
matrices are under CC BY 4.0, whose notice and the citations it asks for
are compiler/tests/sparse/collection/NOTICE.

Standard library only.
"""
import argparse
import gzip
import hashlib
import io
import os
from pathlib import Path
import sys
import tarfile
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'compiler' / 'tests' / 'sparse' / 'collection'
SITE = 'https://sparse.tamu.edu/MM/'
AGENT = 'landin-sparse-matrices/1'

#  (group, name, SHA-256 of GROUP/NAME.tar.gz as the collection serves it).
MATRICES = (
    ('HB', 'bcsstk01', 'fbc7d883fbb1048ae7e98b12fd5b7c49fa68e0ec070b60f45047db44f63ba984'),
    ('HB', 'nos4', 'ec2323a5195db153fd6ae32ff537b22eb47f08e73949754b71f8d4104358f10f'),
    ('HB', 'bcsstk05', '804741d7854045ad418f9bb4241a8571adda43ca0761456b0785acf325cba01d'),
    ('HB', '494_bus', '9b2d33c6fe52ee5b4980da1a2d2b78201924a36714234757677fa5c829c483ca'),
    ('HB', 'nos6', 'a0301c38ed91b849571303db581205cfae113565a7938eaa1a7466320f0d03c4'),
    ('HB', 'gr_30_30', '80f8694a3feba713c4a3965b13c0c0b2b96450e2d8901ccd0ef3061baef14cc5'),
    ('HB', 'saylr1', '74828cf657aa007e0ea67c3b85d5c6f906a0529e8d6f3063735f9fae7e8e2f7d'),
    ('Bai', 'pde900', '0da0c74ebe6a7338bc4fa7ccc3e7c804769903e0e99532d613e00111c74a8da9'),
    ('HB', 'sherman4', '2dd9fd2beffbddcc569992d20cd623e6e62c6499443373e00a14982728a84579'),
    ('Bai', 'cdde1', '8f9c50da279584c01b73bb16f41667f35cb503e64cebc0ed2648026840f2fb27'),
    ('HB', 'orsirr_1', 'b8a2035bb0c2f538014017d40c4644de49d80c40d5381933a6c615f80eb31897'),
)

#  The columns a line of a table fills at most, so that the module is in
#  refine fmt's layout without a pass of its own.
WIDTH = 96


class MatrixError(Exception):
    """An archive or a file the generator refuses, and why."""


def module_name(group, name):
    return ('%s_%s' % (group, name)).lower()


def url_of(group, name):
    return '%s%s/%s.tar.gz' % (SITE, group, name)


def cache_dir():
    named = os.environ.get('LANDIN_INPUTS')
    root = Path(named) if named else Path.home() / '.cache' / 'landin' / 'inputs'
    return root / 'suitesparse'


def verified(path, digest):
    data = Path(path).read_bytes()
    found = hashlib.sha256(data).hexdigest()
    if found != digest:
        raise MatrixError('%s has SHA-256 %s, not the pinned %s' % (path, found, digest))
    return data


def open_named(url, timeout):
    """URL opened with a User-Agent of its own: the collection's server
    refuses urllib's with 403."""
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}),
                                  timeout=timeout)


def fetch(group, name, digest, cache):
    """The archive's bytes, from the cache or fetched into it."""
    path = cache / ('%s-%s.tar.gz' % (group, name))
    if path.exists():
        try:
            return verified(path, digest)
        except MatrixError:
            path.unlink()
    url = url_of(group, name)
    data = download.download(url, '%s/%s' % (group, name),
                             lambda response: response.read(), opener=open_named)
    found = hashlib.sha256(data).hexdigest()
    if found != digest:
        raise MatrixError('%s: %s served SHA-256 %s, not the pinned %s'
                          % (name, url, found, digest))
    cache.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix('.part')
    partial.write_bytes(data)
    partial.replace(path)
    return data


def market_text(data, name):
    """The Matrix Market file NAME/NAME.mtx of an archive's bytes."""
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(data)), mode='r:') as archive:
        member = archive.extractfile('%s/%s.mtx' % (name, name))
        if member is None:
            raise MatrixError('%s: the archive has no %s/%s.mtx' % (name, name, name))
        return member.read().decode('ascii')


def parse(text, name):
    """(order, symmetric, triplets) of a square real or integer coordinate file."""
    lines = text.splitlines()
    header = lines[0].split()
    if [word.lower() for word in header[:3]] != ['%%matrixmarket', 'matrix', 'coordinate']:
        raise MatrixError('%s: not a coordinate Matrix Market file' % name)
    field, symmetry = header[3].lower(), header[4].lower()
    if field not in ('real', 'integer') or symmetry not in ('general', 'symmetric'):
        raise MatrixError('%s: a %s %s matrix, not a real general or symmetric one'
                          % (name, field, symmetry))
    body = [line for line in lines[1:] if line.strip() and not line.startswith('%')]
    rows, columns, count = (int(word) for word in body[0].split())
    if rows != columns or len(body) - 1 != count:
        raise MatrixError('%s: not square, or not %d entries' % (name, count))
    triplets = []
    for line in body[1:]:
        i, j, value = line.split()
        i, j = int(i) - 1, int(j) - 1
        if not (0 <= i < rows and 0 <= j < rows) or (symmetry == 'symmetric' and j > i):
            raise MatrixError('%s: entry %s outside the matrix or its lower triangle'
                              % (name, line))
        triplets.append((i, j, float(value)))
    return rows, symmetry == 'symmetric', triplets


def literal(value):
    """The shortest Landin float literal that reads back to VALUE."""
    text = repr(value)
    mantissa, _, exponent = text.partition('e')
    if '.' not in mantissa:
        mantissa += '.0'
    if exponent:
        return '%se%d' % (mantissa, int(exponent))
    return mantissa


def table(name, kind, items):
    """A public array of ITEMS, as many to a line as WIDTH allows."""
    lines = ['public %s: [%d]%s = [' % (name, len(items), kind)]
    line = ''
    for at, item in enumerate(items):
        text = item + (',' if at + 1 < len(items) else '')
        if line and len(line) + 1 + len(text) > WIDTH:
            lines.append(line)
            line = ''
        line = text if not line else line + ' ' + text
        if line == text:
            line = '    ' + text
    lines.append(line)
    lines.append(']')
    return lines


def render(group, name, digest, order, symmetric, triplets):
    shape = ('the lower triangle of a symmetric'
             if symmetric else 'every element of a general matrix')
    lines = [
        '--  %s/%s of the SuiteSparse Matrix Collection, written by' % (group, name),
        '--  scripts/sparse_matrices.py from',
        '--  %s' % url_of(group, name),
        '--  SHA-256 %s.' % digest,
        '--  Do not edit it: change the pin in the generator and run it again.',
        '--  The matrix is under CC BY 4.0, as compiler/tests/sparse/collection/NOTICE',
        '--  says; only its notation is changed.',
        '',
        '--- The matrix\'s order.',
        'public order: usize = %d' % order,
        '',
        '--- Whether the triplets are %s' % shape,
    ]
    if symmetric:
        lines += ['--- matrix, each element below the diagonal standing for itself and its',
                  '--- mirror above it.']
    else:
        lines += ['--- the file stores.']
    lines += [
        'public symmetric: bool = %s' % ('true' if symmetric else 'false'),
        '',
        '--- Each triplet\'s row, counted from 0, in the file\'s order.',
    ]
    lines += table('rows', 'usize', [str(i) for i, _, _ in triplets])
    lines += ['', '--- Each triplet\'s column, counted from 0.']
    lines += table('columns', 'usize', [str(j) for _, j, _ in triplets])
    lines += ['', '--- Each triplet\'s value.']
    lines += table('values', 'f64', [literal(v) for _, _, v in triplets])
    return '\n'.join(lines) + '\n'


def modules(cache, fetching):
    """{path: text} of every module, from the cache, fetching when asked."""
    out = {}
    for group, name, digest in MATRICES:
        path = cache / ('%s-%s.tar.gz' % (group, name))
        if fetching:
            data = fetch(group, name, digest, cache)
        elif path.exists():
            data = verified(path, digest)
        else:
            raise MatrixError('%s is not cached: run %s --fetch' % (path, sys.argv[0]))
        order, symmetric, triplets = parse(market_text(data, name), name)
        module = module_name(group, name)
        out[OUT / module / 'matrix.ldn'] = render(group, name, digest, order,
                                                  symmetric, triplets)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--fetch', action='store_true', help='fetch what is not cached')
    parser.add_argument('--check', action='store_true',
                        help='fail unless every module is what the cache writes')
    parser.add_argument('--cache', type=Path, default=None, help='the archives\' directory')
    options = parser.parse_args(argv)
    cache = options.cache or cache_dir()
    try:
        written = modules(cache, options.fetch)
    except (MatrixError, download.DownloadError) as error:
        print('sparse_matrices: %s' % error, file=sys.stderr)
        return 1
    stale = [path for path, text in written.items()
             if not path.exists() or path.read_text(encoding='utf-8') != text]
    if options.check:
        for path in stale:
            print('sparse_matrices: %s is not what the generator writes'
                  % path.relative_to(ROOT), file=sys.stderr)
        return 1 if stale else 0
    for path in stale:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(written[path], encoding='utf-8')
        print(path.relative_to(ROOT))
    return 0


if __name__ == '__main__':
    sys.exit(main())
