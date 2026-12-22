// The library's text part, measured: the reference for the operations of
// runtime/measure-library-text, on the same input made by the same
// splitmix64 draws, through libc (memmem, memchr, strtoll, snprintf,
// strtod), ICU (normalization, case mapping, break iteration, UTF-16,
// converters, number formatting), RE2 and PCRE2.  text.json names the
// routine behind each line.  Each regex operation is run by RE2 under its
// own name and by PCRE2, with its JIT, under the name with "@pcre2" after
// it.
//
//   text-ref               every operation once at its small size
//   text-ref OP REPS       OP REPS times at its stated size
//   text-ref all REPS      every operation so, in order
//
// REPS may be 0: the input is made, and anything made once before the
// repetitions, and nothing else runs.

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include <re2/re2.h>

#define PCRE2_CODE_UNIT_WIDTH 8
#include <pcre2.h>

#include <unicode/brkiter.h>
#include <unicode/bytestream.h>
#include <unicode/normalizer2.h>
#include <unicode/ubrk.h>
#include <unicode/ucasemap.h>
#include <unicode/ucnv.h>
#include <unicode/unum.h>
#include <unicode/uscript.h>
#include <unicode/ucpmap.h>
#include <unicode/ustring.h>
#include <unicode/utext.h>

typedef uint64_t u64;

static const size_t text_stated = 1048576, text_small = 8192;
static const size_t numbers_stated = 100000, numbers_small = 500;
static const size_t locale_stated = 20000, locale_small = 200;

static const u64 fnv_basis = 0xcbf29ce484222325ULL, fnv_prime = 0x100000001b3ULL;

static void fold_byte(u64 &h, uint8_t b) { h = (h ^ b) * fnv_prime; }
static void fold_u64(u64 &h, u64 v) {
    for (int i = 0; i < 8; i++) fold_byte(h, (uint8_t)(v >> (8 * i)));
}
// The length and every sixteenth byte, as the Landin program folds them.
static void fold_bytes(u64 &h, const uint8_t *p, size_t n) {
    fold_u64(h, n);
    for (size_t i = 0; i < n; i += 16) fold_byte(h, p[i]);
}
static void fold_bytes(u64 &h, const char *p, size_t n) {
    fold_bytes(h, (const uint8_t *)p, n);
}
static void fold_units(u64 &h, const UChar *p, size_t n) {
    fold_u64(h, n);
    for (size_t i = 0; i < n; i += 16) {
        fold_byte(h, (uint8_t)(p[i] & 0xff));
        fold_byte(h, (uint8_t)(p[i] >> 8));
    }
}

