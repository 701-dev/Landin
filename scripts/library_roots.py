"""The roots of Landin's library, read from the compiler's own table.

`compiler/ada/src/modules/landin-library_roots.ads` holds one row a root,
its name and where its modules are available (D4238).  The scripts that
name the roots read them here rather than naming them again, so a new root
is one row in that package and nothing else.
"""

import re
from pathlib import Path

TABLE = (Path(__file__).resolve().parent.parent
         / "compiler/ada/src/modules/landin-library_roots.ads")


def rows(table=TABLE):
    """The table's rows, in its order: each (name, availability), the
    availability one of `Everywhere`, `Hosted` or `Scoped`."""
    text = Path(table).read_text(encoding="utf-8")
    names = dict(re.findall(
        r'(?m)^\s*(\w+)\s*:\s*aliased constant String\s*:=\s*"([a-z0-9_]+)";',
        text))
    found = re.search(r"(?s)Rows : constant array[^:]*:=\s*\[(.*?)\];",
                      text)
    if not found:
        raise ValueError("%s holds no Rows aggregate" % table)
    result = []
    for constant, available in re.findall(
            r"\(\s*(\w+)'Access\s*,\s*(\w+)\s*\)", found.group(1)):
        if constant not in names:
            raise ValueError("%s names %s, which it does not declare"
                             % (table, constant))
        result.append((names[constant], available))
    if not result:
        raise ValueError("%s's Rows aggregate holds no row" % table)
    return result


ROOTS = tuple(name for name, _ in rows())


def listed(conjunction="and", roots=ROOTS):
    """The roots as prose joins them: "core, hosted, platform, numeric and
    strings"."""
    if len(roots) == 1:
        return roots[0]
    return ", ".join(roots[:-1]) + " %s %s" % (conjunction, roots[-1])
