#!/usr/bin/env python3
"""core/date and core/date/tz against Python's datetime and zoneinfo.

    python3 scripts/date_oracle.py [--refine REFINE] [--zoneinfo DIR] [--run]

Writes three runtime fixtures under compiler/tests/fixtures/runtime/:

- `date-calendar-oracle`: every day of years 1 to 9999, whose fields,
  weekdays, days of the year and ISO weeks fold into FNV-1a digests that
  this script computes with Python's `datetime.date`, with months added,
  ISO week dates read back, the weeks of each year and the leap years of
  every year core/date holds beside them.  The program also reads every
  9,973rd day of the whole range back through its day number.
- `date-text-oracle`: text read by `parse_date`, `parse_time`,
  `parse_date_time`, `parse_moment` and `parse_rfc3339` and written back,
  or the atom it was refused with, one line a case, whose expected output
  this script takes from Python's `fromisoformat`.  Where core/date reads
  ISO 8601 differently from Python, as `differs` below lists, the
  expected line follows core/date's documented rule.
- `date-zone-oracle`: zones read from TZif files of the IANA database,
  whose bytes are written into the program (all but one rewritten in
  `zic -b slim`'s form, with an empty version-1 block), and zones of
  POSIX TZ rules alone, each read both from a TZif file of no transitions
  and from its text.  The program lists each zone's changes from 1800 to
  2100 with `tz.next_change` and folds what `tz.info_at` gives at and
  before each, and every 608,413 seconds between, a week, an hour and 13
  seconds, so that the hour of the day moves, and how `tz.resolve` shows
  the local times about each change and every 608,413 local seconds,
  into digests this script computes with Python's `zoneinfo`.

Each program exits 42, or with a number that names the first digest that
differs.  `--run` compiles and runs each fixture with REFINE afterwards.
The TZif files are read from `--zoneinfo`, by default the directory
Python's `zoneinfo.TZPATH` names first; the database's version is written
into the program, which keeps the bytes it was generated from.
"""

import argparse
import calendar
import datetime
from pathlib import Path
import re
import struct
import subprocess
import sys
import zoneinfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import lane_refine  # noqa: E402

FIXTURES = ROOT / 'compiler/tests/fixtures/runtime'
MASK = (1 << 64) - 1
BASIS = 0xcbf29ce484222325
PRIME = 0x100000001b3
EPOCH = datetime.datetime(1970, 1, 1)
CORE_FIRST_DAY = -365961662
CORE_LAST_DAY = 364522971
MONTH_STEPS = (1, -1, 12, -12, 13, -25, 1199)
#  The zones: one kept whole, as the database installs it, and the rest
#  rewritten slim.  Together they hold negative daylight saving time
#  (Europe/Dublin, Africa/Casablanca), half-hour and 45-minute offsets
#  and changes (Australia/Lord_Howe, Pacific/Chatham, Asia/Kathmandu,
#  America/St_Johns), a two-hour change (Antarctica/Troll), a day skipped
#  at the date line (Pacific/Apia) and a zone whose daylight saving time
#  ended (America/Sao_Paulo).
ZONES = ('America/New_York', 'Europe/London', 'Europe/Dublin',
         'Australia/Lord_Howe', 'Pacific/Chatham', 'Asia/Kathmandu',
         'America/St_Johns', 'Antarctica/Troll', 'Pacific/Apia',
         'Africa/Casablanca', 'America/Sao_Paulo')
WHOLE = 'America/New_York'
#  POSIX rules alone: northern and southern, changes at negative times and
#  past midnight, `Jn` days, minutes in an offset, negative daylight
#  saving time and two hours of it.  Python's zoneinfo reads a zero-based
#  `n` day as the day before it and `J59` in a leap year as February 29th,
#  so those are checked by hand, in the date-zones fixture.
RULES = ('EST5EDT,M3.2.0,M11.1.0', 'AEST-10AEDT,M10.1.0,M4.1.0/3',
         '<-03>3<-02>,M3.5.0/-2,M10.5.0/-1', 'IST-1GMT0,M10.5.0,M3.5.0/1',
         '<+0330>-3:30<+0430>,J79/24,J263/24', 'ABC3DEF,J60/2,J300/2',
         '<+1245>-12:45<+1345>,M9.5.0/2:45,M4.1.0/3:45',
         '<+00>0<+02>-2,M3.5.0/1,M10.5.0/3', 'HST10')
SPAN_FIRST = int((datetime.datetime(1800, 1, 1) - EPOCH).total_seconds())
SPAN_LAST = int((datetime.datetime(2100, 1, 1) - EPOCH).total_seconds())
STEP = 608413
#  Firmware checks four zones from 1970 to 2040 every STEP seconds, and
#  files refused made from Asia/Kathmandu's, the smallest, to fit its 32 KiB.
FIRMWARE_FIRST = 0
FIRMWARE_LAST = int((datetime.datetime(2040, 1, 1) - EPOCH).total_seconds())
FIRMWARE_ZONES = ('Australia/Lord_Howe', 'Asia/Kathmandu as a version-1 file',
                  'EST5EDT,M3.2.0,M11.1.0', 'ABC3DEF,J60/2,J300/2')


class Failure(Exception):
    """A refusal to report on one line."""


def fold(hash_value, value):
    return ((hash_value ^ (value & MASK)) * PRIME) & MASK


def landin_string(data):
    """DATA as a Landin byte string literal."""
    out = []
    for byte in data:
        if 32 <= byte < 127 and chr(byte) not in '"\\':
            out.append(chr(byte))
        else:
            out.append('\\x%02x' % byte)
    return '"' + ''.join(out) + '"'


def landin_words(name, values, item='u64'):
    rows = ',\n'.join('    %s' % ('0x%016x' % value if item == 'u64'
                                  else str(value)) for value in values)
    return '%s: [%d]%s = [\n%s\n]\n' % (name, len(values), item, rows)


# --- the calendar ----------------------------------------------------------

def days_in_month(year, month):
    if month == 2:
        return 29 if calendar.isleap(year) else 28
    return 30 if month in (4, 6, 9, 11) else 31


def add_months(day, count):
    months = day.year * 12 + day.month - 1 + count
    year, month = divmod(months, 12)
    month += 1
    return year, month, min(day.day, days_in_month(year, month))


#  The years whose days are walked, the bound of the leap years and the
#  stride through core/date's whole range: the hosted targets walk Python's
#  whole range, firmware the two centuries about 2000 that fit its time.
HOSTED_CALENDAR = (1, 9999, 999999, 9973)
FIRMWARE_CALENDAR = (1900, 2100, 9999, 99991)


def day_number_of(year):
    return datetime.date(year, 1, 1).toordinal() - EPOCH.toordinal()


