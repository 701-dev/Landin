// The library's regex part, measured: the reference for the operations of
// measure-library-regex, by the Rust regex crate, whose syntax and
// leftmost-first meaning strings/regex follows, on the same input made by
// the same splitmix64 draws.  regex.json names the routine behind each
// line; regex.cc answers the same operations by RE2 and PCRE2.
//
//   regex-ref               every operation once at its small size
//   regex-ref OP REPS       OP REPS times at its stated size
//   regex-ref all REPS      every operation so, in order
//
// REPS may be 0: the input is made and the patterns compiled, and nothing
// else runs.  Each repetition passes the haystack and the compiled pattern
// through std::hint::black_box and folds its own whole result, every
// match's place or the replaced text, as the Landin program does, so no
// repetition can be hoisted out of the loop or skip its work.

use regex::{CaptureLocations, Regex};
use std::hint::black_box;

const TEXT_STATED: usize = 1048576;
const TEXT_SMALL: usize = 8192;

const FNV_BASIS: u64 = 0xcbf29ce484222325;
const FNV_PRIME: u64 = 0x100000001b3;

fn fold_byte(h: &mut u64, b: u8) {
    *h = (*h ^ b as u64).wrapping_mul(FNV_PRIME);
}

fn fold_u64(h: &mut u64, v: u64) {
    for i in 0..8 {
        fold_byte(h, (v >> (8 * i)) as u8);
    }
}

// The length and every sixteenth byte, as the Landin program folds them.
fn fold_bytes(h: &mut u64, p: &[u8]) {
    fold_u64(h, p.len() as u64);
    let mut i = 0;
    while i < p.len() {
        fold_byte(h, p[i]);
        i += 16;
    }
}

fn splitmix(s: &mut u64) -> u64 {
    *s = s.wrapping_add(0x9E3779B97F4A7C15);
    let mut z = *s;
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
    z ^ (z >> 31)
}

// Inputs, byte for byte the Landin program's.

const LEVELS: [&str; 4] = ["INFO", "WARN", "ERROR", "DEBUG"];
const METHODS: [&str; 4] = ["GET", "POST", "PUT", "GET"];
const STATUSES: [u64; 8] = [200, 200, 200, 404, 500, 302, 200, 301];
const WORDS: [&str; 16] = [
    "alpha", "beta", "gamma", "delta", "cache", "miss", "hit", "request", "timeout", "retry",
    "socket", "closed", "open", "read", "write", "error",
];

fn make_log(size: usize) -> String {
    use std::fmt::Write;
    let mut s = String::new();
    let mut st: u64 = 0x10c;
    while s.len() < size {
        let r = splitmix(&mut st);
        let w = splitmix(&mut st);
        writeln!(
            s,
            "{}.{}.{}.{} - user{} [{}] {} /{}/{} status={} bytes={} msg: {} {}",
            r & 0xff,
            (r >> 8) & 0xff,
            (r >> 16) & 0xff,
            (r >> 24) & 0xff,
            (r >> 32) % 1000,
            LEVELS[((r >> 42) & 3) as usize],
            METHODS[((r >> 44) & 3) as usize],
            WORDS[(w & 15) as usize],
            WORDS[((w >> 4) & 15) as usize],
            STATUSES[((r >> 46) & 7) as usize],
            (r >> 49) % 100000,
            WORDS[((w >> 8) & 15) as usize],
            WORDS[((w >> 12) & 15) as usize]
        )
        .unwrap();
    }
    s
}

fn make_dna(size: usize) -> String {
    const BASES: [char; 4] = ['a', 'c', 'g', 't'];
    let mut s = String::new();
    let mut st: u64 = 0xd7a;
    while s.len() < size {
        let r = splitmix(&mut st);
        for i in 0..32 {
            if s.len() == size {
                break;
            }
            s.push(BASES[((r >> (2 * i)) & 3) as usize]);
        }
    }
    s
}

const LATIN: [u32; 18] = [
    0xe9, 0xe8, 0xea, 0xeb, 0xe0, 0xe2, 0xe4, 0xe7, 0xf1, 0xf6, 0xfc, 0xdf, 0xe5, 0xf8, 0xc5, 0xc9,
    0xdc, 0xd6,
];
const MARKS: [u32; 5] = [0x301, 0x300, 0x308, 0x323, 0x302];
const SPECIAL: [u32; 7] = [0x130, 0x131, 0xfb01, 0x1e9e, 0x149, 0xdf, 0x1f80];