static u64 splitmix(u64 &s) {
    s += 0x9E3779B97F4A7C15ULL;
    u64 z = s;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

static int64_t next_i64(u64 &s) {
    u64 r = splitmix(s);
    u64 magnitude = (splitmix(s) >> (r & 63)) >> 1;
    int64_t v = (int64_t)magnitude;
    return (r & 64) ? -v : v;
}

static double next_f64(u64 &s) {
    u64 r = splitmix(s);
    u64 k = (r & 0x3ff) % 61;
    u64 bits = (993 + k) << 52;
    double scale;
    memcpy(&scale, &bits, 8);
    double v = (double)(r >> 11) * 0x1.0p-53 * scale;
    return (r & 0x400) ? 0.0 - v : v;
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

static std::string make_1252(size_t size) {
    std::string s;
    u64 st = 0x1252;
    while (s.size() < size) {
        u64 r = splitmix(st);
        for (int i = 0; i < 8; i++) {
            u64 b = (r >> (8 * i)) & 0xff;
            if (b < 0x80) b = 0x20 + b % 95;
            else if (b == 0x81 || b == 0x8d || b == 0x8f || b == 0x90 || b == 0x9d) b = 0xe9;
            s += (char)b;
        }
    }
    return s;
}

static std::string make_shift_jis(size_t size) {
    std::string s;
    u64 st = 0x5715;
    while (s.size() < size) {
        u64 r = splitmix(st);
        for (int i = 0; i < 4; i++) {
            u64 c = (r >> (16 * i)) & 0xffff, kind = c & 3, pick = c >> 2;
            if (kind == 0) s += (char)(0x61 + pick % 26);
            else if (kind == 1) { s += (char)0x82; s += (char)(0x9f + pick % 83); }
            else if (kind == 2) { s += (char)0x83; s += (char)(0x40 + pick % 63); }
            else { s += (char)0x88; s += (char)(0x9f + pick % 94); }
        }
    }
    return s;
}

static void icu_check(UErrorCode e, const char *what) {
    if (U_FAILURE(e)) {
        fprintf(stderr, "text-ref: %s: %s\n", what, u_errorName(e));
        exit(1);
    }
}

// The operations.

static u64 text_find(size_t size, size_t reps) {
    std::string log = make_log(size);
    u64 h = fnv_basis;
    static const char needle[] = "status=500";
    const size_t n = sizeof needle - 1;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 count = 0;
        const char *p = log.data(), *end = p + log.size();
        while (const char *f = (const char *)memmem(p, end - p, needle, n)) {
            count++;
            p = f + n;
        }
        fold_u64(h, count);
    }
    return h;
}

static u64 text_find_byte(size_t size, size_t reps) {
    std::string log = make_log(size);
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 count = 0;
        const char *p = log.data(), *end = p + log.size();
        while (const char *f = (const char *)memchr(p, '\n', end - p)) {
            count++;
            p = f + 1;
        }
        fold_u64(h, count);
    }
    return h;
}

static u64 text_split(size_t size, size_t reps) {
    std::string log = make_log(size);
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 count = 0, total = 0;
        const char *p = log.data(), *end = p + log.size();
        for (;;) {
            const char *f = (const char *)memchr(p, ' ', end - p);
            const char *stop = f ? f : end;
            count++;
            total += stop - p;
            if (!f) break;
            p = f + 1;
        }
        fold_u64(h, count);
        fold_u64(h, total);
    }
    return h;
}

static u64 text_replace(size_t size, size_t reps) {
    std::string log = make_log(size);
    u64 h = fnv_basis;
    std::vector<char> out(log.size() + 16);
    static const char sought[] = "status=", with[] = "code=";
    const size_t ns = sizeof sought - 1, nw = sizeof with - 1;
    for (size_t rep = 0; rep < reps; rep++) {
        char *o = out.data();
        const char *p = log.data(), *end = p + log.size();
        while (const char *f = (const char *)memmem(p, end - p, sought, ns)) {
            memcpy(o, p, f - p);
            o += f - p;
            memcpy(o, with, nw);
            o += nw;
            p = f + ns;
        }
        memcpy(o, p, end - p);
        o += end - p;
        fold_bytes(h, out.data(), o - out.data());
    }
    return h;
}

static u64 text_parse_i64(size_t count, size_t reps) {
    std::string numbers;
    u64 st = 0x1640;
    char buf[32];
    for (size_t i = 0; i < count; i++) {
        int n = snprintf(buf, sizeof buf, "%lld\n", (long long)next_i64(st));
        numbers.append(buf, n);
    }
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 sum = 0;
        const char *p = numbers.c_str();
        for (size_t i = 0; i < count; i++) {
            char *end;
            sum += (u64)strtoll(p, &end, 10);
            p = end + 1;
        }
        fold_u64(h, sum);
    }
    return h;
}

static u64 text_format_i64(size_t count, size_t reps) {
    std::vector<long long> values(count);
    u64 st = 0x1641;
    for (auto &v : values) v = next_i64(st);
    std::vector<char> out(count * 21 + 32);
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        char *o = out.data();
        for (long long v : values) o += snprintf(o, 22, "%lld\n", v);
        fold_bytes(h, out.data(), o - out.data());
    }
    return h;
}