def calendar_digests(shape):
    first_year, last_year, leap_bound, _ = shape
    hashes = [BASIS] * 8
    epoch = EPOCH.toordinal()
    last = datetime.date(last_year, 12, 31).toordinal() - epoch
    for number in range(day_number_of(first_year), last + 1):
        day = datetime.date.fromordinal(number + epoch)
        hashes[0] = fold(hashes[0], day.year * 10000 + day.month * 100
                         + day.day)
        hashes[1] = fold(hashes[1], day.isoweekday())
        hashes[2] = fold(hashes[2], day.timetuple().tm_yday)
        week = day.isocalendar()
        hashes[3] = fold(hashes[3], week[0] * 100 + week[1])
        if number % 13 == 0:
            for count in MONTH_STEPS:
                year, month, mday = add_months(day, count)
                hashes[4] = fold(hashes[4], year * 10000 + month * 100 + mday)
    for year in range(first_year, last_year):
        weeks = datetime.date(year, 12, 28).isocalendar()[1]
        hashes[5] = fold(hashes[5], weeks)
        for week in range(1, 54):
            for weekday in (1, 4, 7):
                try:
                    found = datetime.date.fromisocalendar(year, week, weekday)
                    value = found.toordinal() - epoch
                except ValueError:
                    value = 0x7fffffff
                hashes[6] = fold(hashes[6], value)
    for year in range(-leap_bound, leap_bound + 1):
        hashes[7] = fold(hashes[7], 1 if calendar.isleap(year) else 0)
    return hashes


def calendar_shape(shape):
    first_year, last_year, leap_bound, stride = shape
    found = calendar_digests(shape)
    last = datetime.date(last_year, 12, 31).toordinal() - EPOCH.toordinal()
    return (('first_day: i64 = %d\nlast_day: i64 = %d\nfirst_year: i32 = %d\n'
             'last_year: i32 = %d\nleap_bound: i32 = %d\nstride: i64 = %d\n'
             % (day_number_of(first_year), last, first_year, last_year,
                leap_bound, stride)) + landin_words('expected', found))


def indented(text):
    return ''.join('    ' + line if line.strip() else line
                   for line in text.splitlines(True))


def calendar_program():
    return '''\
--  Written by scripts/date_oracle.py; edit that and run it again.
--
--  core/date's calendar against Python's datetime: every day of years 1
--  to 9999 read from its day number, its fields, weekday, day of the year
--  and ISO week folded into 64-bit FNV-1a digests, months added to every
--  13th day, ISO week dates read back and the weeks of each year, and
--  whether each year core/date holds is a leap year, against digests the
--  script computed.  Every 9,973rd day of the whole range is read back
--  through its day number as well, and the range's ends are checked.
--  Firmware walks the years 1900 to 2100, the leap years to 9999 either
--  side and every 99,991st day, against digests of its own.  The program
--  exits 42 when all agree, 10 plus a digest's number for the first that
--  does not, and 30 or more when a day does not read back.
import core/date

fixed if compiler.os == freestanding then
{firmware}else
{hosted}end if

fold: (inout hash: u64, value: u64) -> none =
    hash = (hash ^ value) *% 0x100000001b3
end fold

--  A signed number as the 64-bit word of its two's complement.
signed: (value: i64) -> (word: u64) =
    word = if value < 0 then 0 -% u64(0 - (value + 1)) -% 1 else u64(value)
           end if
end signed

--  A date as one number, YYYYMMDD, which may be negative.
packed: (day: date.date) -> (value: u64) =
    value = signed(i64(day.year) * 10000 + i64(day.month) * 100
                   + i64(day.day))
end packed

month_steps: [7]i64 = [{steps}]
weekdays: [3]u8 = [1, 4, 7]

public main: () -> (code: i32) =
    mut hashes: [8]u64 = zeroed
    for index in usize(0)..<8 do
        hashes[index] = 0xcbf29ce484222325
    end for
    code = 30
    for number in first_day..last_day do
        day := date.from_day_number(number) else begin return end
        return when date.day_number(day) <> number
        fold(hashes[0], packed(day))
        fold(hashes[1], u64(date.weekday(day)))
        fold(hashes[2], u64(date.day_of_year(day)))
        week: date.week_date = date.iso_week(day)
        fold(hashes[3], u64(week.year) * 100 + u64(week.week))
        if number % 13 == 0 then
            for count in month_steps do
                moved := date.add_months(day, count) else begin return end
                fold(hashes[4], packed(moved))
            end for
        end if
    end for
    for year in first_year..<last_year do
        fold(hashes[5], u64(date.weeks_in_year(year)))
        for week in u8(1)..53 do
            for weekday in weekdays do
                found := date.from_iso_week(year, week, weekday) else begin
                    fold(hashes[6], 0x7fffffff)
                    continue
                end
                value: u64 = signed(date.day_number(found))
                fold(hashes[6], value)
            end for
        end for
    end for
    for year in 0 - leap_bound..leap_bound do
        fold(hashes[7], if date.is_leap_year(year) then 1 else 0 end if)
    end for
    for index in usize(0)..<8 do
        code = 10 + i32(index)
        return when hashes[index] <> expected[index]
    end for
    code = 31
    mut previous: date.date = date.from_day_number({core_first}) else begin
        return
    end
    return when previous.year <> date.first_year or previous.month <> 1
      or previous.day <> 1
    last := date.from_day_number({core_last}) else begin return end
    return when last.year <> date.last_year or last.month <> 12
      or last.day <> 31
    code = 32
    _ = date.from_day_number({core_first} - 1) else begin
        code = 33
    end
    return when code <> 33
    _ = date.from_day_number({core_last} + 1) else begin
        code = 34
    end
    return when code <> 34
    code = 35
    mut number: i64 = {core_first}
    while number <= {core_last} do
        day := date.from_day_number(number) else begin return end
        return when not date.is_valid(day) or date.day_number(day) <> number
        return when date.compare(previous, day) > 0
        previous = day
        number = number + stride
    end while
    code = 42
end main
'''.format(firmware=indented(calendar_shape(FIRMWARE_CALENDAR)),
           hosted=indented(calendar_shape(HOSTED_CALENDAR)),
           steps=', '.join(str(step) for step in MONTH_STEPS),
           core_first=CORE_FIRST_DAY,
           core_last=CORE_LAST_DAY)


# --- text ------------------------------------------------------------------

DATES = ['2024-02-29', '20240229', '2024-W09-4', '2024W094', '2024-W09',
         '2024W09', '2023-02-29', '2024-13-01', '2024-00-10', '2024-01-00',
         '2024-01-32', '2024-6-01', '2024-02', '2024', '0001-01-01',
         '9999-12-31', '2020-W53-7', '2021-W53-1', '2015-W53-7', '2024-W00-1',
         '2024-W09-8', '2024-W09-0', '1970-01-01', '2000-02-29', '1900-02-29',
         '2024-02-29 ', ' 2024-02-29', '2024/02/29', '2024-02-2a',
         '२०२४-02-29', '2024-02-29T00:00', '20240229T', '2024-W5-1',
         '2024--02-29', '2024-02--29', '2024W0947', '2024-W094',
         '2024-02-290', '202402290', '2024-060', '2024060', '2023-366',
         '2024-366', '2024-000', '2024-367', '0000-01-01', '+012024-02-29',
         '-000044-03-15', '+999999-12-31', '-999999-01-01', '-000000-01-01',
         '+0120240229', '+12024-02-29', '']
TIMES = ['14', '14:05', '14:05:09', '14:05:09.25', '140509.25',
         '14:05:09,25', '1405', '140509', '23:59:59.999999', '00:00:00',
         '24:00', '24:00:00', '23:60', '23:59:60', '25:00', '14:5', '14:05:9',
         '14:05:09.', '14:05.5', '14.5', '14:05:09.123456', '14:05:09.1',
         '14:05:09.123456789', '14:05:09.1234567891', '1405:09', '14:0509',
         'T14:05', '14:05:09Z', '14:05:09+01:00', '14:05:09 ', '', '1',
         '14:05:09.0000001', '1:05']
