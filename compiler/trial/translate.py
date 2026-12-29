"""One-shot source translation of the trusted trial, not a sandbox."""
import ast
import re
import symtable
import sys
from pathlib import Path

RUNTIME = '''
from collections import namedtuple
from types import SimpleNamespace
from array import array
import sys

# A labelled argument can cross eight Python routines per parser
# descent. Leave room for all 128 descents and precedence climbing.
sys.setrecursionlimit(4096)

copy_bytes = bytes

class Failure(Exception):
    pass

def getchar():
    byte = sys.stdin.buffer.read(1)
    return byte[0] if byte else -1

def putchar(value):
    sys.stdout.buffer.write(bytes([value]))
    return value

def bounded(value, low, high):
    if not low <= value <= high:
        raise OverflowError(value)
    return value

def u8(value):
    return bounded(value, 0, 255)

def i32(value):
    return bounded(value, -2147483648, 2147483647)

def usize(value):
    return bounded(value, 0, 18446744073709551615)

def u64(value):
    return bounded(value, 0, (1 << 64) - 1)

def i128(value):
    return bounded(value, -(1 << 127), (1 << 127) - 1)

def u128(value):
    return bounded(value, 0, (1 << 128) - 1)

def set_field(records, index, field, value):
    # An indexed assignment can alias another view of the same array.
    # Evaluate its index once and replace just this element.
    current = records[index]
    convert = current._conversions[field]
    records[index] = current._replace(**{field: convert(value)})

class RecordView:
    # memoryview cannot borrow an array of Python records. Keep writes
    # through a slice visible to its caller, including a slice of a slice.
    def __init__(self, data, first, limit):
        self.data = data
        self.first = first
        self.size = limit - first

    def __len__(self):
        return self.size

    def index(self, i):
        if not 0 <= i < self.size:
            raise IndexError()
        return self.first + i

    def __getitem__(self, i):
        return self.data[self.index(i)]

    def __setitem__(self, i, value):
        self.data[self.index(i)] = value

def view(data, first, limit):
    if not 0 <= first <= limit <= len(data):
        raise IndexError()
    if isinstance(data, (list, RecordView)):
        return RecordView(data, first, limit)
    return memoryview(data)[first:limit]
'''


# Only the comparison probe crosses these library boundaries. Model the
# unit-aligned calls it makes, never link these into either compiler.
PROBE = """
word_size = array('Q').itemsize

class Arena:
    def __init__(self, data, size):
        self.data = data
        self.size = size
        self.used = 0

    def allocate(self, size, alignment):
        if alignment != 1 or size > self.size - self.used:
            raise Failure('out_of_memory')
        start = self.used
        self.used += size
        return start

    def release(self):
        self.used = 0
"""


# Global definitions may shadow imports, callees or builtins used inside
# runtime functions. Include global references in nested scopes as well.
def runtime_names(scope):
    names = {s.get_name() for s in scope.get_symbols() if s.is_global()}
    for child in scope.get_children():
        names.update(runtime_names(child))
    return names


RESERVED = runtime_names(symtable.symtable(RUNTIME + PROBE, '<runtime>', 'exec'))


def local(name):
    # Helpers emitted directly in function bodies must remain callable.
    # Local byte views may use 'bytes'. Array copies call copy_bytes.
    if name in RESERVED - {'bytes'}:
        raise ValueError(f'reserved bootstrap local {name}')
    return name