static u64 text_parse_f64(size_t count, size_t reps) {
    std::string numbers;
    u64 st = 0xf64;
    char buf[48];
    for (size_t i = 0; i < count; i++) {
        double v = next_f64(st);
        // "%.16e" as the Landin program's append_f64_exponent(v, 16)
        // writes it: no "+" and no leading zeros in the exponent.
        snprintf(buf, sizeof buf, "%.16e", v);
        char *e = strchr(buf, 'e');
        int exponent = atoi(e + 1);
        snprintf(e + 1, buf + sizeof buf - e - 1, "%d", exponent);
        numbers += buf;
        numbers += '\n';
    }
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 sum = 0;
        const char *p = numbers.c_str();
        for (size_t i = 0; i < count; i++) {
            char *end;
            double v = strtod(p, &end);
            u64 bits;
            memcpy(&bits, &v, 8);
            sum += bits;
            p = end + 1;
        }
        fold_u64(h, sum);
    }
    return h;
}

static u64 text_format_f64(size_t count, size_t reps) {
    std::vector<double> values(count);
    u64 st = 0xf64;
    for (auto &v : values) v = next_f64(st);
    std::vector<char> out(count * 26 + 32);
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        char *o = out.data();
        for (double v : values) o += snprintf(o, 27, "%.17g\n", v);
        fold_bytes(h, out.data(), o - out.data());
    }
    return h;
}

// 0 NFC, 1 NFD, 2 lowercase, 3 case folding.
static u64 unicode_written(size_t size, size_t reps, int which) {
    std::string source = make_unicode(size);
    std::vector<char> out(4 * source.size());
    UErrorCode e = U_ZERO_ERROR;
    const icu::Normalizer2 *nfc = icu::Normalizer2::getNFCInstance(e);
    const icu::Normalizer2 *nfd = icu::Normalizer2::getNFDInstance(e);
    icu_check(e, "normalizer");
    UCaseMap *map = ucasemap_open("", U_FOLD_CASE_DEFAULT, &e);
    icu_check(e, "ucasemap_open");
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        int32_t n = 0;
        e = U_ZERO_ERROR;
        if (which <= 1) {
            icu::CheckedArrayByteSink sink(out.data(), (int32_t)out.size());
            (which == 0 ? nfc : nfd)
                ->normalizeUTF8(0, icu::StringPiece(source.data(), (int32_t)source.size()),
                                sink, nullptr, e);
            n = sink.NumberOfBytesWritten();
        } else if (which == 2) {
            n = ucasemap_utf8ToLower(map, out.data(), (int32_t)out.size(), source.data(),
                                     (int32_t)source.size(), &e);
        } else {
            n = ucasemap_utf8FoldCase(map, out.data(), (int32_t)out.size(), source.data(),
                                      (int32_t)source.size(), &e);
        }
        icu_check(e, "unicode");
        fold_bytes(h, out.data(), n);
    }
    ucasemap_close(map);
    return h;
}

static u64 unicode_segments(size_t size, size_t reps, bool by_words) {
    std::string source = make_unicode(size);
    UErrorCode e = U_ZERO_ERROR;
    UBreakIterator *it = ubrk_open(by_words ? UBRK_WORD : UBRK_CHARACTER, "", nullptr, 0, &e);
    icu_check(e, "ubrk_open");
    UText *ut = utext_openUTF8(nullptr, source.data(), (int64_t)source.size(), &e);
    icu_check(e, "utext_openUTF8");
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        ubrk_setUText(it, ut, &e);
        icu_check(e, "ubrk_setUText");
        u64 count = 0;
        while (ubrk_next(it) != UBRK_DONE) count++;
        fold_u64(h, count);
    }
    utext_close(ut);
    ubrk_close(it);
    return h;
}

static u64 encoding_utf16(size_t size, size_t reps, bool back) {
    std::string source = make_unicode(size);
    std::vector<UChar> wide(source.size());
    UErrorCode e = U_ZERO_ERROR;
    int32_t units = 0;
    u_strFromUTF8(wide.data(), (int32_t)wide.size(), &units, source.data(),
                  (int32_t)source.size(), &e);
    icu_check(e, "u_strFromUTF8");
    std::vector<char> out(source.size() + 4);
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        if (back) {
            int32_t n = 0;
            u_strToUTF8(out.data(), (int32_t)out.size(), &n, wide.data(), units, &e);
            icu_check(e, "u_strToUTF8");
            fold_bytes(h, out.data(), n);
        } else {
            int32_t n = 0;
            u_strFromUTF8(wide.data(), (int32_t)wide.size(), &n, source.data(),
                          (int32_t)source.size(), &e);
            icu_check(e, "u_strFromUTF8");
            fold_units(h, wide.data(), n);
        }
    }
    return h;
}

