#!/usr/bin/env python3
"""Write the UCI datasets the learn-* fixtures learn from.

Each dataset of the UCI Machine Learning Repository named in DATASETS below
is fetched as the repository serves it, a zip archive, from its URL and
refused unless it has the SHA-256 pinned beside it.  One file of the
archive is written as Landin source, one test-support module a dataset,
compiler/tests/learn/datasets/NAME/NAME.ldn, which the fixtures import from
the repository's root: the number of samples and features, the features
row by row, and each sample's class, counted from 0 in the order the
dataset's description lists the classes, or its target value.  Nothing
else is changed: a value is the nearest f64 to the file's decimal, written
as the shortest Landin float literal that reads back to it, and the rows
keep the file's order.

    python3 scripts/learn_datasets.py --fetch        # fetch, verify, write
    python3 scripts/learn_datasets.py --check        # the modules are current
    python3 scripts/learn_datasets.py --cache DIR    # archives from DIR
    python3 scripts/learn_datasets.py --csv DIR      # each dataset as CSV,
                                                     # for a reference program

The archives are cached in $LANDIN_INPUTS/uci, or ~/.cache/landin/inputs/uci,
and verified every time they are read; --check reads only the cache and
fails naming what is missing.  The datasets are under CC BY 4.0, whose
notice and the citations it asks for are
compiler/tests/learn/datasets/NOTICE.

Standard library only.
"""
import argparse
import hashlib
import io
import os
from pathlib import Path
import sys
import urllib.request
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'compiler' / 'tests' / 'learn' / 'datasets'
SITE = 'https://archive.ics.uci.edu/static/public/'
AGENT = 'landin-learn-datasets/1'

#  (module name, archive path under SITE, SHA-256 of the archive, the file
#  read from it, its separator, the class column or None, the target column
#  or None, the columns left out, the classes in order or None).  A class
#  column's values are mapped to 0, 1, ... in the order given.
DATASETS = (
    ('iris', '53/iris.zip',
     'd11fe30213d36434a0879aab7cb00ce3c812eb7ba2495874438abff7b7b762e9',
     'bezdekIris.data', ',', 4, None, (),
     ('Iris-setosa', 'Iris-versicolor', 'Iris-virginica')),
    ('wine', '109/wine.zip',
     '2bae62c4481220623579d4c4fb36b55652b6b75e06e49fa1981b8198362dfdab',
     'wine.data', ',', 0, None, (), ('1', '2', '3')),
    ('airfoil', '291/airfoil+self+noise.zip',
     '5c7767ba53ad827d3f48ba1eb9434117f4892df8f10bc4c99e118a9e8a7ae07c',
     'airfoil_self_noise.dat', '\t', None, 5, (), None),
    ('zoo', '111/zoo.zip',
     'd49013253628277182bb172f5ab1bf3befad090b54bbb7e52733c9c9534e240a',
     'zoo.data', ',', 17, None, (0,), ('1', '2', '3', '4', '5', '6', '7')),
)

#  What each module's comment says the dataset is.
DESCRIPTIONS = {
    'iris': ('Fisher\'s Iris data as Bezdek et al. corrected it: four measurements',
             'in centimetres of 150 flowers, 50 of each of three species.'),
    'wine': ('Forina et al.\'s Wine data: thirteen chemical measurements of 178',
             'wines from three cultivars.'),
    'airfoil': ('NASA\'s Airfoil Self-Noise data: frequency, angle of attack, chord',
                'length, free-stream velocity and suction-side displacement thickness',
                'of 1503 wind tunnel runs, and the scaled sound pressure level in',
                'decibels each produced.'),
    'zoo': ('Forsyth\'s Zoo data: fifteen yes-or-no attributes and the number of',
            'legs of 101 animals, each one of seven classes.'),
}

#  The columns a line of a table fills at most, so that the module is in
#  refine fmt's layout without a pass of its own.
WIDTH = 96


class DatasetError(Exception):
    """An archive or a file the generator refuses, and why."""


def cache_dir():
    named = os.environ.get('LANDIN_INPUTS')
    root = Path(named) if named else Path.home() / '.cache' / 'landin' / 'inputs'
    return root / 'uci'


def verified(path, digest):
    data = Path(path).read_bytes()
    found = hashlib.sha256(data).hexdigest()
    if found != digest:
        raise DatasetError('%s has SHA-256 %s, not the pinned %s' % (path, found, digest))
    return data


def open_named(url, timeout):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}),
                                  timeout=timeout)


def fetch(name, archive, digest, cache):
    """The archive's bytes, from the cache or fetched into it."""
    path = cache / ('%s.zip' % name)
    if path.exists():
        try:
            return verified(path, digest)
        except DatasetError:
            path.unlink()
    url = SITE + archive
    data = download.download(url, name, lambda response: response.read(), opener=open_named)
    found = hashlib.sha256(data).hexdigest()
    if found != digest:
        raise DatasetError('%s: %s served SHA-256 %s, not the pinned %s'
                           % (name, url, found, digest))
    cache.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix('.part')
    partial.write_bytes(data)
    partial.replace(path)
    return data


