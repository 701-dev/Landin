"""The target matrix: what runs on which target, counted from the fixtures.

`docs/target-matrix.md` holds the page's prose.  This module counts, for
every target, the programs the gate runs there, and sets the tables the
page shows into the sections that prose opens: where refine runs, the
targets, the language's constructs and the library's modules.

The first table is a record, `compiler/tests/hosts.json`: which host
emits for which target is a fact of the gate's lanes that no file states,
so the record states it and `host_faults` holds it to the sources it can
be held to.  Nothing else here is written by hand.  A cell is a count of runtime and ABI
fixtures, read from the two records the lanes themselves select by:

- a fixture's `targets:`, which names the hosted lanes that run it
  (`compiler/tests/README.md`, Lanes);
- `compiler/tests/cortex-m/corpus.json`, the firmware corpus's inventory,
  which says what each emulator lane does with a fixture: `execute`,
  `refuse`, `restriction`, or a `limit` its map cannot hold.

A fixture counts toward a construct it names in `constructs:` and toward
a library module one of its `.ldn` files imports.  So a count is a claim
the fixtures make and no measurement of a target's quality: a construct no
program names has a zero where it works.

Standard library only, as the rest of the site build is.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "compiler" / "tests"))

import fixture_meta  # noqa: E402

CORPUS = "compiler/tests/cortex-m/corpus.json"
ROOTS = ("core", "numeric", "strings", "hosted", "platform")
IMPORT = re.compile(r"^\s*import\s+((?:%s)/[\w/]+)" % "|".join(ROOTS), re.M)

#  The columns, hosted first.  A hosted column is a target as `refine
#  --target=` spells it, counted from `targets:`.  The firmware columns
#  are lanes of the corpus, with a second Cortex-M column because the first one's 32 KiB map leaves out most of the library and
#  would read as Cortex-M lacking what only that map cannot hold.
HOSTED = ("linux-x86-64", "linux-arm64", "linux-rv64", "darwin-arm64",
          "freebsd-x86-64", "freebsd-arm64", "windows-x86-64",
          "windows-arm64")
COLUMNS = [dict(key=name, group="hosted", label=name.split("-", 1)[0],
                sub=name.split("-", 1)[1],
                says="the fixtures whose `targets:` name " + name)
           for name in HOSTED] + [
    dict(key="cortex-m0", group="firmware", label="cortex-m", sub="M0, 32 KiB",
         says="the corpus's reference lane: ARMv6-M on a map of 32 KiB of "
              "flash and 16 KiB of RAM"),
    dict(key="mps2-an500", group="firmware", label="cortex-m",
         sub="M7, 4 MiB",
         says="the corpus's mps2-an500 lane: ARMv7E-M with its float unit "
              "on a 4 MiB map"),
    dict(key="rv32", group="firmware", label="rv32", sub="32 KiB",
         says="the corpus's esp32c3 or sifive-e lane: RV32IMC and RV32IMAC "
              "on the reference map"),
    dict(key="xtensa", group="firmware", label="xtensa", sub="16 MiB",
         says="the corpus's Xtensa disposition: ESP32 and ESP32-S3 under "
              "Espressif's QEMU"),
]
KEYS = [column["key"] for column in COLUMNS]
FIRMWARE = [column["key"] for column in COLUMNS
            if column["group"] == "firmware"]


HOSTS = "compiler/tests/hosts.json"
STATES = {"runs": "run", "links": "linked", "emits": "emitted",
          "outside": "run, outside the gate", "unchecked": "\u2013"}
EVIDENCED = ("runs", "links", "emits")


SELECTION = "compiler/ada/src/stages/landin-targets-selection.adb"
HOST_INPUTS = (HOSTS, SELECTION, "compiler/tests/test_default_target.py",
               "install.sh", ".github/gate-lanes.json")


def emitted_targets(source):
    """The targets a backend emits: every described one but the
    checking-only model."""
    described = [name for name in fixture_meta.described_targets(
        (Path(source) / SELECTION).read_text(encoding="utf-8"))
                 if name != "synthetic-32"]
    #  Hosted first, as every table of the page has them.
    return ([name for name in HOSTED if name in described]
            + [name for name in described if name not in HOSTED])


def host_faults(source):
    """What HOSTS says that its sources do not: [] when it holds.

    Its hosts are the ones `test_default_target.py` holds refine's default
    to, its archives install.sh's, its targets the compiler's, and its
    lanes the gate's.  Whether a lane does what the state says is the
    record's own claim, read by whoever changes a lane."""
    source = Path(source)
    record = json.loads((source / HOSTS).read_text(encoding="utf-8"))
    said = []
    hosts = record.get("hosts", {})
    known = re.findall(r'\("\w+", "\w+"\): "([a-z0-9-]+)"', (
        source / "compiler/tests/test_default_target.py").read_text(
            encoding="utf-8"))
    if sorted(hosts) != sorted(known):
        said.append("its hosts are %s, and compiler/tests/"
                    "test_default_target.py's are %s"
                    % (", ".join(sorted(hosts)), ", ".join(sorted(known))))
    platforms = re.search(r'^platforms="([^"]*)"', (
        source / "install.sh").read_text(encoding="utf-8"), re.M)
    archives = sorted(host["archive"] for host in hosts.values()
                      if "archive" in host)
    if not platforms or archives != sorted(platforms.group(1).split()):
        said.append("its archives are %s, and install.sh's platforms are %s"
                    % (", ".join(archives),
                       platforms.group(1) if platforms else "not found"))
    targets = emitted_targets(source)
    if sorted(record.get("drivers", {})) != sorted(targets):
        said.append("`drivers` names %s, and the compiler emits %s"
                    % (", ".join(record.get("drivers", {})),
                                ", ".join(targets)))
    lanes = json.loads((source / ".github/gate-lanes.json").read_text(
        encoding="utf-8"))["lanes"]
    for name, host in hosts.items():
        cells = host.get("targets", {})
        if sorted(cells) != sorted(targets):
            said.append("%s names the targets %s, and the compiler emits"
                        " %s"
                        % (name, ", ".join(cells), ", ".join(targets)))
        for target, cell in cells.items():
            where = "%s to %s" % (name, target)
            state = cell.get("state")
            if state not in STATES:
                said.append("%s: its state is %s, and the states are %s"
                            % (where, state, ", ".join(STATES)))
                continue
            named = cell.get("lanes", [])
            if (state in EVIDENCED) != bool(named):
                said.append("%s: `%s` %s" % (where, state, (
                    "names no lane of the gate" if state in EVIDENCED
                    else "is no gate lane's state, and it names one")))
            for lane in named:
                if lane not in lanes:
                    said.append("%s: .github/gate-lanes.json has no lane %s"
                                % (where, lane))
                elif state == "emits" and lanes[lane]["job"] != "determinism":
                    said.append("%s: `emits` is the determinism manifest's"
                                " state, and %s is no lane of it"
                                % (where, lane))
    return said