DATE_TIMES = ['2024-02-29T14:05:09', '2024-02-29 14:05:09',
              '2024-02-29t14:05:09', '20240229T140509', '2024-02-29T14',
              '2024-02-29T14:05', '2024-02-29', '2024-02-29T',
              '2024-02-29T24:00', '2024-02-29T14:05:09Z',
              '2024-02-29T14:05:09+01:00', '2024-02-29X14:05:09',
              '2024-02-29_14:05:09', '2023-02-29T25:00', '2023-02-29T14:05x',
              '2024-W09-4T14:05:09.5', '2024-060T14:05', '20240229T14:05:09',
              '2024-02-29T140509', '2024-02-29T14:05:09.123456789',
              '2024-02-29T14:05:60', '+012024-02-29T10:00']
MOMENTS = ['2024-02-29T14:05:09Z', '2024-02-29t14:05:09z',
           '2024-02-29 14:05:09+05:30', '2024-02-29T14:05:09+0530',
           '2024-02-29T14:05:09+05', '2024-02-29T14:05:09-00:25:21',
           '2024-02-29T14:05:09-002521', '2024-02-29T14:05:09-00:00',
           '2024-02-29T14:05:09+24:00', '2024-02-29T14:05:09+23:59',
           '2024-02-29T14:05:09+12:60', '2024-02-29T14:05:09+05:30:60',
           '2024-02-29T14:05:09.5+01:00:30.5', '2024-02-29T14:05:09',
           '2024-02-29Z', '2024-02-29T14:05:09+5', '2024-02-29T14:05:09+05:3',
           '2024-02-29T14:05:09+05:30Z', '2024-02-29T14:05:09.25-08:00',
           '2023-02-29T14:05:09Z', '2024-02-29T25:00Z',
           '2023-02-29T25:00+24:00', '2024-02-29T25:00+24:00',
           '2024-02-29T14:05:09+0530junk', '1970-01-01T00:00:00Z',
           '2024-02-29T14:05:09.123456789+01:00']
RFC3339 = ['2024-02-29T13:05:09Z', '2024-02-29t13:05:09z',
           '2024-02-29 13:05:09Z', '2024-02-29T13:05:09.25Z',
           '2024-02-29T13:05:09.123456789-08:00', '2024-02-29T13:05:09+05:30',
           '2024-02-29T13:05:09-00:00', '2024-02-29T13:05:09',
           '2024-02-29T13:05Z', '2024-02-29T13:05:09+0530',
           '2024-02-29T13:05:09+05', '2024-02-29T13:05:09,25Z',
           '20240229T130509Z', '2024-02-29T13:05:09.Z',
           '2023-02-29T13:05:09Z', '2024-02-29T24:00:00Z',
           '2024-02-29T23:59:60Z', '2024-02-29T13:05:09+24:00',
           '2024-02-29T13:05:09+05:30:00', '2024-W09-4T13:05:09Z',
           '0000-01-01T00:00:00Z', '9999-12-31T23:59:59.999999999Z',
           '2024-02-29T13:05:09ZZ', '2024-02-29T13:05:09 Z',
           '+012024-02-29T13:05:09Z', '2024-02-29T13:05:09.1234567891Z']
#  Valid texts whose every single-byte deletion and doubling is read too:
#  those are mostly refused, and say whether refusals agree.
MUTATED = ('2024-02-29T14:05:09.25+05:30', '20240229T140509Z',
           '2024-W09-4T14:05Z')
KINDS = ('date', 'time', 'date_time', 'moment', 'rfc3339')

def nanoseconds_of(text):
    """The nanoseconds a time's fraction in TEXT writes, its digits past
    nine dropped, or None when it has none."""
    found = re.search(r'\d{2}[.,](\d+)', text)
    if found is None:
        return None
    return int((found.group(1) + '000000000')[:9])