def parse(data, spec):
    """(features, classes or None, targets or None) of a dataset's file."""
    name, _, _, member, separator, label, target, dropped, classes = spec
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        text = archive.read(member).decode('ascii')
    features, labels, targets = [], [], []
    width = None
    for line in text.splitlines():
        if not line.strip():
            continue
        fields = [field.strip() for field in line.split(separator)]
        if width is None:
            width = len(fields)
        if len(fields) != width:
            raise DatasetError('%s: line %r has %d fields, not %d'
                               % (name, line, len(fields), width))
        row = []
        for at, field in enumerate(fields):
            if at == label:
                if field not in classes:
                    raise DatasetError('%s: class %r is not one of %s' % (name, field, classes))
                labels.append(classes.index(field))
            elif at == target:
                targets.append(float(field))
            elif at not in dropped:
                row.append(float(field))
        features.append(row)
    return (features, labels if label is not None else None,
            targets if target is not None else None)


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


def render(spec, features, labels, targets):
    name, archive, digest, member = spec[:4]
    samples, width = len(features), len(features[0])
    lines = ['--  %s' % line for line in DESCRIPTIONS[name]]
    lines += [
        '--  The file %s of the UCI Machine Learning Repository\'s archive' % member,
        '--  %s%s,' % (SITE, archive),
        '--  SHA-256 %s,' % digest,
        '--  written by scripts/learn_datasets.py.  Do not edit it: change the pin',
        '--  in the generator and run it again.  The data is under CC BY 4.0, as',
        '--  compiler/tests/learn/datasets/NOTICE says; only its notation is changed.',
        '',
        '--- The number of samples, the rows of `features`.',
        'public samples: usize = %d' % samples,
        '',
        '--- The number of features of a sample.',
        'public width: usize = %d' % width,
        '',
        '--- The features, sample by sample, in the file\'s order.',
    ]
    lines += table('features', 'f64', [literal(v) for row in features for v in row])
    if labels is not None:
        lines += ['', '--- The number of classes.',
                  'public classes: usize = %d' % len(spec[8]),
                  '', '--- Each sample\'s class, counted from 0.']
        lines += table('labels', 'usize', [str(v) for v in labels])
    if targets is not None:
        lines += ['', '--- Each sample\'s target value.']
        lines += table('targets', 'f64', [literal(v) for v in targets])
    return '\n'.join(lines) + '\n'


def csv(features, labels, targets):
    out = []
    for at, row in enumerate(features):
        last = labels[at] if labels is not None else targets[at]
        out.append(','.join(repr(v) for v in row) + ',' + repr(last))
    return '\n'.join(out) + '\n'


def datasets(cache, fetching):
    """{name: (spec, features, labels, targets)} from the cache, fetching when asked."""
    out = {}
    for spec in DATASETS:
        name, archive, digest = spec[:3]
        path = cache / ('%s.zip' % name)
        if fetching:
            data = fetch(name, archive, digest, cache)
        elif path.exists():
            data = verified(path, digest)
        else:
            raise DatasetError('%s is not cached: run %s --fetch' % (path, sys.argv[0]))
        out[name] = (spec,) + parse(data, spec)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--fetch', action='store_true', help='fetch what is not cached')
    parser.add_argument('--check', action='store_true',
                        help='fail unless every module is what the cache writes')
    parser.add_argument('--cache', type=Path, default=None, help='the archives\' directory')
    parser.add_argument('--csv', type=Path, default=None,
                        help='also write each dataset as NAME.csv into this directory')
    options = parser.parse_args(argv)
    cache = options.cache or cache_dir()
    try:
        found = datasets(cache, options.fetch)
    except (DatasetError, download.DownloadError) as error:
        print('learn_datasets: %s' % error, file=sys.stderr)
        return 1
    written = {OUT / name / ('%s.ldn' % name): render(*value) for name, value in found.items()}
    if options.csv:
        options.csv.mkdir(parents=True, exist_ok=True)
        for name, (_, features, labels, targets) in found.items():
            (options.csv / ('%s.csv' % name)).write_text(csv(features, labels, targets))
    stale = [path for path, text in written.items()
             if not path.exists() or path.read_text(encoding='utf-8') != text]
    if options.check:
        for path in stale:
            print('learn_datasets: %s is not what the generator writes'
                  % path.relative_to(ROOT), file=sys.stderr)
        return 1 if stale else 0
    for path in stale:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(written[path], encoding='utf-8')
        print(path.relative_to(ROOT))
    return 0


if __name__ == '__main__':
    sys.exit(main())