static u64 encoding_decode(size_t size, size_t reps, bool japanese) {
    std::string source = japanese ? make_shift_jis(size) : make_1252(size);
    UErrorCode e = U_ZERO_ERROR;
    UConverter *cnv = ucnv_open(japanese ? "Shift_JIS" : "windows-1252", &e);
    icu_check(e, "ucnv_open");
    ucnv_setToUCallBack(cnv, UCNV_TO_U_CALLBACK_STOP, nullptr, nullptr, nullptr, &e);
    std::vector<char> out(3 * source.size() + 4);
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        ucnv_resetToUnicode(cnv);
        int32_t n = ucnv_toAlgorithmic(UCNV_UTF8, cnv, out.data(), (int32_t)out.size(),
                                       source.data(), (int32_t)source.size(), &e);
        icu_check(e, "ucnv_toAlgorithmic");
        fold_bytes(h, out.data(), n);
    }
    ucnv_close(cnv);
    return h;
}

static const char *variants[9] = {
    "agggtaaa|tttaccct",         "[cgt]gggtaaa|tttaccc[acg]", "a[act]ggtaaa|tttacc[agt]t",
    "ag[act]gtaaa|tttac[agt]ct", "agg[act]taaa|ttta[agt]cct", "aggg[acg]aaa|ttt[cgt]ccct",
    "agggt[cgt]aa|tt[acg]accct", "agggta[cgt]a|t[acg]taccct", "agggtaa[cgt]|[acg]ttaccct"};
static const char *log_patterns[4] = {"[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+",
                                      "([a-z]+)=([0-9]+)", "(?i)\\[(error|warn)\\]", "[0-9]+"};

// RE2.

static u64 re2_count(const RE2 &re, const std::string &s) {
    u64 count = 0;
    absl::string_view m;
    size_t at = 0;
    while (at <= s.size() && re.Match(s, at, s.size(), RE2::UNANCHORED, &m, 1)) {
        count++;
        at = m.data() + m.size() - s.data();
    }
    return count;
}

static u64 re2_compile(size_t reps) {
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++)
        for (const char *p : log_patterns) {
            RE2 re(p);
            fold_u64(h, re.NumberOfCapturingGroups());
        }
    return h;
}

static u64 re2_variants(size_t size, size_t reps) {
    std::string dna = make_dna(size);
    std::vector<RE2 *> res;
    for (const char *p : variants) res.push_back(new RE2(p));
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 total = 0;
        for (RE2 *re : res) total += re2_count(*re, dna);
        fold_u64(h, total);
    }
    for (RE2 *re : res) delete re;
    return h;
}

static u64 re2_log(size_t size, size_t reps, int which) {
    std::string log = make_log(size);
    RE2 re(log_patterns[which]);
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        if (which == 1) {
            absl::string_view m[3];
            size_t at = 0;
            u64 sum = 0;
            while (re.Match(log, at, log.size(), RE2::UNANCHORED, m, 3)) {
                sum += (u64)(m[1].data() - log.data()) + (u64)(m[2].data() + m[2].size() - log.data());
                at = m[0].data() + m[0].size() - log.data();
            }
            fold_u64(h, sum);
        } else if (which == 3) {
            std::string copy = log;
            int replaced = RE2::GlobalReplace(&copy, re, "#");
            fold_u64(h, (u64)replaced);
            fold_bytes(h, copy.data(), copy.size());
        } else {
            fold_u64(h, re2_count(re, log));
        }
    }
    return h;
}

// PCRE2, compiled for UTF-8 with its JIT; the input is checked once, as
// UTF-8, before the repetitions, which then pass PCRE2_NO_UTF_CHECK.