fn push_scalar(s: &mut String, c: u32) {
    s.push(char::from_u32(c).expect("a scalar"));
}

fn make_unicode(size: usize) -> String {
    let mut s = String::new();
    let mut st: u64 = 0xc0de;
    while s.len() < size {
        let r = splitmix(&mut st);
        let kind = r & 7;
        let count = 2 + ((r >> 3) & 7);
        for i in 0..count {
            let b = (r >> (6 + 6 * i)) & 63;
            let mut c = 0x61 + (b % 26) as u32;
            let mut mark = 0;
            if kind == 1 && i == 0 {
                c = 0x41 + (b % 26) as u32;
            } else if kind == 2 && b & 1 == 0 {
                c = LATIN[(b % 18) as usize];
            } else if kind == 3 {
                mark = MARKS[(b % 5) as usize];
            } else if kind == 4 {
                c = 0x3b1 + (b % 25) as u32;
            } else if kind == 5 {
                c = 0x410 + b as u32;
            } else if kind == 6 {
                c = 0xac00 + b as u32 * 97;
            } else if kind == 7 && b & 1 == 0 {
                c = SPECIAL[((b >> 1) % 7) as usize];
            }
            push_scalar(&mut s, c);
            if mark != 0 {
                push_scalar(&mut s, mark);
                if b >= 48 {
                    push_scalar(&mut s, 0x323);
                }
            }
        }
        match (r >> 60) & 3 {
            2 => s.push(','),
            3 => s.push('.'),
            _ => {}
        }
        s.push(' ');
    }
    s
}

const EN_WORDS: [&str; 64] = [
    "the", "of", "and", "to", "a", "in", "that", "was", "he", "his", "it", "with", "is", "for",
    "as", "had", "you", "not", "be", "her", "on", "at", "by", "which", "have", "or", "from",
    "this", "said", "upon", "there", "my", "The", "He", "It", "London", "Baker", "Street", "room",
    "door", "window", "night", "morning", "letter", "case", "matter", "friend", "doctor",
    "police", "client", "investigation", "extraordinary", "circumstances", "remarkable",
    "singular", "observation", "evening", "street", "hand", "eyes", "face", "voice", "little",
    "nothing",
];
const EN_NAMES: [&str; 8] = [
    "Sherlock Holmes", "John Watson", "Irene Adler", "Inspector Lestrade", "Professor Moriarty",
    "SHERLOCK HOLMES", "sherlock holmes", "Mrs Hudson",
];
const RU_WORDS: [&str; 32] = [
    "и", "в", "не", "он", "на", "я", "что", "тот", "быть", "с", "а", "весь", "это", "как", "она",
    "по", "но", "они", "к", "у", "ты", "из", "мы", "за", "вы", "так", "от", "необходимо",
    "действительно", "преступление", "расследование", "обстоятельства",
];
const RU_NAMES: [&str; 8] = [
    "Шерлок Холмс", "Джон Уотсон", "Ирен Адлер", "инспектор Лестрейд", "профессор Мориарти",
    "ШЕРЛОК ХОЛМС", "шерлок холмс", "миссис Хадсон",
];

// Prose of at least SIZE bytes, whole groups of four tokens, as the Landin
// program's make_prose writes it.
fn make_prose(size: usize, russian: bool) -> String {
    let mut s = String::new();
    let mut st: u64 = if russian { 0x7275 } else { 0x5e71 };
    while s.len() < size {
        let r = splitmix(&mut st);
        for i in 0..4 {
            let t = (r >> (16 * i)) & 0xffff;
            if t < 0x100 {
                s.push_str(if russian { RU_NAMES[(t & 7) as usize] } else { EN_NAMES[(t & 7) as usize] });
            } else if t < 0x1000 {
                s.push_str(&t.to_string());
            } else if russian {
                s.push_str(RU_WORDS[(t & 31) as usize]);
            } else {
                s.push_str(EN_WORDS[(t & 63) as usize]);
            }
            if i < 3 {
                s.push(' ');
            }
        }
        match r >> 62 {
            0 => s.push_str(".\n"),
            1 => s.push_str(", "),
            _ => s.push(' '),
        }
    }
    s
}