def expression(text):
    # All divisions here have nonnegative operands. Slice endpoints are
    # checked explicitly because Python would silently truncate a slice.
    # Nested calls can mix byte literals with fallible expressions.
    # Rewrite operators only between literals, including escaped quotes.
    parts = re.split(r'("(?:[^"\\]|\\.)*")', text)
    text = ''.join(piece if i % 2 else operators(piece)
                   for i, piece in enumerate(parts))
    node = ast.parse(text, mode='eval')
    for part in ast.walk(node):
        if isinstance(part, ast.Constant) and isinstance(part.value, str):
            part.value = part.value.encode()
        if not isinstance(part, (ast.Expression, ast.Load, ast.Name, ast.Constant,
                                 ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.FloorDiv,
                                 ast.BitAnd, ast.BitOr, ast.BitXor, ast.LShift, ast.RShift,
                                 ast.BoolOp, ast.Or, ast.And, ast.Compare, ast.Eq,
                                 ast.NotEq, ast.Lt, ast.Gt, ast.LtE, ast.GtE,
                                 ast.UnaryOp, ast.USub, ast.Not, ast.Mod, ast.Subscript,
                                 ast.Call, ast.Attribute, ast.List)):
            raise ValueError('expression')
    return ast.unparse(node)


def operators(text):
    text = re.sub(r'(\w+)\.val\b', r'\1[0]', text.replace('sizeof usize', 'word_size'))
    text = re.sub(r'arena\.length\((\w+)\)', r'\1.used', text)
    text = re.sub(r'arena\.release\((\w+)\)', r'\1.release()', text)
    text = re.sub(r'mem\.allocate\((\w+), ', r'\1.allocate(', text)
    text = re.sub(r'\btry ', '', text)
    field = r'(\w+(?:\.\w+)*)'
    text = re.sub(r'\blenof ' + field, r'len(\1)', text)
    text = re.sub(field + r'\[' + field + r'\.\.<' + field + r'( \+ \w+(?:\.\w+)*)?\]',
                  r'view(\1, \2, \3\4)', text)
    text = text.replace('<>', '!=').replace(' / ', ' // ')
    text = re.sub(r'\b(true|false)\b', lambda match: match[0].title(), text)
    return text