static pcre2_code *pcre_compile(const char *pattern) {
    int error;
    PCRE2_SIZE offset;
    pcre2_code *re = pcre2_compile((PCRE2_SPTR)pattern, PCRE2_ZERO_TERMINATED, PCRE2_UTF,
                                   &error, &offset, nullptr);
    if (!re || pcre2_jit_compile(re, PCRE2_JIT_COMPLETE) != 0) {
        fprintf(stderr, "text-ref: pcre2 could not compile %s\n", pattern);
        exit(1);
    }
    return re;
}

static void pcre_check_utf(const std::string &s) {
    pcre2_code *re = pcre_compile("x");
    pcre2_match_data *md = pcre2_match_data_create_from_pattern(re, nullptr);
    int rc = pcre2_match(re, (PCRE2_SPTR)s.data(), s.size(), 0, 0, md, nullptr);
    if (rc < 0 && rc != PCRE2_ERROR_NOMATCH) {
        fprintf(stderr, "text-ref: input is not UTF-8\n");
        exit(1);
    }
    pcre2_match_data_free(md);
    pcre2_code_free(re);
}

static u64 pcre_count(pcre2_code *re, pcre2_match_data *md, const std::string &s) {
    u64 count = 0;
    PCRE2_SIZE at = 0;
    PCRE2_SIZE *ov = pcre2_get_ovector_pointer(md);
    while (pcre2_match(re, (PCRE2_SPTR)s.data(), s.size(), at, PCRE2_NO_UTF_CHECK, md,
                       nullptr) > 0) {
        count++;
        at = ov[1];
    }
    return count;
}

static u64 pcre_compile_op(size_t reps) {
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++)
        for (const char *p : log_patterns) {
            pcre2_code *re = pcre_compile(p);
            uint32_t groups = 0;
            pcre2_pattern_info(re, PCRE2_INFO_CAPTURECOUNT, &groups);
            fold_u64(h, groups);
            pcre2_code_free(re);
        }
    return h;
}

static u64 pcre_variants(size_t size, size_t reps) {
    std::string dna = make_dna(size);
    pcre_check_utf(dna);
    std::vector<pcre2_code *> res;
    for (const char *p : variants) res.push_back(pcre_compile(p));
    pcre2_match_data *md = pcre2_match_data_create(4, nullptr);
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 total = 0;
        for (pcre2_code *re : res) total += pcre_count(re, md, dna);
        fold_u64(h, total);
    }
    pcre2_match_data_free(md);
    for (pcre2_code *re : res) pcre2_code_free(re);
    return h;
}

static u64 pcre_log(size_t size, size_t reps, int which) {
    std::string log = make_log(size);
    pcre_check_utf(log);
    pcre2_code *re = pcre_compile(log_patterns[which]);
    pcre2_match_data *md = pcre2_match_data_create_from_pattern(re, nullptr);
    PCRE2_SIZE *ov = pcre2_get_ovector_pointer(md);
    std::vector<char> out(log.size() + 16);
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        if (which == 1) {
            PCRE2_SIZE at = 0;
            u64 sum = 0;
            while (pcre2_match(re, (PCRE2_SPTR)log.data(), log.size(), at, PCRE2_NO_UTF_CHECK,
                               md, nullptr) > 0) {
                sum += (u64)ov[2] + (u64)ov[5];
                at = ov[1];
            }
            fold_u64(h, sum);
        } else if (which == 3) {
            PCRE2_SIZE length = out.size();
            int replaced = pcre2_substitute(
                re, (PCRE2_SPTR)log.data(), log.size(), 0,
                PCRE2_SUBSTITUTE_GLOBAL | PCRE2_NO_UTF_CHECK, md, nullptr, (PCRE2_SPTR) "#", 1,
                (PCRE2_UCHAR *)out.data(), &length);
            if (replaced < 0) {
                fprintf(stderr, "text-ref: pcre2_substitute failed\n");
                exit(1);
            }
            fold_u64(h, (u64)replaced);
            fold_bytes(h, out.data(), length);
        } else {
            fold_u64(h, pcre_count(re, md, log));
        }
    }
    pcre2_match_data_free(md);
    pcre2_code_free(re);
    return h;
}