def hosts_table(source):
    faults = host_faults(source)
    if faults:
        raise SystemExit("render_html: %s does not hold:\n  %s"
                         % (HOSTS, "\n  ".join(faults)))
    record = json.loads((Path(source) / HOSTS).read_text(encoding="utf-8"))
    targets = emitted_targets(source)
    out = ['<div class="scroller matrix"><table class="matrix hosts" '
           'aria-label="What each host of refine builds for"><thead><tr>'
           '<th scope="col" class="name">refine on</th>']
    for target in targets:
        system, _, rest = target.partition("-")
        out.append(f'<th scope="col" title="{esc(plain(record["drivers"][target]))}">'
                   f'<span>{esc(system)}</span> <small>{esc(rest)}</small></th>')
    out.append("</tr></thead>\n<tbody>")
    for name, host in record["hosts"].items():
        kept = ("release archive " + host["archive"] if "archive" in host
                else "built from source")
        out.append(f'\n<tr><th scope="row" class="name"><code>{esc(name)}'
                   f'</code> <small>{esc(kept)}</small></th>')
        for target in targets:
            cell = host["targets"][target]
            state = cell["state"]
            classes = state + (" own" if target == name else "")
            title = ", ".join(cell.get("lanes", []))
            said = f' title="{esc(title)}"' if title else ""
            out.append(f'\t<td class="{classes}"{said}>'
                       f'{esc(STATES[state])}</td>')
        out.append("</tr>")
    out.append("\n</tbody></table></div>")
    drivers = ["<dl class=\"drivers\">"]
    for target in targets:
        drivers.append(f"<dt><code>{esc(target)}</code></dt>\t<dd>"
                       + re.sub(r"`([^`]*)`", r"<code>\1</code>",
                                esc(record["drivers"][target])) + "</dd>\n")
    drivers.append("</dl>")
    return "".join(out), "".join(drivers)