const VARIANTS: [&str; 9] = [
    "agggtaaa|tttaccct",
    "[cgt]gggtaaa|tttaccc[acg]",
    "a[act]ggtaaa|tttacc[agt]t",
    "ag[act]gtaaa|tttac[agt]ct",
    "agg[act]taaa|ttta[agt]cct",
    "aggg[acg]aaa|ttt[cgt]ccct",
    "agggt[cgt]aa|tt[acg]accct",
    "agggta[cgt]a|t[acg]taccct",
    "agggtaa[cgt]|[acg]ttaccct",
];
const LOG_PATTERNS: [&str; 4] = [
    r"[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+",
    r"([a-z]+)=([0-9]+)",
    r"(?i)\[(error|warn)\]",
    r"[0-9]+",
];
// As rebar runs them, the English rows have Unicode off and the Russian on.
const REBAR_PATTERNS: [&str; 11] = [
    "(?-u)Sherlock Holmes",
    "(?i-u)Sherlock Holmes",
    "Шерлок Холмс",
    "(?i)Шерлок Холмс",
    "(?-u)Sherlock Holmes|John Watson|Irene Adler|Inspector Lestrade|Professor Moriarty",
    "(?i-u)Sherlock Holmes|John Watson|Irene Adler|Inspector Lestrade|Professor Moriarty",
    "Шерлок Холмс|Джон Уотсон|Ирен Адлер|инспектор Лестрейд|профессор Мориарти",
    "(?i)Шерлок Холмс|Джон Уотсон|Ирен Адлер|инспектор Лестрейд|профессор Мориарти",
    r"(?-u)\b[0-9A-Za-z_]+\b",
    r"\b\w+\b",
    r"\p{L}{8,13}",
];
const REBAR_RUSSIAN: [bool; 11] =
    [false, false, true, true, false, false, true, true, false, true, true];
const CAPTURE_PATTERN: &str = r"(?-u)([A-Z][a-z]+)\s+(Holmes|Watson|Adler|Lestrade|Moriarty)";

fn compile(pattern: &str) -> Regex {
    Regex::new(pattern).unwrap_or_else(|e| {
        eprintln!("regex-ref: could not compile {pattern}: {e}");
        std::process::exit(1)
    })
}

// Fold every match of RE in HAYSTACK: how many there are, the sum of where
// they begin and the sum of where they end.
fn fold_matches(h: &mut u64, re: &Regex, haystack: &str) {
    let (mut count, mut begins, mut ends) = (0u64, 0u64, 0u64);
    for m in black_box(re).find_iter(black_box(haystack)) {
        count += 1;
        begins = begins.wrapping_add(m.start() as u64);
        ends = ends.wrapping_add(m.end() as u64);
    }
    fold_u64(h, count);
    fold_u64(h, begins);
    fold_u64(h, ends);
}

fn regex_compile(reps: usize) -> u64 {
    let mut h = FNV_BASIS;
    for _ in 0..reps {
        for p in LOG_PATTERNS {
            let re = compile(black_box(p));
            fold_u64(&mut h, (re.captures_len() - 1) as u64);
        }
    }
    h
}

fn regex_variants(size: usize, reps: usize) -> u64 {
    let dna = make_dna(size);
    let res: Vec<Regex> = VARIANTS.iter().map(|p| compile(p)).collect();
    let mut h = FNV_BASIS;
    for _ in 0..reps {
        for re in &res {
            fold_matches(&mut h, re, &dna);
        }
    }
    h
}

// Fold every match of RE, a pattern of two groups, in HAYSTACK: how many
// there are, and for each group the sum of where it begins and where it
// ends, into the capture slots LOCATIONS the caller made once.
fn fold_captures(h: &mut u64, re: &Regex, locations: &mut CaptureLocations, haystack: &str) {
    let re = black_box(re);
    let haystack = black_box(haystack);
    let mut at = 0;
    let (mut count, mut first_sum, mut second_sum) = (0u64, 0u64, 0u64);
    while at <= haystack.len() {
        let Some(found) = re.captures_read_at(locations, haystack, at) else { break };
        let (Some((b1, e1)), Some((b2, e2))) = (locations.get(1), locations.get(2)) else {
            break;
        };
        count += 1;
        first_sum = first_sum.wrapping_add(b1 as u64).wrapping_add(e1 as u64);
        second_sum = second_sum.wrapping_add(b2 as u64).wrapping_add(e2 as u64);
        at = found.end();
    }
    fold_u64(h, count);
    fold_u64(h, first_sum);
    fold_u64(h, second_sum);
}