static u64 regex_script(size_t size, size_t reps, bool pcre) {
    std::string source = make_unicode(size);
    u64 h = fnv_basis;
    if (pcre) {
        pcre_check_utf(source);
        // PCRE2 defaults a bare script name to Script_Extensions.
        pcre2_code *re = pcre_compile("\\p{sc:Greek}+");
        pcre2_match_data *md = pcre2_match_data_create_from_pattern(re, nullptr);
        for (size_t rep = 0; rep < reps; rep++) fold_u64(h, pcre_count(re, md, source));
        pcre2_match_data_free(md);
        pcre2_code_free(re);
    } else {
        RE2 re("\\p{Greek}+");
        if (!re.ok()) exit(1);
        for (size_t rep = 0; rep < reps; rep++) fold_u64(h, re2_count(re, source));
    }
    return h;
}

static u64 unicode_script_lookup(size_t count, size_t reps) {
    std::vector<UChar32> scalars(count);
    u64 state = 0x5c71, h = fnv_basis;
    for (auto &scalar : scalars) scalar = splitmix(state) % 0x3000;
    UErrorCode e = U_ZERO_ERROR;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 hits = 0;
        for (auto scalar : scalars) hits += uscript_getScript(scalar, &e) == USCRIPT_GREEK;
        icu_check(e, "uscript_getScript");
        fold_u64(h, hits);
    }
    return h;
}

static u64 unicode_script_runs(UChar32 limit, size_t reps) {
    UErrorCode e = U_ZERO_ERROR;
    const UCPMap *map = u_getIntPropertyMap(UCHAR_SCRIPT, &e);
    icu_check(e, "u_getIntPropertyMap");
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 hits = 0;
        UChar32 first = 0;
        while (first < limit) {
            uint32_t script;
            UChar32 last = ucpmap_getRange(map, first, UCPMAP_RANGE_NORMAL, 0,
                                            nullptr, nullptr, &script);
            UChar32 stop = last < limit ? last + 1 : limit;
            if (script == USCRIPT_GREEK) hits += stop - first;
            first = stop;
        }
        fold_u64(h, hits);
    }
    return h;
}

static u64 locale_numbers(size_t count, size_t reps, bool decimals) {
    std::vector<int64_t> integers;
    std::vector<double> floats;
    u64 st = 0x10ca1e;
    for (size_t i = 0; i < count; i++) {
        if (decimals) floats.push_back(next_f64(st));
        else integers.push_back(next_i64(st));
    }
    UErrorCode e = U_ZERO_ERROR;
    UNumberFormat *fmt = unum_open(UNUM_DECIMAL, nullptr, 0, "de", nullptr, &e);
    icu_check(e, "unum_open");
    if (decimals) {
        // Three places exactly, as the Landin program pins them.
        unum_setAttribute(fmt, UNUM_MIN_FRACTION_DIGITS, 3);
        unum_setAttribute(fmt, UNUM_MAX_FRACTION_DIGITS, 3);
    }
    std::vector<char> out(count * 48 + 32);
    UChar buf[64];
    u64 h = fnv_basis;
    for (size_t rep = 0; rep < reps; rep++) {
        char *o = out.data();
        for (size_t i = 0; i < count; i++) {
            int32_t n = decimals ? unum_formatDouble(fmt, floats[i], buf, 64, nullptr, &e)
                                 : unum_formatInt64(fmt, integers[i], buf, 64, nullptr, &e);
            // German writes these numbers in ASCII; u_austrncpy would
            // look the default converter up, so narrow them directly.
            for (int32_t j = 0; j < n; j++) *o++ = (char)buf[j];
            *o++ = '\n';
        }
        icu_check(e, "unum_format");
        fold_bytes(h, out.data(), o - out.data());
    }
    unum_close(fmt);
    return h;
}