def plain(text):
    return text.replace("`", "")


def lanes_of(meta, row):
    """The columns fixture META runs on, ROW being its corpus row or None."""
    runs = {target for target in meta.targets if target in HOSTED}
    if row is None:
        return runs
    lanes = row.get("lanes", {})

    def mode(lane):
        return lanes.get(lane, {}).get("mode", row["mode"])

    #  A program past the reference map carries `profile_limit`, and is
    #  limited on every 32 KiB lane; a lane's own map may hold less still.
    fits = "profile_limit" not in row
    if row["mode"] == "execute" and fits:
        runs.add("cortex-m0")
    if mode("mps2-an500") == "execute":
        runs.add("mps2-an500")
    if fits and any(
            mode(lane) == "execute" for lane in ("esp32c3", "sifive-e")):
        runs.add("rv32")
    if {**row, **row.get("targets", {}).get("xtensa", {})}["mode"] == "execute":
        runs.add("xtensa")
    return runs


def constructs_by_section(source):
    """[(document, section, [(id, title)])] in the documents' own order."""
    found = []
    for name in ("tour.md", "spec.md"):
        section = None
        for line in (source / name).read_text(encoding="utf-8").split("\n"):
            if line.startswith("## "):
                section = (name, line[3:].strip(), [])
                found.append(section)
            else:
                held = re.match(r"### \[(\d{4})\] (.*)$", line)
                if held and section:
                    section[2].append((held.group(1), held.group(2)))
    return [one for one in found if one[2]]


def count(source):
    """What the page shows, as plain data: `columns`, `classes`,
    `prototypes`, `constructs` and `modules`, each count a list in the
    columns' order."""
    corpus = json.loads((source / CORPUS).read_text(encoding="utf-8"))["fixtures"]
    by_class = {"runtime": dict.fromkeys(KEYS, 0),
                "abi": dict.fromkeys(KEYS, 0)}
    constructs, modules = {}, {}
    for meta in fixture_meta.discover(
            ("runtime", "abi"), source / "compiler/tests/fixtures"):
        runs = lanes_of(meta, corpus.get(meta.label))
        for key in runs:
            by_class[meta.cls][key] += 1
        named = {one for one in re.findall(r"\d{4}", meta.get("constructs", ""))}
        imported = set()
        for path in sorted(Path(meta.directory).rglob("*.ldn")):
            imported |= set(IMPORT.findall(path.read_text(encoding="utf-8")))
        for table, names in ((constructs, named), (modules, imported)):
            for name in names:
                row = table.setdefault(name, dict.fromkeys(KEYS, 0))
                for key in runs:
                    row[key] += 1
    #  A module no fixture imports still has its row, of zeros.  A device
    #  description (D542) is configuration and no module of the library,
    #  as docs/site/library.py has it.
    files = [path for root in ROOTS for path in (source / root).rglob("*.ldn")]
    described = {path.parent for path in files
                 if re.search(r"^compiler\.device\(",
                              path.read_text(encoding="utf-8"), re.M)}
    for path in files:
        if path.parent not in described:
            modules.setdefault(str(path.parent.relative_to(source)),
                               dict.fromkeys(KEYS, 0))
    for module in [m for m in modules
                   if (source / m) in described or not (source / m).is_dir()]:
        del modules[module]

    def listed(row):
        return [row[key] for key in KEYS]

    sections = []
    for document, title, held in constructs_by_section(source):
        rows = [(cid, name, listed(constructs.get(cid, dict.fromkeys(KEYS, 0))))
                for cid, name in held]
        sections.append((document, title, rows))
    return dict(
        columns=COLUMNS,
        classes=[("programs run", listed(by_class["runtime"])),
                 ("programs run against C", listed(by_class["abi"]))],
        constructs=sections,
        modules=[(root, [(module, listed(row))
                         for module, row in sorted(modules.items())
                         if module.split("/")[0] == root])
                 for root in ROOTS])


