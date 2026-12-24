// The library's regex part, measured by RE2 and PCRE2: the further
// references for the operations of measure-library-regex, whose primary
// reference is regex.rs (the Rust regex crate), on the same input made by
// the same splitmix64 draws.  Each operation is run by RE2 under its name
// with "@re2" after it, by PCRE2's interpreter with its JIT off under
// "@pcre2", the fair comparison of one matcher with another, and by PCRE2
// with its JIT under "@pcre2-jit", the ceiling.  Every pattern is UTF-8's;
// rebar_patterns below says how each engine takes Unicode's classes.
// regex.json names the routine behind each line.
//
//   regex-ref-c               every operation once at its small size
//   regex-ref-c OP REPS       OP REPS times at its stated size
//   regex-ref-c all REPS      every operation so, in order
//
// REPS may be 0: the input is made and the patterns compiled, and nothing
// else runs.

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include <re2/re2.h>

#define PCRE2_CODE_UNIT_WIDTH 8
#include <pcre2.h>

typedef uint64_t u64;

static const size_t text_stated = 1048576, text_small = 8192;

static const u64 fnv_basis = 0xcbf29ce484222325ULL, fnv_prime = 0x100000001b3ULL;

static void fold_byte(u64 &h, uint8_t b) { h = (h ^ b) * fnv_prime; }
static void fold_u64(u64 &h, u64 v) {
    for (int i = 0; i < 8; i++) fold_byte(h, (uint8_t)(v >> (8 * i)));
}
// The length and every sixteenth byte, as the Landin program folds them.
static void fold_bytes(u64 &h, const char *p, size_t n) {
    fold_u64(h, n);
    for (size_t i = 0; i < n; i += 16) fold_byte(h, (uint8_t)p[i]);
}
static void fold_every_byte(u64 &h, const char *p, size_t n) {
    for (size_t i = 0; i < n; i++) fold_byte(h, (uint8_t)p[i]);
}

// A search's whole result, as the Landin program folds it: how many
// matches, and the sums of where they (or, walking captures, each of the
// two groups) begin and end.
struct sums {
    u64 count = 0, first = 0, second = 0;
    void fold(u64 &h) const {
        fold_u64(h, count);
        fold_u64(h, first);
        fold_u64(h, second);
    }
};

