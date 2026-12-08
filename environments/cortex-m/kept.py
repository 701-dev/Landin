"""A failed Cortex-M job's evidence, bounded so that keeping it cannot run
the job past its limit.

The whole evidence tree of a corpus part is every program's directory:
460,427 files, more than 1.7 GB, in `cortex-m-corpus` of 47990114924,
whose upload then ran from the lane's failure at minute 45 to the job's
60 and was cancelled (D5256).  What explains a failure is the failed
programs' directories and each lane's own records, not the passed
programs'.  So this copies EVIDENCE into KEPT less every passed corpus
program's directory (one whose result.json names a fixture and says
"passed"), and keeps at most MAX_FAILED failed programs' directories, in
order, naming those it left out in KEPT/kept.json beside what it kept.

    python3 environments/cortex-m/kept.py EVIDENCE KEPT
"""
import argparse
import json
from pathlib import Path
import shutil
import sys

#  A change that fails every program fails thousands; the first forty
#  say what the rest would.
MAX_FAILED = 40


def program_status(directory):
    """'passed' or 'failed' for a corpus program's own directory, None
    for any other directory."""
    result = directory / 'result.json'
    if not result.is_file():
        return None
    try:
        data = json.loads(result.read_text(errors='replace'))
    except ValueError:
        return None
    if not isinstance(data, dict) or 'fixture' not in data or 'status' not in data:
        return None
    return 'passed' if data['status'] == 'passed' else 'failed'


def keep(evidence, kept, max_failed=MAX_FAILED):
    """Copy EVIDENCE into KEPT as the module says; returns the record."""
    record = {'evidence': str(evidence), 'passed_programs_left_out': 0,
              'failed_programs_kept': [], 'failed_programs_left_out': [], 'files': 0}

    def walk(source, target):
        for entry in sorted(source.iterdir()):
            if entry.is_symlink():
                continue
            if entry.is_dir():
                status = program_status(entry)
                name = entry.relative_to(evidence).as_posix()
                if status == 'passed':
                    record['passed_programs_left_out'] += 1
                    continue
                if status == 'failed':
                    if len(record['failed_programs_kept']) >= max_failed:
                        record['failed_programs_left_out'].append(name)
                        continue
                    record['failed_programs_kept'].append(name)
                walk(entry, target / entry.name)
            elif entry.is_file():
                target.mkdir(parents=True, exist_ok=True)
                shutil.copy2(entry, target / entry.name)
                record['files'] += 1

    kept.mkdir(parents=True, exist_ok=True)
    if evidence.is_dir():
        walk(evidence, kept)
    (kept / 'kept.json').write_text(json.dumps(record, indent=1) + '\n')
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('kept', type=Path)
    parser.add_argument('--max-failed', type=int, default=MAX_FAILED)
    args = parser.parse_args()
    record = keep(args.evidence, args.kept, args.max_failed)
    print('kept %d files of %s: %d failed programs%s, %d passed programs left out'
          % (record['files'], args.evidence, len(record['failed_programs_kept']),
             ' (%d more left out)' % len(record['failed_programs_left_out'])
             if record['failed_programs_left_out'] else '',
             record['passed_programs_left_out']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