# ------------------------------------------------------------- the tables

def esc(text):
    return html.escape(text, quote=True)


def head(first):
    hosted = sum(1 for column in COLUMNS if column["group"] == "hosted")
    out = ['<thead><tr class="groups"><td></td>',
           f'<th scope="colgroup" colspan="{hosted}">hosted</th>',
           f'<th scope="colgroup" colspan="{len(COLUMNS) - hosted}" '
           'class="edge">firmware, emulated</th></tr>\n<tr>',
           f'<th scope="col" class="name">{esc(first)}</th>']
    for at, column in enumerate(COLUMNS):
        edge = ' class="edge"' if at == hosted else ""
        out.append(f'<th scope="col"{edge} title="{esc(column["says"])}">'
                   f'<span>{esc(column["label"])}</span> '
                   f'<small>{esc(column["sub"])}</small></th>')
    out.append("</tr></thead>")
    return "\t".join(out)


def cell(at, value, most, absent=False):
    """One count, shaded by its share of the row's largest, so a row reads
    as how evenly its targets are covered whatever its size."""
    hosted = sum(1 for column in COLUMNS if column["group"] == "hosted")
    classes = ["edge"] if at == hosted else []
    if absent:
        classes.append("none")
        return f'<td class="{" ".join(classes)}">–</td>'
    if not value:
        classes.append("zero")
        return f'<td class="{" ".join(classes)}">0</td>'
    #  Five steps: an inline style per cell would be the page's only one.
    step = max(1, min(5, -(-5 * value // most)))
    classes.append(f"s{step}")
    return f'<td class="{" ".join(classes)}">{value}</td>'


def row(name_html, values, absent=lambda key: False, classes=""):
    most = max(values) or 1
    opened = f'<tr class="{classes}">' if classes else "<tr>"
    return (f'\n{opened}<th scope="row" class="name">{name_html}</th>\t'
            + "\t".join(cell(at, value, most, absent(KEYS[at]))
                        for at, value in enumerate(values)) + "</tr>")


def band(title, note=""):
    said = f" <small>{esc(note)}</small>" if note else ""
    return (f'\n<tr class="band"><th scope="rowgroup" '
            f'colspan="{len(COLUMNS) + 1}">{esc(title)}{said}</th></tr>')


def table(first, body, label):
    return (f'<div class="scroller matrix"><table class="matrix" '
            f'aria-label="{esc(label)}">' + head(first)
            + "\n<tbody>" + body + "\n</tbody></table></div>")


#  The namespace rule docs/library.md opens with: `hosted` is a hosted
#  system's alone.  `platform` modules each declare their own scope, which
#  only the compiler reads, so theirs show the counts and no dash.
def unavailable(module):
    if module.split("/")[0] == "hosted":
        return lambda key: key in FIRMWARE
    return lambda key: False


def tables(source, data, construct_page, module_page):
    """{section: html}: the tables, by the heading each follows."""
    hosts, drivers = hosts_table(source)
    targets = "".join(row(esc(name), values)
                      for name, values in data["classes"])
    constructs = ""
    for document, title, rows in data["constructs"]:
        constructs += band(title.capitalize() if title.isupper() else title,
                           document)
        for cid, name, values in rows:
            page = construct_page.get(cid)
            link = (f'<a href="{page}#{cid}">[{cid}]</a> ' if page
                    else f"[{cid}] ")
            constructs += row(link + esc(name), values,
                              classes="" if any(values) else "unclaimed")
    modules = ""
    for root, rows in data["modules"]:
        modules += band(root)
        for module, values in rows:
            page = module_page(module)
            name = (f'<a href="{page}"><code>{esc(module)}</code></a>' if page
                    else f"<code>{esc(module)}</code>")
            modules += row(name, values, unavailable(module))
    return {
        "where-refine-runs": hosts,
        "what-a-link-needs": drivers,
        "the-targets": table("", targets, "Programs run, by target"),
        "the-language": table("construct", constructs,
                              "Programs naming each construct, by target"),
        "the-library": table("module", modules,
                             "Programs importing each module, by target"),
    }


def insert(body, made):
    """BODY with each of MADE's tables closing the section it is named for."""
    parts = re.split(r"(?=<section )", body)
    left = dict(made)
    for at, part in enumerate(parts):
        held = re.match(r'<section [^>]*id="([^"]+)"', part)
        if held and held.group(1) in left:
            end = part.rindex("</section>")
            parts[at] = part[:end] + left.pop(held.group(1)) + part[end:]
    if left:
        raise SystemExit("render_html: docs/target-matrix.md has no section "
                         + ", ".join(sorted(left)) + " for its table")
    return "".join(parts)


CSS = """
.scroller.matrix{width:max-content;max-width:calc(100vw - 21rem)}
@media (max-width:60rem){.scroller.matrix{max-width:100%}}
table.matrix{border-collapse:separate;border-spacing:0;font-size:.82rem;
  min-width:0;width:auto;font-variant-numeric:tabular-nums}
table.matrix th,table.matrix td{padding:.22rem .45rem;border:0;
  border-bottom:1px solid var(--rule-soft);white-space:nowrap}
table.matrix td{text-align:right;min-width:2.9rem}
table.matrix thead th{position:sticky;top:0;z-index:2;background:var(--bg);
  text-align:right;vertical-align:bottom;font-weight:600;
  border-bottom:1px solid var(--rule-strong)}
table.matrix thead th span,table.matrix thead th small{display:block}
table.matrix thead small,table.matrix .band small{color:var(--ink-faint);
  font-weight:400}
table.matrix .groups th{text-align:center;color:var(--ink-soft);
  font-weight:400;border-bottom:0}
table.matrix .groups td{border:0}
table.matrix th.name{position:sticky;left:0;z-index:1;background:var(--bg);
  text-align:left;font-weight:400;max-width:22rem;overflow:hidden;
  text-overflow:ellipsis}
table.matrix thead th.name{z-index:3}
table.matrix .edge{border-left:1px solid var(--rule-strong)}
table.matrix .band th{text-align:left;padding-top:1rem;color:var(--ink);
  font-weight:600;border-bottom:1px solid var(--rule-strong);
  position:sticky;left:0}
table.matrix .band small{margin-left:.5rem}
table.matrix td.zero,table.matrix td.none{color:var(--ink-faint)}
table.matrix td.zero{opacity:.55}
table.matrix tr.unclaimed th.name,table.matrix tr.unclaimed th.name a{
  color:var(--ink-faint)}
table.matrix.hosts td{text-align:center;min-width:4.2rem}
table.matrix.hosts thead th{text-align:center}
table.matrix.hosts th.name small{display:block;color:var(--ink-faint)}
table.matrix.hosts td.runs{background:color-mix(in oklch,var(--q) 42%,transparent)}
table.matrix.hosts td.links{background:color-mix(in oklch,var(--q) 25%,transparent)}
table.matrix.hosts td.emits{background:color-mix(in oklch,var(--q) 11%,transparent)}
table.matrix.hosts td.outside{background:color-mix(in oklch,var(--b) 22%,transparent);
  white-space:normal;line-height:1.15;font-size:.74rem}
table.matrix.hosts td.unchecked{color:var(--ink-faint)}
table.matrix.hosts td.own{font-weight:700}
dl.drivers{display:grid;grid-template-columns:max-content 1fr;gap:.3rem 1.2rem;
  font-size:.9rem;margin:1rem 0}
dl.drivers dt,dl.drivers dd{margin:0}
table.matrix td.s1{background:color-mix(in oklch,var(--q) 9%,transparent)}
table.matrix td.s2{background:color-mix(in oklch,var(--q) 17%,transparent)}
table.matrix td.s3{background:color-mix(in oklch,var(--q) 25%,transparent)}
table.matrix td.s4{background:color-mix(in oklch,var(--q) 33%,transparent)}
table.matrix td.s5{background:color-mix(in oklch,var(--q) 42%,transparent)}
"""


if __name__ == "__main__":
    #  The counts as text, to read them without building the site.
    made = count(HERE.parents[1])
    width = 34
    print(" " * width + " ".join(f"{c['key'][:9]:>9}" for c in made["columns"]))
    for name, values in made["classes"]:
        print(f"{name:<{width}}" + " ".join(f"{v:>9}" for v in values))
    for root, rows in made["modules"]:
        for module, values in rows:
            print(f"{module:<{width}}" + " ".join(f"{v:>9}" for v in values))