def written_fraction(nanoseconds):
    if nanoseconds == 0:
        return ''
    if nanoseconds % 1000000 == 0:
        return '.%03d' % (nanoseconds // 1000000)
    if nanoseconds % 1000 == 0:
        return '.%06d' % (nanoseconds // 1000)
    return '.%09d' % nanoseconds


def written_year(year):
    if 0 <= year <= 9999:
        return '%04d' % year
    return ('-' if year < 0 else '+') + '%06d' % abs(year)


def written_date(year, month, day):
    return '%s-%02d-%02d' % (written_year(year), month, day)


def written_offset(seconds):
    if seconds == 0:
        return 'Z'
    sign = '-' if seconds < 0 else '+'
    size = abs(seconds)
    text = '%s%02d:%02d' % (sign, size // 3600, size // 60 % 60)
    if size % 60:
        text += ':%02d' % (size % 60)
    return text


def refusal(error):
    message = str(error)
    if 'Invalid isoformat' in message or 'isoformat string' in message:
        return 'invalid_text'
    if re.search(r'\b(year|month|day)\b', message) or 'week' in message:
        return 'invalid_date'
    if re.search(r'\b(hour|minute|second|microsecond)\b', message):
        return 'invalid_time'
    if 'offset' in message:
        return 'invalid_offset'
    raise Failure('unclassified refusal from Python: %r' % message)


def number_of(year, month, day):
    """Hinnant's days_from_civil."""
    year -= month <= 2
    era = year // 400
    year_of_era = year - era * 400
    day_of_year = (153 * (month + (-3 if month > 2 else 9)) + 2) // 5 + day - 1
    day_of_era = (year_of_era * 365 + year_of_era // 4 - year_of_era // 100
                  + day_of_year)
    return era * 146097 + day_of_era - 719468


def from_number(days):
    days += 719468
    era = days // 146097
    day_of_era = days - era * 146097
    year_of_era = (day_of_era - day_of_era // 1460 + day_of_era // 36524
                   - day_of_era // 146096) // 365
    day_of_year = day_of_era - (365 * year_of_era + year_of_era // 4
                                - year_of_era // 100)
    month_part = (5 * day_of_year + 2) // 153
    day = day_of_year - (153 * month_part + 2) // 5 + 1
    month = month_part + 3 if month_part < 10 else month_part - 9
    return year_of_era + era * 400 + (month <= 2), month, day


RFC_PATTERN = re.compile(r'(\d{4})-(\d{2})-(\d{2})[Tt ](\d{2}):(\d{2}):(\d{2})'
                         r'(\.\d+)?([Zz]|[+-]\d{2}:\d{2})\Z', re.ASCII)
#  The forms core/date reads, as ISO 8601 writes them.
DATE_SYNTAX = re.compile(
    r'(?P<year>[+-]\d{6}|\d{4})(?:-(?:(?P<em>\d{2})-(?P<ed>\d{2})'
    r'|W(?P<ew>\d{2})(?:-(?P<ewd>\d))?|(?P<eo>\d{3}))(?![\d-])'
    r'|(?:(?P<bm>\d{2})(?P<bd>\d{2})|W(?P<bw>\d{2})(?P<bwd>\d)?'
    r'|(?P<bo>\d{3}))(?!\d))', re.ASCII)
TIME_SYNTAX = re.compile(
    r'(?P<h>\d{2})(?::(?P<em>\d{2})(?::(?P<es>\d{2})(?:[.,](?P<ef>\d+))?)?'
    r'|(?P<bm>\d{2})(?:(?P<bs>\d{2})(?:[.,](?P<bf>\d+))?)?)?(?![\d:])', re.ASCII)
OFFSET_SYNTAX = re.compile(
    r'(?P<z>[Zz])|(?P<sign>[+-])(?P<h>\d{2})(?::(?P<em>\d{2})'
    r'(?::(?P<es>\d{2}))?|(?P<bm>\d{2})(?P<bs>\d{2})?)?(?![\d:])', re.ASCII)


class Refused(Exception):
    """core/date's refusal of a text, by its atom."""

    def __init__(self, atom):
        super().__init__(atom)
        self.atom = atom


def weeks_in(year):
    starts = (number_of(year, 1, 1) + 3) % 7 + 1
    return 53 if starts == 4 or (starts == 3 and calendar.isleap(year)) else 52


def own_date(found):
    """The date a DATE_SYNTAX match names by core/date's calendar, or None
    for no such date."""
    if found.group('year') == '-000000':
        raise Refused('invalid_text')
    year = int(found.group('year'))
    month = found.group('em') or found.group('bm')
    week = found.group('ew') or found.group('bw')
    ordinal = found.group('eo') or found.group('bo')
    if month is not None:
        day = int(found.group('ed') or found.group('bd'))
        month = int(month)
        if month < 1 or month > 12 or day < 1 \
                or day > days_in_month(year, month):
            return None
        return year, month, day
    if week is not None:
        week = int(week)
        weekday = int(found.group('ewd') or found.group('bwd') or 1)
        if week < 1 or week > weeks_in(year) or weekday < 1 or weekday > 7:
            return None
        jan4 = number_of(year, 1, 4)
        monday = jan4 - (jan4 + 3) % 7
        return from_number(monday + (week - 1) * 7 + weekday - 1)
    ordinal = int(ordinal)
    if ordinal < 1 or ordinal > (366 if calendar.isleap(year) else 365):
        return None
    return from_number(number_of(year, 1, 1) + ordinal - 1)


def own_time(found):
    hour = int(found.group('h'))
    minute = int(found.group('em') or found.group('bm') or 0)
    second = int(found.group('es') or found.group('bs') or 0)
    fraction = found.group('ef') or found.group('bf') or ''
    if hour > 23 or minute > 59 or second > 59:
        return None
    return hour, minute, second, int((fraction + '000000000')[:9])


def own_offset(found):
    if found.group('z'):
        return 0
    hour = int(found.group('h'))
    minute = int(found.group('em') or found.group('bm') or 0)
    second = int(found.group('es') or found.group('bs') or 0)
    if hour > 23 or minute > 59 or second > 59:
        return None
    size = hour * 3600 + minute * 60 + second
    return -size if found.group('sign') == '-' else size


def own_reading(kind, source):
    """What core/date reads from SOURCE by its documented rules: a
    (date, time, offset) triple, each None where KIND reads none, or
    Refused.  The text is checked whole before the date, the date before
    the time and the time before the offset."""
    if kind == 'rfc3339' and not RFC_PATTERN.match(source):
        raise Refused('invalid_text')
    at = 0
    timed = kind == 'time'
    date_match = time_match = offset_match = None
    if kind != 'time':
        date_match = DATE_SYNTAX.match(source)
        if date_match is None:
            raise Refused('invalid_text')
        at = date_match.end()
        if kind != 'date' and not (kind == 'date_time' and at == len(source)):
            if at == len(source) or source[at] not in 'Tt ':
                raise Refused('invalid_text')
            at += 1
            timed = True
    if timed:
        time_match = TIME_SYNTAX.match(source, at)
        if time_match is None:
            raise Refused('invalid_text')
        at = time_match.end()
    if kind in ('moment', 'rfc3339'):
        offset_match = OFFSET_SYNTAX.match(source, at)
        if offset_match is None:
            raise Refused('invalid_text')
        at = offset_match.end()
    if at != len(source):
        raise Refused('invalid_text')
    day = clock = offset = None
    if date_match is not None:
        day = own_date(date_match)
        if day is None:
            raise Refused('invalid_date')
    if time_match is not None:
        clock = own_time(time_match)
        if clock is None:
            raise Refused('invalid_time')
    elif kind == 'date_time':
        clock = (0, 0, 0, 0)
    if offset_match is not None:
        offset = own_offset(offset_match)
        if offset is None:
            raise Refused('invalid_offset')
    return day, clock, offset


def python_reading(kind, source):
    """Python's reading of SOURCE, with the `t` and `z` RFC 3339 lets be
    lower case upper-cased, as a (date, time, offset) triple, or its
    refusal's atom."""
    text = source
    if kind in ('date_time', 'moment', 'rfc3339'):
        text = re.sub(r'(?<=\d)t(?=\d)', 'T', text)
        text = re.sub(r'(?<=\d)z\Z', 'Z', text)
    try:
        if kind == 'date':
            found = datetime.date.fromisoformat(text)
            return (found.year, found.month, found.day), None, None
        if kind == 'time':
            found = datetime.time.fromisoformat(text)
            day = None
        else:
            found = datetime.datetime.fromisoformat(text)
            day = (found.year, found.month, found.day)
        offset = found.utcoffset()
        return day, (found.hour, found.minute, found.second,
                     found.microsecond * 1000), \
            None if offset is None else int(offset.total_seconds())
    except ValueError as error:
        return refusal(error)


#  Where core/date's documented reading and Python's differ, and why.
#  Each rule is a test of the case and of the two readings: it holds only
#  for the difference it names, core/date's refusal or reading on one side
#  and Python's on the other, so a case the two read differently for any
#  other reason stops the script.

def accepted(theirs):
    return not isinstance(theirs, str)


def trailing_offset(text):
    """The offset at the end of TEXT as (hours, minutes, seconds, has a
    fraction), or None."""
    found = re.search(r'[+-](\d{2})(?::?(\d{2}))?(?::?(\d{2}))?([.,]\d+)?\Z',
                      text, re.ASCII)
    if found is None:
        return None
    return (int(found.group(1)), int(found.group(2) or 0),
            int(found.group(3) or 0), found.group(4) is not None)


def time_part(kind, text):
    """The text after a date's separator, or all of a time's."""
    if kind == 'time':
        return text
    found = DATE_SYNTAX.match(text)
    if found is None or found.end() >= len(text):
        return ''
    return text[found.end() + 1:]


def unpaired(kind, text):
    return re.search(r'(?:^|[:+-])(?:\d|\d{3}|\d{5}|\d{7,})(?:[^\d]|\Z)',
                     time_part(kind, text), re.ASCII) is not None


def bad_separator(kind, text):
    """Whether TEXT has a calendar date, extended or basic, followed by a
    character that is no separator, a digit of the time included."""
    found = re.match(r'(?:\d{4}-\d{2}-\d{2}|\d{8})(.)', text, re.ASCII)
    return (kind in ('date_time', 'moment', 'rfc3339') and found is not None
            and found.group(1) not in 'Tt ')


RULES_OF_TEXT = (
    ('RFC 3339 has one form, its own; Python reads every ISO 8601 form',
     lambda kind, text, refused, theirs: kind == 'rfc3339'
     and refused == 'invalid_text' and accepted(theirs)
     and not RFC_PATTERN.match(text)),
    ('a date and its time are separated by T, t or a space only; Python'
     ' takes any character, and reads the time after it',
     lambda kind, text, refused, theirs: refused == 'invalid_text'
     and (accepted(theirs) or theirs == 'invalid_time')
     and bad_separator(kind, text)),
    ('expanded years, ordinal dates and year zero are read; Python reads'
     ' none',
     lambda kind, text, refused, theirs: theirs == 'invalid_text'
     and refused in (None, 'invalid_date', 'invalid_time', 'invalid_offset')
     and re.match(r'[+-]\d{6}|0000|\d{4}-?\d{3}(?!\d)', text, re.ASCII)
     is not None),
    ('year zero is a year; Python calls it no such date',
     lambda kind, text, refused, theirs: refused is None
     and theirs == 'invalid_date' and text.startswith('0000')),
    ('24:00 is past the day; Python reads it',
     lambda kind, text, refused, theirs: refused == 'invalid_time'
     and accepted(theirs) and time_part(kind, text).startswith('24')),
    ('the digits of a time and an offset come in pairs; Python reads odd'
     ' ones, or a time out of range from them',
     lambda kind, text, refused, theirs: refused == 'invalid_text'
     and (accepted(theirs) or theirs == 'invalid_time')
     and unpaired(kind, text)),
    ('a week or weekday out of range is no such date; Python calls it bad'
     ' text',
     lambda kind, text, refused, theirs: refused == 'invalid_date'
     and theirs == 'invalid_text' and 'W' in text),
    ('an offset of 60 minutes or seconds is no such offset; Python carries'
     ' it into the next field',
     lambda kind, text, refused, theirs: refused == 'invalid_offset'
     and accepted(theirs) and trailing_offset(text) is not None
     and max(trailing_offset(text)[1:3]) >= 60),
    ('the offset is checked after the date and the time; Python checks it'
     ' first',
     lambda kind, text, refused, theirs: theirs == 'invalid_offset'
     and refused in ('invalid_date', 'invalid_time')
     and trailing_offset(text) is not None
     and trailing_offset(text)[0] >= 24),
    ('an offset has no fraction; Python reads one',
     lambda kind, text, refused, theirs: refused == 'invalid_text'
     and accepted(theirs) and trailing_offset(text) is not None
     and trailing_offset(text)[3]),
    ('a time of day and a date-time read no offset; Python reads one',
     lambda kind, text, refused, theirs: kind in ('time', 'date_time')
     and refused == 'invalid_text' and accepted(theirs)
     and theirs[2] is not None),
    ('a moment needs an offset; Python reads one without',
     lambda kind, text, refused, theirs: kind == 'moment'
     and refused == 'invalid_text' and accepted(theirs)
     and theirs[2] is None),
    ('a time of day has no leading T; Python reads one',
     lambda kind, text, refused, theirs: kind == 'time'
     and refused == 'invalid_text' and accepted(theirs)
     and text[:1] in ('T', 't')),
)


def same_reading(kind, mine, theirs):
    """Whether two readings agree, the time's fraction to Python's
    microseconds."""
    if isinstance(theirs, str):
        return False
    day, clock, offset = mine
    their_day, their_clock, their_offset = theirs
    if kind in ('time', 'date_time') and their_offset is not None:
        return False
    if kind in ('moment', 'rfc3339') and their_offset is None:
        return False
    if day is not None and day != their_day:
        return False
    if clock is not None and (clock[:3] != their_clock[:3]
                              or clock[3] // 1000 != their_clock[3] // 1000):
        return False
    return offset is None or offset == their_offset


EXPLAINED = {}


def text_result(kind, source):
    """The line core/date writes for SOURCE read by KIND, after comparing
    its reading with Python's."""
    try:
        mine = own_reading(kind, source)
        refused = None
    except Refused as found:
        mine = None
        refused = found.atom
    theirs = python_reading(kind, source)
    if refused is not None:
        agree = theirs == refused
    else:
        agree = same_reading(kind, mine, theirs)
    if not agree:
        reasons = [reason for reason, test in RULES_OF_TEXT
                   if test(kind, source, refused, theirs)]
        if not reasons:
            raise Failure('%s %r: core/date reads %s and Python %s, and no'
                          ' rule says why' % (kind, source, refused or mine,
                                               theirs))
        EXPLAINED[reasons[0]] = EXPLAINED.get(reasons[0], 0) + 1
    if refused is not None:
        return refused
    day, clock, offset = mine
    if kind == 'date':
        return written_date(*day)
    clock_text = '%02d:%02d:%02d%s' % (clock[0], clock[1], clock[2],
                                       written_fraction(clock[3]))
    if kind == 'time':
        return clock_text
    text = '%sT%s' % (written_date(*day), clock_text)
    if offset is not None:
        text += written_offset(offset)
    return text


def text_cases():
    cases = []
    for kind, sources in zip(KINDS, (DATES, TIMES, DATE_TIMES, MOMENTS,
                                     RFC3339)):
        for source in sources:
            cases.append((kind, source))
    for source in MUTATED:
        variants = set()
        for index in range(len(source)):
            variants.add(source[:index] + source[index + 1:])
            variants.add(source[:index] + source[index] + source[index:])
        for variant in sorted(variants):
            for kind in ('moment', 'rfc3339'):
                cases.append((kind, variant))
    for kind, source in cases:
        if not source.isascii():
            continue
    return [(kind, source) for kind, source in cases
            if source.isascii() or kind == 'date']


def text_program(cases):
    rows = ',\n'.join('    (kind: %d, text: %s)' % (KINDS.index(kind),
                                                    landin_string(source.encode()))
                      for kind, source in cases)
    return '''\
--  Written by scripts/date_oracle.py; edit that and run it again.
--
--  Text core/date reads, one case a line: the call, the text in brackets
--  and what was read, written back by core/date, or the atom it was
--  refused with.  The script took the expected lines from Python's
--  fromisoformat, and from core/date's own rules where it reads ISO 8601
--  differently: only `T`, `t` and a space between a date and its time,
--  ordinal dates and expanded years read, 24:00 refused, and fractions
--  kept to nine digits.
import core/date
import core/io
import core/mem
import core/text
import hosted/blocking

case: type = struct
    kind: u8
    text: []u8
end case

names: [5]utf8 = ["date", "time", "date_time", "moment", "rfc3339"]

cases: [{count}]case = [
{rows}
]

--  What KIND reads from SOURCE, written back.
show: (inout out: text.builder, kind: u8, source: []u8) -> none ! ... =
    if kind == 0 then
        try date.append_date(out, try date.parse_date(source))
    elsif kind == 1 then
        try date.append_time(out, try date.parse_time(source))
    elsif kind == 2 then
        try date.append_date_time(out, try date.parse_date_time(source))
    elsif kind == 3 then
        try date.append_moment(out, try date.parse_moment(source))
    else
        try date.append_moment(out, try date.parse_rfc3339(source))
    end if
end show

public main: () -> (code: i32) =
    host := blocking.new()
    code = 1
    mut storage: [256]u8 = zeroed
    mut out := text.over(storage)
    for each in cases do
        text.clear(out)
        text.append(out, []u8(names[usize(each.kind)])) else begin return end
        text.append(out, " [") else begin return end
        text.append(out, each.text) else begin return end
        text.append(out, "] ") else begin return end
        start: usize = text.length(out)
        show(out, each.kind, each.text) else (problem)
            text.truncate(out, start)
            text.append(out, []u8(compiler.name(problem))) else begin
                return
            end
        end
        text.append_byte(out, u8('\\n')) else begin return end
        io.write(host, io.out(host), text.used(out)) else begin return end
    end for
    code = 0
end main
'''.format(count=len(cases), rows=rows)


def text_expected(cases):
    lines = []
    for kind, source in cases:
        result = text_result(kind, source)
        if result.startswith('invalid_'):
            result = 'date.' + result
        lines.append('%s [%s] %s\n' % (kind, source, result))
    return ''.join(lines)


# --- zones -----------------------------------------------------------------

def tzif_parts(data):
    """The version and the version-2 block and footer of a TZif file."""
    if data[:4] != b'TZif':
        raise Failure('not a TZif file')
    version = data[4:5]
    counts = struct.unpack('>6l', data[20:44])
    isut, isstd, leap, times, types, chars = counts
    first = times * 5 + types * 6 + chars + leap * 8 + isstd + isut
    if version == b'\0':
        raise Failure('a version-1 file')
    second = data[44 + first:]
    counts = struct.unpack('>6l', second[20:44])
    isut, isstd, leap, times, types, chars = counts
    size = times * 9 + types * 6 + chars + leap * 12 + isstd + isut
    return version, second[:44 + size], second[44 + size:]


def slim(data):
    """DATA rewritten as `zic -b slim` writes a file: a version-1 block of
    one type and one name byte, then the version-2 block and footer."""
    version, block, footer = tzif_parts(data)
    head = b'TZif' + version + bytes(15) + struct.pack('>6l', 0, 0, 0, 0, 1,
                                                       1)
    return head + bytes(6) + b'\0' + block + footer


def version_one(data):
    """DATA's version-1 block alone, as a version-1 file."""
    isut, isstd, leap, times, types, chars = struct.unpack('>6l', data[20:44])
    size = times * 5 + types * 6 + chars + leap * 8 + isstd + isut
    return b'TZif\0' + data[5:44 + size]


def unchanging_transitions():
    """A version-1 file of 66 transitions a second apart, from -66 to -1,
    every one to UTC but the last, which goes to an hour east: a zone
    whose one change hides behind 65 that change nothing."""
    count = 66
    head = b'TZif\0' + bytes(15) + struct.pack('>6l', 0, 0, 0, count, 2, 8)
    times = b''.join(struct.pack('>l', at) for at in range(-count, 0))
    kinds = bytes([0] * (count - 1) + [1])
    types = struct.pack('>lBB', 0, 0, 0) + struct.pack('>lBB', 3600, 0, 4)
    return head + times + kinds + types + b'UTC\0ONE\0'


def refused_files(data):
    """Files RFC 8536 refuses, each made from DATA, a slim file of a few
    transitions, and what is wrong with it."""
    version, block, footer = tzif_parts(data)
    whole = slim(data)
    start = len(whole) - len(block) - len(footer)
    isut, isstd, leap, times, types, chars = struct.unpack('>6l',
                                                           block[20:44])
    body = start + 44
    names = body + times * 9 + types * 6

    def patched(at, new):
        return whole[:at] + new + whole[at + len(new):]

    def counted(index, value):
        return patched(start + 20 + index * 4, struct.pack('>l', value))
    return (
        ('its magic is not TZif', b'TZiF' + whole[4:]),
        ('its version is 5', whole[:4] + b'5' + whole[5:]),
        ('it ends a byte short of its footer', whole[:-1]),
        ('it ends inside its second header', whole[:start + 30]),
        ('it ends inside its body', whole[:names]),
        ('it has no type', counted(4, 0)),
        ('it has no name byte', counted(5, 0)),
        ('its counts pass the file', counted(3, 0x7fffffff)),
        ('its standard indicators are neither none nor one a type',
         counted(1, 1) if types != 1 else counted(1, 2)),
        ('two transitions are out of order',
         patched(body + 8, whole[body:body + 8])),
        ('a transition names a type past the last',
         patched(body + times * 8, bytes([types]))),
        ('a type is daylight saving time by 2',
         patched(body + times * 9 + 4, b'\x02')),
        ('a name has no end', whole[:names] + b'X' * chars
         + whole[names + chars:]),
        ('its footer has no newline before it',
         whole[:len(whole) - len(footer)] + b' ' + footer[1:]),
        ('its footer has no newline after it', whole[:-1] + b' '),
        ('its footer is no TZ rule', whole[:len(whole) - len(footer)]
         + b'\nEST\n'),
        ('its second header names another version',
         whole[:start + 4] + (b'4' if whole[start + 4:start + 5] != b'4'
                              else b'2') + whole[start + 5:]),
        ('bytes follow its footer', whole + b'x'),
    )


def rule_file(rule):
    """A TZif file of no transitions whose footer is RULE."""
    head = b'TZif2' + bytes(15) + struct.pack('>6l', 0, 0, 0, 0, 1, 1)
    body = bytes(6) + b'\0'
    return head + body + head + body + b'\n' + rule.encode() + b'\n'


def first_type_is_standard(data):
    _, block, _ = tzif_parts(data)
    isut, isstd, leap, times, types, chars = struct.unpack('>6l',
                                                           block[20:44])
    start = 44 + times * 9
    return block[start + 4] == 0


def state(zone, seconds):
    at = datetime.datetime.fromtimestamp(seconds, zone)
    offset = int(at.utcoffset().total_seconds())
    return offset, at.dst() != datetime.timedelta(0), at.tzname()


def table_times(data):
    if data[4:5] == b'\0':
        times = struct.unpack('>l', data[32:36])[0]
        return list(struct.unpack('>%dl' % times, data[44:44 + times * 4]))
    _, block, _ = tzif_parts(data)
    times = struct.unpack('>l', block[32:36])[0]
    return list(struct.unpack('>%dq' % times, block[44:44 + times * 8]))


def changes(zone, data):
    """Every change of offset, daylight saving or name from 1800 to 2100,
    found by bisection between six-hourly readings and the file's own
    transition times."""
    points = set(range(SPAN_FIRST, SPAN_LAST, 21600))
    for at in table_times(data):
        if SPAN_FIRST < at < SPAN_LAST:
            points.update((at - 1, at))
    points = sorted(points)
    found = []
    before = state(zone, points[0])
    for left, right in zip(points, points[1:]):
        after = state(zone, right)
        if after != before:
            low, high = left, right
            while high - low > 1:
                middle = (low + high) // 2
                if state(zone, middle) == before:
                    low = middle
                else:
                    high = middle
            found.append(high)
        before = after
    return found


def fold_state(hash_value, reading):
    offset, daylight, name = reading
    hash_value = fold(hash_value, offset)
    hash_value = fold(hash_value, 1 if daylight else 0)
    raw = name.encode().ljust(16, b'\0')
    for byte in raw:
        hash_value = fold(hash_value, byte)
    return hash_value


SHOWN = {'unique': 0, 'repeated': 1, 'skipped': 2}


def resolution(zone, local):
    naive = EPOCH + datetime.timedelta(seconds=local)
    first = int(naive.replace(tzinfo=zone, fold=0).utcoffset().total_seconds())
    second = int(naive.replace(tzinfo=zone,
                               fold=1).utcoffset().total_seconds())
    if first == second:
        shown = 'unique'
    else:
        back = datetime.datetime.fromtimestamp(local - first, zone)
        shown = 'repeated' if back.replace(tzinfo=None) == naive else 'skipped'
    return SHOWN[shown], first, second


def fold_resolution(hash_value, found):
    for value in found:
        hash_value = fold(hash_value, value)
    return hash_value


def zone_digests(zone, found, first, last):
    readings = BASIS
    resolutions = BASIS
    for at in found:
        before = state(zone, at - 1)
        after = state(zone, at)
        readings = fold_state(readings, before)
        readings = fold_state(readings, after)
        low, high = before[0], after[0]
        for local in (at + low - 1, at + low, at + high - 1, at + high,
                      at + (low + high) // 2):
            resolutions = fold_resolution(resolutions,
                                          resolution(zone, local))
    for at in range(first, last, STEP):
        readings = fold_state(readings, state(zone, at))
        resolutions = fold_resolution(resolutions, resolution(zone, at))
    return readings, resolutions


def zone_program(directory, version):
    entries = []
    for name in ZONES:
        data = (directory / name).read_bytes()
        if not first_type_is_standard(data):
            raise Failure('%s: its first type is daylight saving time, where'
                          ' Python and RFC 8536 differ' % name)
        zone = zoneinfo.ZoneInfo.from_file(open(directory / name, 'rb'),
                                           key=name)
        written = data if name == WHOLE else slim(data)
        entries.append((name, written, None, zone, data))
    one = version_one((directory / 'Asia/Kathmandu').read_bytes())
    import io
    entries.append(('Asia/Kathmandu as a version-1 file', one, None,
                    zoneinfo.ZoneInfo.from_file(io.BytesIO(one)),
                    (directory / 'Asia/Kathmandu').read_bytes()))
    many = unchanging_transitions()
    entries.append(('65 transitions that change nothing before one that'
                    ' does', many, None,
                    zoneinfo.ZoneInfo.from_file(io.BytesIO(many)), many))
    for rule in RULES:
        written = rule_file(rule)
        import io
        zone = zoneinfo.ZoneInfo.from_file(io.BytesIO(written), key=rule)
        entries.append((rule, written, rule, zone, written))
    names = [entry[0] for entry in entries]
    for name in FIRMWARE_ZONES:
        if name not in names:
            raise Failure('firmware zone %s is not among the zones' % name)
    shapes = []
    london = (directory / 'Europe/London').read_bytes()
    kathmandu = slim((directory / 'Asia/Kathmandu').read_bytes())
    found_of = {}
    for first, last, chosen, refused_from in (
            (SPAN_FIRST, SPAN_LAST, names, london),
            (FIRMWARE_FIRST, FIRMWARE_LAST, FIRMWARE_ZONES, kathmandu)):
        blocks = []
        rows = []
        for index, (name, written, rule, zone, data) in enumerate(entries):
            if name not in chosen:
                continue
            if name not in found_of:
                found_of[name] = changes(zone, data)
            found = [at for at in found_of[name] if first < at < last]
            readings, resolutions = zone_digests(zone, found, first, last)
            blocks.append('    --  %s\n    zone_%d: []u8 = %s\n%s' % (
                name, index, landin_string(written), indented(
                    landin_words('changes_%d' % index, found, 'i64')
                    if found else 'changes_%d: []i64 = []\n' % index)))
            rows.append('        (data: zone_%d, rule: %s, changes: changes_%d%s,'
                        ' readings: 0x%016x, resolutions: 0x%016x)'
                        % (index, landin_string((rule or '').encode()), index,
                           '[0..<%d]' % len(found) if found else '',
                           readings, resolutions))
        refused = ['        --  %s\n        %s' % (reason, landin_string(data))
                   for reason, data in refused_files(refused_from)]
        shapes.append('    first: i64 = %d\n    last: i64 = %d\n\n%s\n'
                      '    entries: [%d]entry = [\n%s\n    ]\n\n'
                      '    refused: [%d][]u8 = [\n%s\n    ]\n'
                      % (first, last, '\n'.join(blocks), len(rows),
                         ',\n'.join(rows), len(refused), ',\n'.join(refused)))

    return '''\
--  Written by scripts/date_oracle.py; edit that and run it again.
--
--  core/date/tz against Python's zoneinfo, over zones of the IANA time
--  zone database {version}, whose TZif files are written below, every one
--  but America/New_York rewritten as `zic -b slim` writes it, and zones of
--  POSIX TZ rules alone, each read from a TZif file of no transitions and
--  from its text.  For each zone the program lists the changes from 1800
--  to 2100 with tz.next_change against the list the script found, and
--  folds what tz.info_at gives before and at each change and every
--  {step} seconds, and how tz.resolve shows the local times about each
--  change and every {step} local seconds, into FNV-1a digests the script
--  computed.  It exits 42 when all agree, and otherwise with 100 plus
--  four times the zone's number plus one for its changes, two for what
--  it keeps and three for its resolutions.  Last, each file of
--  `refused`, made from Europe/London's with one fault RFC 8536 forbids,
--  is refused, or the program exits 60 plus its number.  Firmware checks
--  {firmware_zones} from 1970 to 2040, and refuses the same faults made in
--  Asia/Kathmandu's file, the smallest, against digests of its own.
import core/date
import core/date/tz
import core/time

entry: type = struct
    data: []u8
    rule: []u8
    changes: []i64
    readings: u64
    resolutions: u64
end entry

fixed if compiler.os == freestanding then
{firmware}else
{hosted}end if

fold: (inout hash: u64, value: u64) -> none =
    hash = (hash ^ value) *% 0x100000001b3
end fold

signed: (value: i64) -> (word: u64) =
    word = if value < 0 then 0 -% u64(0 - (value + 1)) -% 1 else u64(value)
           end if
end signed

fold_info: (inout hash: u64, at: tz.info) -> none =
    fold(hash, signed(i64(at.offset)))
    fold(hash, if at.daylight_saving then 1 else 0 end if)
    for byte in at.name do
        fold(hash, u64(byte))
    end for
end fold_info

fold_resolution: (inout hash: u64, place: tz.zone, local: i64) -> none =
    day := date.date_time_of((seconds: local, nanoseconds: 0), 0) else begin
        compiler.unreachable()
    end
    found: tz.resolution = tz.resolve(place, day)
    fold(hash, if found.shown == tz.unique then 0
               elsif found.shown == tz.repeated then 1 else 2 end if)
    fold(hash, signed(i64(found.earlier_offset)))
    fold(hash, signed(i64(found.later_offset)))
end fold_resolution

info: (place: tz.zone, at: i64) -> (result: tz.info) =
    result = tz.info_at(place, (seconds: at, nanoseconds: 0))
end info

--  The zone's number in the code when it differs, zero when it agrees.
check: (place: tz.zone, each: entry) -> (problem: i32) =
    problem = 1
    mut at: i64 = first
    for expected in each.changes do
        (found: found, at: next) := tz.next_change(place, at)
        return when not found or next <> expected
        at = next
    end for
    (found: more, at: beyond) := tz.next_change(place, at)
    return when more and beyond < last
    mut readings: u64 = 0xcbf29ce484222325
    mut resolutions: u64 = 0xcbf29ce484222325
    for change in each.changes do
        before: tz.info = info(place, change - 1)
        after: tz.info = info(place, change)
        fold_info(readings, before)
        fold_info(readings, after)
        low: i64 = i64(before.offset)
        high: i64 = i64(after.offset)
        points: [5]i64 = [change + low - 1, change + low, change + high - 1,
                          change + high, change + (low + high) / 2]
        for local in points do
            fold_resolution(resolutions, place, local)
        end for
    end for
    mut moment: i64 = first
    while moment < last do
        fold_info(readings, info(place, moment))
        fold_resolution(resolutions, place, moment)
        moment = moment + {step}
    end while
    problem = 2
    return when readings <> each.readings
    problem = 3
    return when resolutions <> each.resolutions
    problem = 0
end check

public main: () -> (code: i32) =
    for each, index in entries do
        code = 100 + 4 * i32(index)
        place := tz.load(each.data) else begin return end
        problem: i32 = check(place, each)
        code = code + problem
        return when problem <> 0
        if lenof each.rule > 0 then
            code = 100 + 4 * i32(index)
            ruled := tz.posix(each.rule) else (problem)
                _ = problem
                return
            end
            again: i32 = check(ruled, each)
            code = code + again
            return when again <> 0
        end if
    end for
    for data, index in refused do
        code = 60 + i32(index)
        _ = tz.load(data) else (problem)
            code = if problem == tz.invalid_zone then 0 else code end if
        end
        return when code <> 0
    end for
    code = 42
end main
'''.format(version=version, step=STEP, firmware=shapes[1],
           hosted=shapes[0],
           firmware_zones=', '.join(FIRMWARE_ZONES[:-1]) + ' and '
           + FIRMWARE_ZONES[-1])


# --- writing ---------------------------------------------------------------

def default_refine():
    found = sorted(ROOT.glob('compiler/ada/build/*/*/bin/refine'),
                   key=lambda path: path.stat().st_mtime)
    if not found:
        raise Failure('no refine: build one with ./scripts/dev-build.sh, or name'
                      ' one with --refine')
    return found[-1]


META = {
    'date-calendar-oracle': '''\
class: runtime
profiles: standard
summary: core/date's calendar agrees with Python's datetime over every day of years 1 to 9999, months added, ISO week dates and weeks, and the leap years of every year it holds, compared by digests scripts/date_oracle.py computed, and reads every 9,973rd day of its whole range back; firmware checks the years 1900 to 2100
program: main.ldn
root: ../../../../..
status: 42
targets: linux-x86-64, linux-arm64, linux-rv64, darwin-arm64, freebsd-x86-64, freebsd-arm64, cortex-m0, windows-x86-64, windows-arm64
constructs: 0290, 0360, 0540
''',
    'date-text-oracle': '''\
class: runtime
profiles: standard
summary: core/date reads ISO 8601 and RFC 3339 dates, times, date-times and offsets, and refuses what is not one with the atom that says why, as Python's fromisoformat does where core/date's rules agree with it, each case's line written by scripts/date_oracle.py
program: main.ldn
root: ../../../../..
run_expect: output.txt
stream: output
status: 0
targets: linux-x86-64, linux-arm64, linux-rv64, darwin-arm64, freebsd-x86-64, freebsd-arm64, windows-x86-64, windows-arm64
constructs: 0570, 0600, 0960
''',
    'date-zone-oracle': '''\
class: runtime
profiles: standard
summary: core/date/tz reads TZif files of the IANA database, whole and slim, and POSIX TZ rules, and agrees with Python's zoneinfo on every change from 1800 to 2100, the offset, daylight saving time and name at and between them, and how local times about them are shown, compared by digests scripts/date_oracle.py computed; firmware checks four zones from 1970 to 2040
program: main.ldn
root: ../../../../..
status: 42
targets: linux-x86-64, linux-arm64, linux-rv64, darwin-arm64, freebsd-x86-64, freebsd-arm64, windows-x86-64, windows-arm64
constructs: 0520, 0540, 0570
''',
}


def write(refine, name, source, expected=None):
    fixture = FIXTURES / name
    fixture.mkdir(parents=True, exist_ok=True)
    path = fixture / 'main.ldn'
    path.write_text(source, encoding='utf-8')
    formatted = subprocess.run([str(refine), 'fmt', str(path)],
                               capture_output=True, text=True, check=False)
    if formatted.returncode != 0:
        raise Failure('refine fmt refused %s:\n%s' % (path, formatted.stderr))
    (fixture / 'fixture.meta').write_text(META[name], encoding='utf-8')
    if expected is not None:
        (fixture / 'output.txt').write_text(expected, encoding='utf-8')
    print(fixture.relative_to(ROOT))


def run(refine, name, expected):
    fixture = FIXTURES / name
    done = subprocess.run([str(refine), 'run', str(fixture / 'main.ldn'),
                           '--root', str(ROOT)], capture_output=True,
                          check=False)
    status = 42 if expected is None else 0
    if done.returncode != status:
        raise Failure('%s exited %d:\n%s' % (name, done.returncode,
                                             done.stderr.decode()))
    if expected is not None and done.stdout.decode() != expected:
        mine = done.stdout.decode().splitlines()
        theirs = expected.splitlines()
        shown = [('  ran:      %s\n  expected: %s' % (a, b))
                 for a, b in zip(mine, theirs) if a != b][:400]
        raise Failure('%s differs:\n%s' % (name, '\n'.join(shown)))
    print('%s: ran as expected' % name)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    lane_refine.argument(parser, required=False, environment=True)
    parser.add_argument('--zoneinfo', type=Path, default=None)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--only', choices=sorted(META), action='append')
    args = parser.parse_args()
    try:
        refine = args.refine or default_refine()
        directory = args.zoneinfo or Path(zoneinfo.TZPATH[0])
        version_file = directory / 'tzdata.zi'
        version = 'of unknown version'
        if version_file.exists():
            first = version_file.read_text().splitlines()[0]
            version = first.replace('# version ', '')
        chosen = args.only or sorted(META)
        made = {}
        if 'date-calendar-oracle' in chosen:
            made['date-calendar-oracle'] = (calendar_program(), None)
        if 'date-text-oracle' in chosen:
            cases = text_cases()
            made['date-text-oracle'] = (text_program(cases),
                                        text_expected(cases))
        if 'date-zone-oracle' in chosen:
            made['date-zone-oracle'] = (zone_program(directory, version), None)
        for name, (source, expected) in made.items():
            write(refine, name, source, expected)
        for reason, count in sorted(EXPLAINED.items()):
            print('  %4d cases differ from Python: %s' % (count, reason))
        if args.run:
            for name, (source, expected) in made.items():
                run(refine, name, expected)
        return 0
    except Failure as failure:
        print('date_oracle: %s' % failure, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