fn regex_log(size: usize, reps: usize, which: usize) -> u64 {
    let log = make_log(size);
    let re = compile(LOG_PATTERNS[which]);
    let mut locations = re.capture_locations();
    let mut out = String::with_capacity(log.len());
    let mut h = FNV_BASIS;
    for rep in 0..reps {
        if which == 1 {
            fold_captures(&mut h, &re, &mut locations, &log);
        } else if which == 3 {
            // Into a buffer made once, as replace_all writes it, counting
            // the replacements on the way.
            let source = black_box(log.as_str());
            out.clear();
            let mut last = 0;
            let mut replaced: u64 = 0;
            for m in black_box(&re).find_iter(source) {
                out.push_str(&source[last..m.start()]);
                out.push('#');
                last = m.end();
                replaced += 1;
            }
            out.push_str(&source[last..]);
            fold_u64(&mut h, replaced);
            fold_bytes(&mut h, out.as_bytes());
            // The last rep's whole text, once a run.
            if rep + 1 == reps {
                for &b in out.as_bytes() {
                    fold_byte(&mut h, b);
                }
            }
        } else {
            fold_matches(&mut h, &re, &log);
        }
    }
    h
}

fn regex_script(size: usize, reps: usize) -> u64 {
    let source = make_unicode(size);
    let re = compile(r"\p{Greek}+");
    let mut h = FNV_BASIS;
    for _ in 0..reps {
        fold_matches(&mut h, &re, &source);
    }
    h
}

fn rebar_count(size: usize, reps: usize, which: usize) -> u64 {
    let prose = make_prose(size, REBAR_RUSSIAN[which]);
    let re = compile(REBAR_PATTERNS[which]);
    let mut h = FNV_BASIS;
    for _ in 0..reps {
        fold_matches(&mut h, &re, &prose);
    }
    h
}

fn rebar_capture(size: usize, reps: usize) -> u64 {
    let prose = make_prose(size, false);
    let re = compile(CAPTURE_PATTERN);
    let mut locations = re.capture_locations();
    let mut h = FNV_BASIS;
    for _ in 0..reps {
        fold_captures(&mut h, &re, &mut locations, &prose);
    }
    h
}

const NAMES: [&str; 19] = [
    "regex-compile",
    "regex-variants",
    "regex-ip",
    "regex-captures",
    "regex-level",
    "regex-replace",
    "regex-script",
    "rebar-literal-en",
    "rebar-literal-casei-en",
    "rebar-literal-ru",
    "rebar-literal-casei-ru",
    "rebar-alternation-en",
    "rebar-alternation-casei-en",
    "rebar-alternation-ru",
    "rebar-alternation-casei-ru",
    "rebar-words-en",
    "rebar-words-ru",
    "rebar-letters-ru",
    "rebar-capture-en",
];

fn run(index: usize, stated: bool, reps: usize) -> u64 {
    let size = if stated { TEXT_STATED } else { TEXT_SMALL };
    match index {
        0 => regex_compile(reps),
        1 => regex_variants(size, reps),
        2..=5 => regex_log(size, reps, index - 2),
        6 => regex_script(size, reps),
        7..=17 => rebar_count(size, reps, index - 7),
        _ => rebar_capture(size, reps),
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let (mut first, mut last, mut reps) = (0, NAMES.len(), 1);
    let stated = args.len() > 1;
    if stated {
        if args.len() != 3 {
            eprintln!("usage: regex-ref [OP|all REPS]");
            std::process::exit(1);
        }
        reps = args[2].parse().unwrap_or_else(|_| {
            eprintln!("regex-ref: REPS is not a count");
            std::process::exit(1)
        });
        if args[1] != "all" {
            let Some(index) = NAMES.iter().position(|n| *n == args[1]) else {
                eprintln!("regex-ref: no operation {}", args[1]);
                std::process::exit(1)
            };
            first = index;
            last = index + 1;
        }
    }
    for index in first..last {
        println!("{} {}", NAMES[index], run(index, stated, reps));
    }
}