static u64 splitmix(u64 &s) {
    s += 0x9E3779B97F4A7C15ULL;
    u64 z = s;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

// Inputs, byte for byte the Landin program's.

static const char *levels[4] = {"INFO", "WARN", "ERROR", "DEBUG"};
static const char *methods[4] = {"GET", "POST", "PUT", "GET"};
static const unsigned statuses[8] = {200, 200, 200, 404, 500, 302, 200, 301};
static const char *words[16] = {"alpha", "beta", "gamma", "delta", "cache", "miss",
                                "hit", "request", "timeout", "retry", "socket",
                                "closed", "open", "read", "write", "error"};

static std::string make_log(size_t size) {
    std::string s;
    u64 st = 0x10c;
    char line[256];
    while (s.size() < size) {
        u64 r = splitmix(st), w = splitmix(st);
        int n = snprintf(line, sizeof line,
                         "%llu.%llu.%llu.%llu - user%llu [%s] %s /%s/%s status=%u"
                         " bytes=%llu msg: %s %s\n",
                         (unsigned long long)(r & 0xff), (unsigned long long)((r >> 8) & 0xff),
                         (unsigned long long)((r >> 16) & 0xff),
                         (unsigned long long)((r >> 24) & 0xff),
                         (unsigned long long)((r >> 32) % 1000), levels[(r >> 42) & 3],
                         methods[(r >> 44) & 3], words[w & 15], words[(w >> 4) & 15],
                         statuses[(r >> 46) & 7], (unsigned long long)((r >> 49) % 100000),
                         words[(w >> 8) & 15], words[(w >> 12) & 15]);
        s.append(line, n);
    }
    return s;
}

static std::string make_dna(size_t size) {
    static const char bases[4] = {'a', 'c', 'g', 't'};
    std::string s;
    u64 st = 0xd7a;
    while (s.size() < size) {
        u64 r = splitmix(st);
        for (int i = 0; i < 32 && s.size() < size; i++) s += bases[(r >> (2 * i)) & 3];
    }
    return s;
}

static void append_utf8(std::string &s, uint32_t c) {
    if (c < 0x80) {
        s += (char)c;
    } else if (c < 0x800) {
        s += (char)(0xc0 | (c >> 6));
        s += (char)(0x80 | (c & 0x3f));
    } else if (c < 0x10000) {
        s += (char)(0xe0 | (c >> 12));
        s += (char)(0x80 | ((c >> 6) & 0x3f));
        s += (char)(0x80 | (c & 0x3f));
    } else {
        s += (char)(0xf0 | (c >> 18));
        s += (char)(0x80 | ((c >> 12) & 0x3f));
        s += (char)(0x80 | ((c >> 6) & 0x3f));
        s += (char)(0x80 | (c & 0x3f));
    }
}

static const uint32_t latin[18] = {0xe9, 0xe8, 0xea, 0xeb, 0xe0, 0xe2, 0xe4, 0xe7, 0xf1,
                                   0xf6, 0xfc, 0xdf, 0xe5, 0xf8, 0xc5, 0xc9, 0xdc, 0xd6};
static const uint32_t marks[5] = {0x301, 0x300, 0x308, 0x323, 0x302};
static const uint32_t special[7] = {0x130, 0x131, 0xfb01, 0x1e9e, 0x149, 0xdf, 0x1f80};

static std::string make_unicode(size_t size) {
    std::string s;
    u64 st = 0xc0de;
    while (s.size() < size) {
        u64 r = splitmix(st);
        u64 kind = r & 7, count = 2 + ((r >> 3) & 7);
        for (u64 i = 0; i < count; i++) {
            u64 b = (r >> (6 + 6 * i)) & 63;
            uint32_t c = 0x61 + b % 26, mark = 0;
            if (kind == 1 && i == 0) c = 0x41 + b % 26;
            else if (kind == 2 && (b & 1) == 0) c = latin[b % 18];
            else if (kind == 3) mark = marks[b % 5];
            else if (kind == 4) c = 0x3b1 + b % 25;
            else if (kind == 5) c = 0x410 + b;
            else if (kind == 6) c = 0xac00 + b * 97;
            else if (kind == 7 && (b & 1) == 0) c = special[(b >> 1) % 7];
            append_utf8(s, c);
            if (mark) {
                append_utf8(s, mark);
                if (b >= 48) append_utf8(s, 0x323);
            }
        }
        u64 sep = (r >> 60) & 3;
        if (sep == 2) s += ',';
        else if (sep == 3) s += '.';
        s += ' ';
    }
    return s;
}
static const char *en_words[64] = {
    "the", "of", "and", "to", "a", "in", "that", "was", "he", "his", "it",
    "with", "is", "for", "as", "had", "you", "not", "be", "her", "on", "at",
    "by", "which", "have", "or", "from", "this", "said", "upon", "there",
    "my", "The", "He", "It", "London", "Baker", "Street", "room", "door",
    "window", "night", "morning", "letter", "case", "matter", "friend",
    "doctor", "police", "client", "investigation", "extraordinary",
    "circumstances", "remarkable", "singular", "observation", "evening",
    "street", "hand", "eyes", "face", "voice", "little", "nothing"};
static const char *en_names[8] = {
    "Sherlock Holmes", "John Watson", "Irene Adler", "Inspector Lestrade",
    "Professor Moriarty", "SHERLOCK HOLMES", "sherlock holmes", "Mrs Hudson"};
static const char *ru_words[32] = {
    "и", "в", "не", "он", "на", "я", "что", "тот", "быть", "с", "а",
    "весь", "это", "как", "она", "по", "но", "они", "к", "у", "ты", "из",
    "мы", "за", "вы", "так", "от", "необходимо", "действительно",
    "преступление", "расследование", "обстоятельства"};
static const char *ru_names[8] = {
    "Шерлок Холмс", "Джон Уотсон", "Ирен Адлер", "инспектор Лестрейд",
    "профессор Мориарти", "ШЕРЛОК ХОЛМС", "шерлок холмс", "миссис Хадсон"};

// Prose of at least SIZE bytes, whole groups of four tokens, as the Landin
// program's make_prose writes it.
static std::string make_prose(size_t size, bool russian) {
    std::string s;
    u64 st = russian ? 0x7275 : 0x5e71;
    while (s.size() < size) {
        u64 r = splitmix(st);
        for (int i = 0; i < 4; i++) {
            u64 t = (r >> (16 * i)) & 0xffff;
            if (t < 0x100) s += russian ? ru_names[t & 7] : en_names[t & 7];
            else if (t < 0x1000) s += std::to_string((unsigned long long)t);
            else s += russian ? ru_words[t & 31] : en_words[t & 63];
            if (i < 3) s += ' ';
        }
        u64 ending = r >> 62;
        if (ending == 0) s += ".\n";
        else if (ending == 1) s += ", ";
        else s += ' ';
    }
    return s;
}

static const char *variants[9] = {
    "agggtaaa|tttaccct",         "[cgt]gggtaaa|tttaccc[acg]", "a[act]ggtaaa|tttacc[agt]t",
    "ag[act]gtaaa|tttac[agt]ct", "agg[act]taaa|ttta[agt]cct", "aggg[acg]aaa|ttt[cgt]ccct",
    "agggt[cgt]aa|tt[acg]accct", "agggta[cgt]a|t[acg]taccct", "agggtaa[cgt]|[acg]ttaccct"};
static const char *log_patterns[4] = {"[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+",
                                      "([a-z]+)=([0-9]+)", "(?i)\\[(error|warn)\\]", "[0-9]+"};

// The rebar rows that count, in the operations' order.  Neither engine
// has Rust's (?-u): RE2's \\b, \\w and \\s are always ASCII's, so it spells
// words-ru's \\b\\w+\\b out as the class of letters, marks, digits and
// connectors, whose maximal runs are the same words in this text; PCRE2
// takes Unicode's meanings, PCRE2_UCP, for the Russian rows alone.  Both
// fold case by Unicode's rules in UTF-8.
static const char *rebar_patterns[11] = {
    "Sherlock Holmes", "(?i)Sherlock Holmes", "Шерлок Холмс", "(?i)Шерлок Холмс",
    "Sherlock Holmes|John Watson|Irene Adler|Inspector Lestrade|Professor Moriarty",
    "(?i)Sherlock Holmes|John Watson|Irene Adler|Inspector Lestrade|Professor Moriarty",
    "Шерлок Холмс|Джон Уотсон|Ирен Адлер|инспектор Лестрейд|профессор Мориарти",
    "(?i)Шерлок Холмс|Джон Уотсон|Ирен Адлер|инспектор Лестрейд|профессор Мориарти",
    "\\b[0-9A-Za-z_]+\\b", "\\b\\w+\\b", "\\p{L}{8,13}"};
static const char *re2_words = "[\\p{L}\\p{M}\\p{Nd}\\p{Pc}]+";
static const bool rebar_russian[11] = {false, false, true, true, false, false, true,
                                       true, false, true, true};
static const char *capture_pattern = "([A-Z][a-z]+)\\s+(Holmes|Watson|Adler|Lestrade|Moriarty)";

// The haystack of operation INDEX at SIZE: 1 DNA, 2-5 the log, 6 the
// mixed-script words, 7-18 prose.
static std::string haystack(int index, size_t size) {
    if (index == 1) return make_dna(size);
    if (index < 6) return make_log(size);
    if (index == 6) return make_unicode(size);
    return make_prose(size, index < 18 && rebar_russian[index - 7]);
}

// Operation INDEX's pattern for RE2 (RE2) or PCRE2; regex-variants has
// nine and regex-compile four, which their own routines take.
static const char *pattern(int index, bool re2) {
    if (index < 6) return log_patterns[index - 2];
    if (index == 6) return re2 ? "\\p{Greek}+" : "\\p{sc:Greek}+";
    if (index == 18) return capture_pattern;
    if (re2 && index == 16) return re2_words;
    return rebar_patterns[index - 7];
}

// What a rep of a counting or capture-walking operation computes.
enum walk { counting, capturing, replacing };
static walk walk_of(int index) {
    if (index == 3 || index == 18) return capturing;
    if (index == 5) return replacing;
    return counting;
}

// RE2.

static sums re2_matches(const RE2 &re, const std::string &s) {
    sums found;
    absl::string_view m;
    size_t at = 0;
    while (at <= s.size() && re.Match(s, at, s.size(), RE2::UNANCHORED, &m, 1)) {
        found.count++;
        found.first += (u64)(m.data() - s.data());
        at = m.data() + m.size() - s.data();
        found.second += (u64)at;
    }
    return found;
}

static RE2 *re2_compile(const char *p) {
    RE2 *re = new RE2(p);
    if (!re->ok()) {
        fprintf(stderr, "regex-ref-c: RE2 could not compile %s\n", p);
        exit(1);
    }
    return re;
}

static u64 re2_run(int index, size_t size, size_t reps) {
    u64 h = fnv_basis;
    if (index == 0) {
        for (size_t rep = 0; rep < reps; rep++)
            for (const char *p : log_patterns) {
                RE2 re(p);
                fold_u64(h, re.NumberOfCapturingGroups());
            }
        return h;
    }
    std::string s = haystack(index, size);
    std::vector<RE2 *> res;
    if (index == 1)
        for (const char *p : variants) res.push_back(re2_compile(p));
    else
        res.push_back(re2_compile(pattern(index, true)));
    RE2 &re = *res[0];
    for (size_t rep = 0; rep < reps; rep++) {
        if (index == 1) {
            for (RE2 *each : res) re2_matches(*each, s).fold(h);
        } else if (walk_of(index) == capturing) {
            absl::string_view m[3];
            size_t at = 0;
            sums found;
            while (re.Match(s, at, s.size(), RE2::UNANCHORED, m, 3)) {
                found.count++;
                for (int g = 1; g <= 2; g++) {
                    u64 span = (u64)(m[g].data() - s.data()) * 2 + m[g].size();
                    (g == 1 ? found.first : found.second) += span;
                }
                at = m[0].data() + m[0].size() - s.data();
            }
            found.fold(h);
        } else if (walk_of(index) == replacing) {
            // RE2 replaces in place, so each rep copies the log first.
            std::string copy = s;
            int replaced = RE2::GlobalReplace(&copy, re, "#");
            fold_u64(h, (u64)replaced);
            fold_bytes(h, copy.data(), copy.size());
            // The last rep's whole text, once a run.
            if (rep + 1 == reps) fold_every_byte(h, copy.data(), copy.size());
        } else {
            re2_matches(re, s).fold(h);
        }
    }
    for (RE2 *each : res) delete each;
    return h;
}

// PCRE2, for UTF-8, with Unicode's \\w, \\b and \\s (UCP) or ASCII's, its JIT
// on (JIT) or off; the
// input is checked once, as UTF-8, before the repetitions, which then pass
// PCRE2_NO_UTF_CHECK.

static pcre2_code *pcre_compile(const char *pattern, bool jit, bool ucp = false) {
    int error;
    PCRE2_SIZE offset;
    pcre2_code *re = pcre2_compile((PCRE2_SPTR)pattern, PCRE2_ZERO_TERMINATED,
                                   PCRE2_UTF | (ucp ? PCRE2_UCP : 0), &error, &offset, nullptr);
    if (!re || (jit && pcre2_jit_compile(re, PCRE2_JIT_COMPLETE) != 0)) {
        fprintf(stderr, "regex-ref-c: pcre2 could not compile %s\n", pattern);
        exit(1);
    }
    return re;
}

static void pcre_check_utf(const std::string &s) {
    pcre2_code *re = pcre_compile("x", false);
    pcre2_match_data *md = pcre2_match_data_create_from_pattern(re, nullptr);
    int rc = pcre2_match(re, (PCRE2_SPTR)s.data(), s.size(), 0, 0, md, nullptr);
    if (rc < 0 && rc != PCRE2_ERROR_NOMATCH) {
        fprintf(stderr, "regex-ref-c: input is not UTF-8\n");
        exit(1);
    }
    pcre2_match_data_free(md);
    pcre2_code_free(re);
}

// One search from AT; false when there is no further match.  Any other
// failure, such as the JIT's stack running out, ends the program, so a
// walk never stops early and still sums as if it had finished.
static bool pcre_next(pcre2_code *re, pcre2_match_data *md, const std::string &s,
                      PCRE2_SIZE at) {
    int rc = pcre2_match(re, (PCRE2_SPTR)s.data(), s.size(), at, PCRE2_NO_UTF_CHECK, md,
                         nullptr);
    if (rc == PCRE2_ERROR_NOMATCH) return false;
    if (rc <= 0) {
        fprintf(stderr, "regex-ref-c: pcre2_match failed: %d\n", rc);
        exit(1);
    }
    return true;
}

static sums pcre_matches(pcre2_code *re, pcre2_match_data *md, const std::string &s) {
    sums found;
    PCRE2_SIZE at = 0;
    PCRE2_SIZE *ov = pcre2_get_ovector_pointer(md);
    while (pcre_next(re, md, s, at)) {
        found.count++;
        found.first += ov[0];
        found.second += ov[1];
        at = ov[1];
    }
    return found;
}

static u64 pcre_run(int index, size_t size, size_t reps, bool jit) {
    u64 h = fnv_basis;
    if (index == 0) {
        for (size_t rep = 0; rep < reps; rep++)
            for (const char *p : log_patterns) {
                pcre2_code *re = pcre_compile(p, jit);
                uint32_t groups = 0;
                pcre2_pattern_info(re, PCRE2_INFO_CAPTURECOUNT, &groups);
                fold_u64(h, groups);
                pcre2_code_free(re);
            }
        return h;
    }
    std::string s = haystack(index, size);
    pcre_check_utf(s);
    std::vector<pcre2_code *> res;
    if (index == 1)
        for (const char *p : variants) res.push_back(pcre_compile(p, jit));
    else
        res.push_back(pcre_compile(pattern(index, false), jit,
                                   index >= 7 && index < 18 && rebar_russian[index - 7]));
    pcre2_code *re = res[0];
    pcre2_match_data *md = pcre2_match_data_create(4, nullptr);
    PCRE2_SIZE *ov = pcre2_get_ovector_pointer(md);
    std::string out(s.size(), '\0');
    for (size_t rep = 0; rep < reps; rep++) {
        if (index == 1) {
            for (pcre2_code *each : res) pcre_matches(each, md, s).fold(h);
        } else if (walk_of(index) == capturing) {
            PCRE2_SIZE at = 0;
            sums found;
            while (pcre_next(re, md, s, at)) {
                found.count++;
                found.first += (u64)ov[2] + (u64)ov[3];
                found.second += (u64)ov[4] + (u64)ov[5];
                at = ov[1];
            }
            found.fold(h);
        } else if (walk_of(index) == replacing) {
            // Into a buffer made once, as long as the log: every
            // replacement is shorter than what it replaces.
            PCRE2_SIZE length = out.size();
            int replaced = pcre2_substitute(
                re, (PCRE2_SPTR)s.data(), s.size(), 0,
                PCRE2_SUBSTITUTE_GLOBAL | PCRE2_NO_UTF_CHECK, md, nullptr, (PCRE2_SPTR) "#", 1,
                (PCRE2_UCHAR *)out.data(), &length);
            if (replaced < 0) {
                fprintf(stderr, "regex-ref-c: pcre2_substitute failed\n");
                exit(1);
            }
            fold_u64(h, (u64)replaced);
            fold_bytes(h, out.data(), length);
            // The last rep's whole text, once a run.
            if (rep + 1 == reps) fold_every_byte(h, out.data(), length);
        } else {
            pcre_matches(re, md, s).fold(h);
        }
    }
    pcre2_match_data_free(md);
    for (pcre2_code *each : res) pcre2_code_free(each);
    return h;
}

// The operations in the Landin program's order, each under the three
// engines' names.
static const char *operations[19] = {
    "regex-compile", "regex-variants", "regex-ip", "regex-captures", "regex-level",
    "regex-replace", "regex-script", "rebar-literal-en", "rebar-literal-casei-en",
    "rebar-literal-ru", "rebar-literal-casei-ru", "rebar-alternation-en",
    "rebar-alternation-casei-en", "rebar-alternation-ru", "rebar-alternation-casei-ru",
    "rebar-words-en", "rebar-words-ru", "rebar-letters-ru", "rebar-capture-en"};
static const char *engines[3] = {"@re2", "@pcre2", "@pcre2-jit"};
static const int count = 19 * 3;

static u64 run(int line, bool stated, size_t reps) {
    size_t size = stated ? text_stated : text_small;
    int index = line / 3, engine = line % 3;
    return engine == 0 ? re2_run(index, size, reps) : pcre_run(index, size, reps, engine == 2);
}

int main(int argc, char **argv) {
    int first = 0, last = count;
    size_t reps = 1;
    bool stated = argc > 1;
    if (stated) {
        if (argc != 3) {
            fprintf(stderr, "usage: regex-ref-c [OP|all REPS]\n");
            return 1;
        }
        reps = strtoull(argv[2], nullptr, 10);
        if (strcmp(argv[1], "all") != 0) {
            first = -1;
            for (int i = 0; i < count; i++)
                if (std::string(operations[i / 3]) + engines[i % 3] == argv[1]) first = i;
            if (first < 0) {
                fprintf(stderr, "regex-ref-c: no operation %s\n", argv[1]);
                return 1;
            }
            last = first + 1;
        }
    }
    for (int i = first; i < last; i++)
        printf("%s%s %llu\n", operations[i / 3], engines[i % 3],
               (unsigned long long)run(i, stated, reps));
    return 0;
}