// The Landin program's operations in its order, each regex one followed
// by its PCRE2 line.
static const char *names[] = {
    "text-find",
    "text-find-byte",
    "text-split",
    "text-replace",
    "text-parse-i64",
    "text-format-i64",
    "text-parse-f64",
    "text-format-f64",
    "unicode-nfc",
    "unicode-nfd",
    "unicode-lower",
    "unicode-fold",
    "unicode-graphemes",
    "unicode-words",
    "encoding-utf16-from-utf8",
    "encoding-utf16-to-utf8",
    "encoding-decode-windows-1252",
    "encoding-decode-shift-jis",
    "regex-compile",
    "regex-compile@pcre2",
    "regex-variants",
    "regex-variants@pcre2",
    "regex-ip",
    "regex-ip@pcre2",
    "regex-captures",
    "regex-captures@pcre2",
    "regex-level",
    "regex-level@pcre2",
    "regex-replace",
    "regex-replace@pcre2",
    "locale-integer-de",
    "locale-decimal-de",
    "regex-script",
    "regex-script@pcre2",
    "unicode-script-lookup",
    "unicode-script-runs",
};
static const int operations = sizeof names / sizeof names[0];

static u64 run(int index, bool stated, size_t reps) {
    size_t size = stated ? text_stated : text_small;
    size_t count = stated ? numbers_stated : numbers_small;
    size_t places = stated ? locale_stated : locale_small;
    switch (index) {
    case 0: return text_find(size, reps);
    case 1: return text_find_byte(size, reps);
    case 2: return text_split(size, reps);
    case 3: return text_replace(size, reps);
    case 4: return text_parse_i64(count, reps);
    case 5: return text_format_i64(count, reps);
    case 6: return text_parse_f64(count, reps);
    case 7: return text_format_f64(count, reps);
    case 8: return unicode_written(size, reps, 0);
    case 9: return unicode_written(size, reps, 1);
    case 10: return unicode_written(size, reps, 2);
    case 11: return unicode_written(size, reps, 3);
    case 12: return unicode_segments(size, reps, false);
    case 13: return unicode_segments(size, reps, true);
    case 14: return encoding_utf16(size, reps, false);
    case 15: return encoding_utf16(size, reps, true);
    case 16: return encoding_decode(size, reps, false);
    case 17: return encoding_decode(size, reps, true);
    case 18: return re2_compile(reps);
    case 19: return pcre_compile_op(reps);
    case 20: return re2_variants(size, reps);
    case 21: return pcre_variants(size, reps);
    case 22: return re2_log(size, reps, 0);
    case 23: return pcre_log(size, reps, 0);
    case 24: return re2_log(size, reps, 1);
    case 25: return pcre_log(size, reps, 1);
    case 26: return re2_log(size, reps, 2);
    case 27: return pcre_log(size, reps, 2);
    case 28: return re2_log(size, reps, 3);
    case 29: return pcre_log(size, reps, 3);
    case 30: return locale_numbers(places, reps, false);
    case 31: return locale_numbers(places, reps, true);
    case 32: return regex_script(size, reps, false);
    case 33: return regex_script(size, reps, true);
    case 34: return unicode_script_lookup(count, reps);
    default: return unicode_script_runs(stated ? 0x3000 : 0x400, reps);
    }
}

int main(int argc, char **argv) {
    int first = 0, last = operations;
    size_t reps = 1;
    bool stated = argc > 1;
    if (stated) {
        if (argc != 3) {
            fprintf(stderr, "usage: text-ref [OP|all REPS]\n");
            return 1;
        }
        reps = strtoull(argv[2], nullptr, 10);
        if (strcmp(argv[1], "all") != 0) {
            first = -1;
            for (int i = 0; i < operations; i++)
                if (strcmp(argv[1], names[i]) == 0) first = i;
            if (first < 0) {
                fprintf(stderr, "text-ref: no operation %s\n", argv[1]);
                return 1;
            }
            last = first + 1;
        }
    }
    for (int i = first; i < last; i++)
        printf("%s %llu\n", names[i], (unsigned long long)run(i, stated, reps));
    return 0;
}