def translate(root, arch):
    if arch not in ('x86_64', 'arm64'):
        raise SystemExit(f'unsupported architecture {arch}')
    seen = set()
    output = [RUNTIME]
    numeric_records = {}
    records = {}
    modules = RESERVED | {'_module'}

    def word_record(kind, file):
        return numeric_records.get(kind) or numeric_records.get(f'{file.parent.name}.{kind}')

    words = ('usize', 'u64', 'i128', 'u128', 'bool')

    def qualified(kind, owner):
        if kind in words or '.' in kind:
            return kind
        return f'{owner}.{kind}'

    def zero(kind, owner):
        # Resolve sibling names in the defining module even when a
        # client allocates the outer record. All fields are immutable.
        name = qualified(kind, owner)
        if name in words:
            return '0'
        if name not in records:
            raise ValueError(f'expected a word or record, got {kind}')
        fields = records[name]
        if name in numeric_records:
            return f'{kind}(*([0] * len({kind}._fields)))'
        prefix = name.split('.')[0]
        parts = [zero(qualified(field, prefix) if '.' in kind else field, prefix)
                 for field in fields.values()]
        return f"{kind}({', '.join(parts)})"

    def update(lhs, kind, rhs, owner):
        # Rebuild just the path to the leaf. Replacing an entire
        # record needs no numeric conversion.
        if not kind:
            raise ValueError('field assignment requires a local record')
        base, *path = lhs.split('.')
        local_module = owner
        parents = []
        for field in path:
            name = qualified(kind, owner)
            if field not in records.get(name, {}):
                raise ValueError('unknown record field')
            parents.append((base, field))
            base += '.' + field
            owner = name.split('.')[0]
            kind = records[name][field]
        if rhs == 'zeroed':
            value = zero(qualified(kind, owner) if owner != local_module else kind, owner)
        elif kind in words:
            value = f'{kind}({expression(rhs)})'
        elif qualified(kind, owner) in records:
            value = expression(rhs)
        else:
            raise ValueError('expected a word or record')
        for base, field in reversed(parents):
            value = f'{base}._replace({field}={value})'
        return value

    def declare(symbols, name):
        if name in symbols:
            raise ValueError(f'duplicate bootstrap symbol {name}')
        symbols.add(name)

    def module(path):
        if path in seen:
            return
        seen.add(path)
        files = sorted(path.glob('*.ldn'))
        if not files:
            raise ValueError(f'no source in {path}')
        # A routine can update a word record declared later in the
        # module. Collect shapes before lowering any of its bodies.
        for file in files:
            record = None
            for line in file.read_text().splitlines():
                s = line.strip().removeprefix('public ')
                if not s or s.startswith('--'):
                    continue
                if s.endswith(': type = struct'):
                    record = s.split(':')[0]
                    fields = {}
                elif record and s == f'end {record}':
                    records[f'{path.name}.{record}'] = fields
                    if all(t in words for t in fields.values()):
                        numeric_records[f'{path.name}.{record}'] = fields
                    record = None
                elif record:
                    name, _, field_type = s.partition(': ')
                    fields[name] = field_type

        exports = []
        body = []
        symbols = RESERVED.copy()
        for file in files:
            print(arch, file, file.stat().st_size, file=sys.stderr)
            for number, line in enumerate(file.read_text().splitlines(), 1):
                s = line.strip().removeprefix('public ')
                if s.startswith('import '):
                    dependency = Path(s[7:])
                    if not dependency.is_dir():
                        raise SystemExit(f'{file}:{number}:1: missing {dependency}')
                    module(dependency)
            if root.name == 'probe' and path in (Path('core/arena'), Path('core/mem')):
                print('probe model', path, file=sys.stderr)
                if PROBE not in output:
                    output.append(PROBE)
            else:
                lower(file, exports, symbols, body)
        # Keep each module's definitions together in one lexical scope.
        # A routine can refer to a sibling file's private definitions even
        # when another module declares a record or routine of the same name.
        if path == root:
            # Root definitions still live beside the module namespaces.
            for name in sorted(symbols - RESERVED):
                declare(modules, name)
            output.extend(body)
        elif exports:
            declare(modules, path.name)
            names = ', '.join(f'{name}={name}' for name in exports)
            output.append('def _module():')
            output.extend('    ' + line for line in body)
            output.append(f'    return SimpleNamespace({names})')
            output.append(f'{path.name} = _module()')

    def lower(file, exports, symbols, body):
        blocks = []
        structs = {}
        result = None
        types = {}
        def emit(s):
            body.append('    ' * len(blocks) + s)

        for number, line in enumerate(file.read_text().splitlines(), 1):
            s = line.strip().removeprefix('public ')
            if not s or s.startswith(('--', 'import ')):
                continue
            try:
                if not blocks and line.startswith('public '):
                    exports.append(s.split(':')[0])
                # Record values are immutable tuples. Route field updates
                # through the same replacement as an explicit assignment.
                if m := re.fullmatch(r'(inc|dec) (\w+\.\w+)', s):
                    op, field = m.groups()
                    s = f"{field} = {field} {'+' if op == 'inc' else '-'} 1"
                if s == 'fixed if compiler.arch == arm64 then':
                    print(file, number, s, arch == 'arm64', file=sys.stderr)
                    emit(f"if {arch == 'arm64'}:")
                    blocks.append('if')
                elif s == 'end' and blocks[-1] == 'handler':
                    blocks.pop()
                elif s.startswith('defer ') and len(blocks) == 1:
                    # A single routine-level cleanup. Evaluate its arguments
                    # at exit, including a failure from the protected body.
                    cleanup = expression(s[6:])
                    emit('try:')
                    blocks.append(None)
                elif s.startswith('end '):
                    if blocks[-1] is None and len(blocks) == 2:
                        blocks.pop()
                        emit('finally:')
                        emit('    ' + cleanup)
                    if blocks.pop() != s[4:]:
                        raise ValueError('mismatched end')
                    if s[4:] in structs:
                        name = s[4:]
                        emit(f'{name} = namedtuple({name!r}, {structs[name]!r})')
                        if fields := word_record(name, file):
                            converters = ', '.join(f'{k!r}: {v}' for k, v in fields.items())
                            emit(f'{name}._conversions = {{{converters}}}')
                    if not blocks and result:
                        emit('    return ' + result)
                        result = None
                elif s.endswith(': type = struct'):
                    name = s.split(':')[0]
                    declare(symbols, name)
                    structs[name] = []
                    blocks.append(name)
                elif blocks and blocks[-1] in structs:
                    structs[blocks[-1]].append(s.split(':')[0])
                elif s.endswith(': atom'):
                    name = s.split(':')[0]
                    declare(symbols, name)
                    emit(f'{name} = {file.parent.name + "." + name!r}')
                elif s.startswith(('extern(c) getchar:', 'extern(c) putchar:')):
                    continue
                elif m := re.fullmatch(
                        r'(\w+): \((.*?)\) -> (?:none|'
                        r'\((\w+): ((?:\[\])?[\w.]+)(?: from \w+(?:, \w+)*)?\))(?: ! [\w. |]+)? =', s):
                    name, args, result, kind = m.groups()
                    declare(symbols, name)
                    if result:
                        local(result)
                    types = {result: kind}
                    params = [local(x.split(':')[0]) for x in args.split(', ') if x]
                    emit(f"def {name}({', '.join(params)}):")
                    blocks.append(name)
                elif s.startswith(('if ', 'elsif ', 'while ')):
                    key, rest = s.split(' ', 1)
                    if key == 'elsif':
                        blocks.pop()
                    condition, _ = rest.rsplit(' ', 1)
                    emit(('elif' if key == 'elsif' else key) + ' ' + expression(condition) + ':')
                    blocks.append('while' if key == 'while' else 'if')
                elif s == 'else':
                    blocks.pop()
                    emit('else:')
                    blocks.append('if')
                elif s == 'return' or s.startswith(('return when ', 'fail ')):
                    what, _, condition = s.partition(' when ')
                    prefix = 'if ' + expression(condition) + ': ' if condition else ''
                    emit(prefix + ('return ' + (result or 'None') if what == 'return'
                                   else f'raise Failure({what[5:]})'))
                elif s == 'break' or s.startswith('break when '):
                    if 'while' not in blocks:
                        raise ValueError('break outside loop')
                    condition = s.removeprefix('break when ')
                    emit('break' if s == 'break' else f'if {expression(condition)}: break')
                elif s.startswith(('inc ', 'dec ')):
                    emit(s[4:] + (' += 1' if s.startswith('inc') else ' -= 1'))
                elif m := re.fullmatch(r'(\w+) := (.+) else \((\w+)\)', s):
                    lhs, rhs, reason = m.groups()
                    local(lhs)
                    local(reason)
                    emit(f'try: {lhs} = {expression(rhs)}')
                    emit('except Failure as caught:')
                    blocks.append('handler')
                    emit(f'{reason} = caught.args[0]')
                elif s.endswith(' else begin'):
                    lhs, rhs = s[:-11].split(' := ')
                    local(lhs)
                    emit(f'try: {lhs} = {expression(rhs)}')
                    emit('except Failure:')
                    blocks.append('handler')
                elif m := re.fullmatch(r'(\w+) := arena\.over_unchecked\(\w+, addr (\w+)\[0\], (\d+)\)', s):
                    lhs, data, size = m.groups()
                    local(lhs)
                    emit(f'{lhs} = Arena({data}, {size})')
                # A call can contain linker-script assignments in its
                # string arguments. Only a left-hand side precedes '='.
                elif ' = ' in s.partition('"')[0]:
                    lhs, rhs = s.removeprefix('mut ').split(' = ', 1)
                    lhs, _, kind = lhs.partition(': ')
                    if not blocks:
                        declare(symbols, lhs)
                    elif kind:
                        local(lhs)
                    if kind:
                        types[lhs] = kind
                    kind = types.get(lhs)
                    if match := re.fullmatch(r'(\w+(?:\.\w+)*)\[(.+)\]\.(\w+)', lhs):
                        base, index, field = match.groups()
                        emit(f'set_field({base}, {expression(index)}, {field!r}, {expression(rhs)})')
                    elif match := re.fullmatch(r'(\w+)(?:\.\w+)+', lhs):
                        record = match[1]
                        value = update(lhs, types.get(record), rhs, file.parent.name)
                        emit(f'{record} = {value}')
                    elif kind == 'arena.space' and rhs == 'zeroed':
                        emit(f'{lhs} = None')
                    elif rhs == 'zeroed' and kind and qualified(kind, file.parent.name) in records:
                        emit(f'{lhs} = {zero(kind, file.parent.name)}')
                    elif kind == 'ptr u8' and (pointer := re.fullmatch(r'ptr\(usize\(addr (\w+)\)\)', rhs)):
                        emit(f"{lhs} = memoryview(array('Q', [{pointer[1]}])).cast('B')")
                    elif (rhs == 'zeroed' and (array := re.fullmatch(r'\[(\d+)\]([\w.]+)', kind))
                          and array[2] not in ('u8', 'usize', 'bool', 'u64')):
                        count, element = array.groups()
                        emit(f"{lhs} = [{zero(element, file.parent.name)}] * {count}")
                    elif rhs == 'zeroed':
                        count, element = re.fullmatch(r'\[(\d+)\](u8|usize|bool|u64)', kind).groups()
                        tag = 'B' if element in ('u8', 'bool') else 'Q'
                        emit(f"{lhs} = memoryview(array('{tag}', [0]) * {count})")
                    elif (kind and (array := re.fullmatch(r'\[(\d+)\]([\w.]+)', kind))
                          and (repeat := re.fullmatch(r'\[of (\w+)\]', rhs))
                          and array[2] == types.get(repeat[1])
                          and qualified(array[2], file.parent.name) in records):
                        # Repeated records are immutable. Replacing an array
                        # element leaves every other copy of the value intact.
                        emit(f"{lhs} = [{repeat[1]}] * {array[1]}")
                    elif kind and re.fullmatch(r'\[\d+\]u8', kind):
                        emit(f'{lhs} = copy_bytes({expression(rhs)})')
                    elif rhs.startswith('(') and ': ' in rhs:
                        fields = [f'{key}={expression(value)}'
                                  for field in rhs[1:-1].split(', ')
                                  for key, value in [field.split(': ', 1)]]
                        emit(f"{lhs} = {kind}({', '.join(fields)})")
                    else:
                        # An if arm requires parentheses around a call
                        # recovered with a value. Strip only that form.
                        recovered = re.fullmatch(r'\(([\w.]+\(.*\)) else (\d+|false|true)\)', rhs)
                        if recovered:
                            value, fallback = recovered.groups()
                        else:
                            # A direct string argument can contain ' else '.
                            value, separator, fallback = rhs.rpartition(' else ')
                            if not separator or '"' in fallback:
                                value, fallback = rhs, ''
                        value = expression(value)
                        if kind in ('u8', 'i32', 'usize', 'u64', 'i128', 'u128'):
                            value = f'{kind}({value})'
                        if fallback:
                            emit(f'try: {lhs} = {value}')
                            emit(f'except Failure: {lhs} = {expression(fallback)}')
                        else:
                            emit(f'{lhs} = {value}')
                elif re.fullmatch(r'(?:try )?[\w.]+\(.*\)', s):
                    emit(expression(s))
                else:
                    raise ValueError('statement')
            except (ValueError, SyntaxError, IndexError, AttributeError) as error:
                column = len(line) - len(line.lstrip()) + 1
                raise SystemExit(f'{file}:{number}:{column}: unsupported {s} ({error})')
        if blocks:
            raise SystemExit(f'{file}:{number}:1: missing end {blocks[-1]}')

    module(root)
    return '\n'.join(output) + '\nsys.exit(main())\n'


if __name__ == '__main__':
    print(translate(Path(sys.argv[1]), sys.argv[2]))
