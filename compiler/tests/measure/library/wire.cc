/* Reference program for the wire part of the library (D6917).
 *
 * Compares against nixpkgs' C and C++ libraries: yyjson (JSON), libcbor
 * (CBOR), msgpack-c (MessagePack), handwritten C++ RFC 4180 loop (CSV), toml++
 * (TOML), Expat and pugixml (XML), libsodium (base64 and hex), uriparser
 * (URL), and cctz (RFC 3339 date text).
 */

#include <algorithm>
#include <zlib.h>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <sstream>
#include <string>
#include <vector>

#include <cbor.h>
#include <cctz/time_zone.h>
#include <expat.h>
#include <msgpack.h>
#include <pugixml.hpp>
#include <sodium.h>
#include <toml++/toml.hpp>
#include <uriparser/Uri.h>
#include <yyjson.h>

static constexpr uint64_t FNV_OFFSET = UINT64_C(0xcbf29ce484222325);
static constexpr uint64_t FNV_PRIME  = UINT64_C(0x100000001b3);

static uint64_t mix(uint64_t &state) {
    state += UINT64_C(0x9e3779b97f4a7c15);
    uint64_t z = state;
    z = (z ^ (z >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)) * UINT64_C(0x94d049bb133111eb);
    return z ^ (z >> 31);
}

static inline void fold_u64(uint64_t &hash, uint64_t word) {
    for (unsigned k = 0; k < 8; k++) {
        hash = (hash ^ ((word >> (8 * k)) & 0xff)) * FNV_PRIME;
    }
}

static inline void fold_bytes(uint64_t &hash, const uint8_t *data, size_t len) {
    for (size_t i = 0; i < len; i++) {
        hash = (hash ^ data[i]) * FNV_PRIME;
    }
}

static inline void fold_str(uint64_t &hash, const char *s, size_t len) {
    fold_bytes(hash, reinterpret_cast<const uint8_t *>(s), len);
}

static inline void fold_sampled(uint64_t &hash, const uint8_t *data, size_t len) {
    fold_u64(hash, static_cast<uint64_t>(len));
    for (size_t i = 0; i < len; i += 16) {
        hash = (hash ^ data[i]) * FNV_PRIME;
    }
}

static void fill_bytes(uint64_t &state, uint8_t *out, size_t len) {
    size_t i = 0;
    while (i < len) {
        uint64_t word = mix(state);
        for (size_t k = 0; k < 8 && i < len; k++, i++) {
            out[i] = static_cast<uint8_t>((word >> (k * 8)) & 0xff);
        }
    }
}

struct WireRecord {
    uint64_t id;
    uint64_t name_num;
    int64_t value;
    bool ok;
    int64_t tags[4];
};

static std::vector<WireRecord> make_records(uint64_t seed, size_t count) {
    std::vector<WireRecord> items;
    items.reserve(count);
    uint64_t st = seed;
    for (size_t i = 0; i < count; i++) {
        uint64_t w1 = mix(st);
        uint64_t w2 = mix(st);
        WireRecord r{};
        r.id = static_cast<uint64_t>(i);
        r.name_num = w1 % 10000;
        r.value = static_cast<int64_t>(w1 % 200000) - 100000;
        r.ok = (w2 & 1) == 0;
        r.tags[0] = static_cast<int64_t>((w2 >> 1) & 1023);
        r.tags[1] = static_cast<int64_t>((w2 >> 11) & 1023);
        r.tags[2] = static_cast<int64_t>((w2 >> 21) & 1023);
        r.tags[3] = static_cast<int64_t>((w2 >> 31) & 1023);
        items.push_back(r);
    }
    return items;
}

static void format_item_name(uint64_t num, char out[10]) {
    out[0] = 'i'; out[1] = 't'; out[2] = 'e'; out[3] = 'm'; out[4] = '-';
    out[5] = static_cast<char>('0' + (num / 1000) % 10);
    out[6] = static_cast<char>('0' + (num / 100) % 10);
    out[7] = static_cast<char>('0' + (num / 10) % 10);
    out[8] = static_cast<char>('0' + (num % 10));
    out[9] = '\0';
}

/* --- JSON (yyjson) ------------------------------------------------------- */

static std::string build_json(const std::vector<WireRecord> &items) {
    yyjson_mut_doc *doc = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val *arr = yyjson_mut_arr(doc);
    yyjson_mut_doc_set_root(doc, arr);
    char nbuf[10];
    for (const auto &r : items) {
        format_item_name(r.name_num, nbuf);
        yyjson_mut_val *obj = yyjson_mut_obj(doc);
        yyjson_mut_obj_add_uint(doc, obj, "id", r.id);
        yyjson_mut_obj_add_strncpy(doc, obj, "name", nbuf, 9);
        yyjson_mut_obj_add_sint(doc, obj, "value", r.value);
        yyjson_mut_obj_add_bool(doc, obj, "ok", r.ok);
        yyjson_mut_val *tags = yyjson_mut_arr(doc);
        for (int k = 0; k < 4; k++) yyjson_mut_arr_add_sint(doc, tags, r.tags[k]);
        yyjson_mut_obj_add_val(doc, obj, "tags", tags);
        yyjson_mut_arr_append(arr, obj);
    }
    size_t len = 0;
    char *s = yyjson_mut_write(doc, 0, &len);
    std::string out(s, len);
    free(s);
    yyjson_mut_doc_free(doc);
    return out;
}

static uint64_t op_json_read(size_t count, size_t reps) {
    auto items = make_records(1, count);
    std::string encoded = build_json(items);
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        yyjson_doc *doc = yyjson_read(encoded.data(), encoded.size(), 0);
        yyjson_val *root = yyjson_doc_get_root(doc);
        size_t idx, max;
        yyjson_val *obj;
        yyjson_arr_foreach(root, idx, max, obj) {
            size_t kidx, kmax;
            yyjson_val *key, *val;
            yyjson_obj_foreach(obj, kidx, kmax, key, val) {
                const char *ks = yyjson_get_str(key);
                if (std::strcmp(ks, "id") == 0) {
                    fold_u64(hash, yyjson_get_uint(val));
                } else if (std::strcmp(ks, "name") == 0) {
                    fold_str(hash, yyjson_get_str(val), yyjson_get_len(val));
                } else if (std::strcmp(ks, "value") == 0) {
                    fold_u64(hash, static_cast<uint64_t>(yyjson_get_sint(val)));
                } else if (std::strcmp(ks, "ok") == 0) {
                    fold_u64(hash, yyjson_get_bool(val) ? 1 : 0);
                } else if (std::strcmp(ks, "tags") == 0) {
                    size_t ti, tm;
                    yyjson_val *tv;
                    yyjson_arr_foreach(val, ti, tm, tv) {
                        fold_u64(hash, static_cast<uint64_t>(yyjson_get_sint(tv)));
                    }
                }
            }
        }
        yyjson_doc_free(doc);
    }
    return hash;
}

static uint64_t op_json_write(size_t count, size_t reps) {
    auto items = make_records(2, count);
    uint64_t hash = FNV_OFFSET;
    char nbuf[10];
    for (size_t rep = 0; rep < reps; rep++) {
        yyjson_mut_doc *doc = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val *arr = yyjson_mut_arr(doc);
        yyjson_mut_doc_set_root(doc, arr);
        for (const auto &r : items) {
            format_item_name(r.name_num, nbuf);
            yyjson_mut_val *obj = yyjson_mut_obj(doc);
            yyjson_mut_obj_add_uint(doc, obj, "id", r.id);
            yyjson_mut_obj_add_strncpy(doc, obj, "name", nbuf, 9);
            yyjson_mut_obj_add_sint(doc, obj, "value", r.value);
            yyjson_mut_obj_add_bool(doc, obj, "ok", r.ok);
            yyjson_mut_val *tags = yyjson_mut_arr(doc);
            for (int k = 0; k < 4; k++) yyjson_mut_arr_add_sint(doc, tags, r.tags[k]);
            yyjson_mut_obj_add_val(doc, obj, "tags", tags);
            yyjson_mut_arr_append(arr, obj);
        }
        size_t len = 0;
        char *s = yyjson_mut_write(doc, 0, &len);
        fold_sampled(hash, reinterpret_cast<const uint8_t *>(s), len);
        free(s);
        yyjson_mut_doc_free(doc);
    }
    return hash;
}

/* --- CBOR (libcbor) ------------------------------------------------------ */

static cbor_item_t *cbor_build_int(int64_t v) {
    if (v >= 0) {
        if (v < 256) return cbor_build_uint8(static_cast<uint8_t>(v));
        if (v < 65536) return cbor_build_uint16(static_cast<uint16_t>(v));
        if (v <= UINT32_MAX) return cbor_build_uint32(static_cast<uint32_t>(v));
        return cbor_build_uint64(static_cast<uint64_t>(v));
    }
    uint64_t neg = static_cast<uint64_t>(-(v + 1));
    if (neg < 256) return cbor_build_negint8(static_cast<uint8_t>(neg));
    if (neg < 65536) return cbor_build_negint16(static_cast<uint16_t>(neg));
    if (neg <= UINT32_MAX) return cbor_build_negint32(static_cast<uint32_t>(neg));
    return cbor_build_negint64(neg);
}

static cbor_item_t *cbor_build_uint_min(uint64_t v) {
    if (v < 256) return cbor_build_uint8(static_cast<uint8_t>(v));
    if (v < 65536) return cbor_build_uint16(static_cast<uint16_t>(v));
    if (v <= UINT32_MAX) return cbor_build_uint32(static_cast<uint32_t>(v));
    return cbor_build_uint64(v);
}

static std::vector<uint8_t> build_cbor(const std::vector<WireRecord> &items) {
    cbor_item_t *arr = cbor_new_definite_array(items.size());
    char nbuf[10];
    for (const auto &r : items) {
        format_item_name(r.name_num, nbuf);
        cbor_item_t *m = cbor_new_definite_map(5);
        cbor_map_add(m, {cbor_move(cbor_build_string("id")),
                         cbor_move(cbor_build_uint_min(r.id))});
        cbor_map_add(m, {cbor_move(cbor_build_string("name")),
                         cbor_move(cbor_build_stringn(nbuf, 9))});
        cbor_map_add(m, {cbor_move(cbor_build_string("value")),
                         cbor_move(cbor_build_int(r.value))});
        cbor_map_add(m, {cbor_move(cbor_build_string("ok")),
                         cbor_move(cbor_build_bool(r.ok))});
        cbor_item_t *tags = cbor_new_definite_array(4);
        for (int k = 0; k < 4; k++) {
            cbor_array_push(tags, cbor_move(cbor_build_int(r.tags[k])));
        }
        cbor_map_add(m, {cbor_move(cbor_build_string("tags")), cbor_move(tags)});
        cbor_array_push(arr, cbor_move(m));
    }
    std::vector<uint8_t> buf(items.size() * 96 + 64);
    size_t len = cbor_serialize(arr, buf.data(), buf.size());
    buf.resize(len);
    cbor_decref(&arr);
    return buf;
}

static int64_t cbor_read_signed(const cbor_item_t *item) {
    if (cbor_isa_uint(item)) return static_cast<int64_t>(cbor_get_int(item));
    return -static_cast<int64_t>(cbor_get_int(item)) - 1;
}

static uint64_t op_cbor_read(size_t count, size_t reps) {
    auto items = make_records(3, count);
    auto encoded = build_cbor(items);
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        cbor_load_result res{};
        cbor_item_t *root = cbor_load(encoded.data(), encoded.size(), &res);
        size_t n = cbor_array_size(root);
        cbor_item_t **elems = cbor_array_handle(root);
        for (size_t i = 0; i < n; i++) {
            cbor_pair *pairs = cbor_map_handle(elems[i]);
            size_t m = cbor_map_size(elems[i]);
            for (size_t j = 0; j < m; j++) {
                const char *ks = reinterpret_cast<const char *>(cbor_string_handle(pairs[j].key));
                size_t kl = cbor_string_length(pairs[j].key);
                cbor_item_t *v = pairs[j].value;
                if (kl == 2 && std::memcmp(ks, "id", 2) == 0) {
                    fold_u64(hash, cbor_get_int(v));
                } else if (kl == 4 && std::memcmp(ks, "name", 4) == 0) {
                    fold_bytes(hash, cbor_string_handle(v), cbor_string_length(v));
                } else if (kl == 5 && std::memcmp(ks, "value", 5) == 0) {
                    fold_u64(hash, static_cast<uint64_t>(cbor_read_signed(v)));
                } else if (kl == 2 && std::memcmp(ks, "ok", 2) == 0) {
                    fold_u64(hash, cbor_get_bool(v) ? 1 : 0);
                } else if (kl == 4 && std::memcmp(ks, "tags", 4) == 0) {
                    size_t tn = cbor_array_size(v);
                    cbor_item_t **te = cbor_array_handle(v);
                    for (size_t k = 0; k < tn; k++) {
                        fold_u64(hash, static_cast<uint64_t>(cbor_read_signed(te[k])));
                    }
                }
            }
        }
        cbor_decref(&root);
    }
    return hash;
}

static uint64_t op_cbor_write(size_t count, size_t reps) {
    auto items = make_records(4, count);
    std::vector<uint8_t> buf(count * 96 + 64);
    uint64_t hash = FNV_OFFSET;
    char nbuf[10];
    for (size_t rep = 0; rep < reps; rep++) {
        cbor_item_t *arr = cbor_new_definite_array(items.size());
        for (const auto &r : items) {
            format_item_name(r.name_num, nbuf);
            cbor_item_t *m = cbor_new_definite_map(5);
            cbor_map_add(m, {cbor_move(cbor_build_string("id")),
                             cbor_move(cbor_build_uint_min(r.id))});
            cbor_map_add(m, {cbor_move(cbor_build_string("name")),
                             cbor_move(cbor_build_stringn(nbuf, 9))});
            cbor_map_add(m, {cbor_move(cbor_build_string("value")),
                             cbor_move(cbor_build_int(r.value))});
            cbor_map_add(m, {cbor_move(cbor_build_string("ok")),
                             cbor_move(cbor_build_bool(r.ok))});
            cbor_item_t *tags = cbor_new_definite_array(4);
            for (int k = 0; k < 4; k++) {
                cbor_array_push(tags, cbor_move(cbor_build_int(r.tags[k])));
            }
            cbor_map_add(m, {cbor_move(cbor_build_string("tags")), cbor_move(tags)});
            cbor_array_push(arr, cbor_move(m));
        }
        size_t len = cbor_serialize(arr, buf.data(), buf.size());
        fold_sampled(hash, buf.data(), len);
        cbor_decref(&arr);
    }
    return hash;
}

/* --- MessagePack (msgpack-c) --------------------------------------------- */

static void pack_records_mp(msgpack_packer *pk, const std::vector<WireRecord> &items) {
    msgpack_pack_array(pk, items.size());
    char nbuf[10];
    for (const auto &r : items) {
        format_item_name(r.name_num, nbuf);
        msgpack_pack_map(pk, 5);
        msgpack_pack_str_with_body(pk, "id", 2);
        msgpack_pack_uint64(pk, r.id);
        msgpack_pack_str_with_body(pk, "name", 4);
        msgpack_pack_str_with_body(pk, nbuf, 9);
        msgpack_pack_str_with_body(pk, "value", 5);
        msgpack_pack_int64(pk, r.value);
        msgpack_pack_str_with_body(pk, "ok", 2);
        if (r.ok) msgpack_pack_true(pk); else msgpack_pack_false(pk);
        msgpack_pack_str_with_body(pk, "tags", 4);
        msgpack_pack_array(pk, 4);
        for (int k = 0; k < 4; k++) msgpack_pack_int64(pk, r.tags[k]);
    }
}

static uint64_t op_msgpack_read(size_t count, size_t reps) {
    auto items = make_records(5, count);
    msgpack_sbuffer sbuf;
    msgpack_sbuffer_init(&sbuf);
    msgpack_packer pk;
    msgpack_packer_init(&pk, &sbuf, msgpack_sbuffer_write);
    pack_records_mp(&pk, items);

    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        msgpack_unpacked res;
        msgpack_unpacked_init(&res);
        size_t off = 0;
        if (msgpack_unpack_next(&res, sbuf.data, sbuf.size, &off) == MSGPACK_UNPACK_SUCCESS) {
            const msgpack_object_array &arr = res.data.via.array;
            for (uint32_t i = 0; i < arr.size; i++) {
                const msgpack_object_map &m = arr.ptr[i].via.map;
                for (uint32_t j = 0; j < m.size; j++) {
                    const msgpack_object_str &ks = m.ptr[j].key.via.str;
                    const msgpack_object &v = m.ptr[j].val;
                    if (ks.size == 2 && std::memcmp(ks.ptr, "id", 2) == 0) {
                        fold_u64(hash, v.via.u64);
                    } else if (ks.size == 4 && std::memcmp(ks.ptr, "name", 4) == 0) {
                        fold_str(hash, v.via.str.ptr, v.via.str.size);
                    } else if (ks.size == 5 && std::memcmp(ks.ptr, "value", 5) == 0) {
                        int64_t iv = (v.type == MSGPACK_OBJECT_NEGATIVE_INTEGER)
                                     ? v.via.i64 : static_cast<int64_t>(v.via.u64);
                        fold_u64(hash, static_cast<uint64_t>(iv));
                    } else if (ks.size == 2 && std::memcmp(ks.ptr, "ok", 2) == 0) {
                        fold_u64(hash, v.via.boolean ? 1 : 0);
                    } else if (ks.size == 4 && std::memcmp(ks.ptr, "tags", 4) == 0) {
                        for (uint32_t k = 0; k < v.via.array.size; k++) {
                            const msgpack_object &tv = v.via.array.ptr[k];
                            int64_t iv = (tv.type == MSGPACK_OBJECT_NEGATIVE_INTEGER)
                                         ? tv.via.i64 : static_cast<int64_t>(tv.via.u64);
                            fold_u64(hash, static_cast<uint64_t>(iv));
                        }
                    }
                }
            }
        }
        msgpack_unpacked_destroy(&res);
    }
    msgpack_sbuffer_destroy(&sbuf);
    return hash;
}

static uint64_t op_msgpack_write(size_t count, size_t reps) {
    auto items = make_records(6, count);
    uint64_t hash = FNV_OFFSET;
    msgpack_sbuffer sbuf;
    msgpack_sbuffer_init(&sbuf);
    for (size_t rep = 0; rep < reps; rep++) {
        msgpack_sbuffer_clear(&sbuf);
        msgpack_packer pk;
        msgpack_packer_init(&pk, &sbuf, msgpack_sbuffer_write);
        pack_records_mp(&pk, items);
        fold_sampled(hash, reinterpret_cast<const uint8_t *>(sbuf.data), sbuf.size);
    }
    msgpack_sbuffer_destroy(&sbuf);
    return hash;
}

/* --- CSV (handwritten C++ RFC 4180 streaming loop) ----------------------- */

static void csv_write_field(std::string &out, const char *s, size_t len) {
    bool needs_quote = false;
    for (size_t i = 0; i < len; i++) {
        if (s[i] == ',' || s[i] == '"' || s[i] == '\r' || s[i] == '\n') {
            needs_quote = true;
            break;
        }
    }
    if (!needs_quote) {
        out.append(s, len);
        return;
    }
    out.push_back('"');
    for (size_t i = 0; i < len; i++) {
        if (s[i] == '"') out.push_back('"');
        out.push_back(s[i]);
    }
    out.push_back('"');
}

static void write_csv_rows(std::string &out, uint64_t seed, size_t rows) {
    uint64_t st = seed;
    char f0[32], f1[10], f3[32], f5[32];
    for (size_t i = 0; i < rows; i++) {
        uint64_t w1 = mix(st);
        uint64_t w2 = mix(st);
        int l0 = std::snprintf(f0, sizeof(f0), "%zu", i);
        format_item_name(w1 % 10000, f1);
        int l3 = std::snprintf(f3, sizeof(f3), "%lld",
                               static_cast<long long>(static_cast<int64_t>(w1 % 100000) - 50000));
        int l5 = std::snprintf(f5, sizeof(f5), "%llu",
                               static_cast<unsigned long long>(w2 % 1000000));
        csv_write_field(out, f0, static_cast<size_t>(l0)); out.push_back(',');
        csv_write_field(out, f1, 9); out.push_back(',');
        if ((w2 & 3) == 0) {
            csv_write_field(out, "alpha, \"beta\", gamma", 20);
        } else {
            csv_write_field(out, "plain-note", 10);
        }
        out.push_back(',');
        csv_write_field(out, f3, static_cast<size_t>(l3)); out.push_back(',');
        if ((w2 & 4) == 0) out.append("true", 4); else out.append("false", 5);
        out.push_back(',');
        csv_write_field(out, f5, static_cast<size_t>(l5));
        out.append("\r\n", 2);
    }
}

static uint64_t op_csv_read(size_t rows, size_t reps) {
    std::string encoded;
    encoded.reserve(rows * 80);
    write_csv_rows(encoded, 7, rows);
    std::string field;
    field.reserve(64);
    uint64_t hash = FNV_OFFSET;
    const char *p_end = encoded.data() + encoded.size();
    for (size_t rep = 0; rep < reps; rep++) {
        const char *p = encoded.data();
        while (p < p_end) {
            while (p < p_end) {
                field.clear();
                if (*p == '"') {
                    p++;
                    while (p < p_end) {
                        if (*p == '"') {
                            p++;
                            if (p < p_end && *p == '"') {
                                field.push_back('"');
                                p++;
                            } else {
                                break;
                            }
                        } else {
                            field.push_back(*p++);
                        }
                    }
                } else {
                    const char *start = p;
                    while (p < p_end && *p != ',' && *p != '\r' && *p != '\n') p++;
                    field.assign(start, static_cast<size_t>(p - start));
                }
                fold_u64(hash, field.size());
                fold_str(hash, field.data(), field.size());
                if (p < p_end && *p == ',') {
                    p++;
                } else {
                    if (p < p_end && *p == '\r') p++;
                    if (p < p_end && *p == '\n') p++;
                    break;
                }
            }
        }
    }
    return hash;
}

static uint64_t op_csv_write(size_t rows, size_t reps) {
    std::string out;
    out.reserve(rows * 80);
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        out.clear();
        write_csv_rows(out, 8, rows);
        fold_sampled(hash, reinterpret_cast<const uint8_t *>(out.data()), out.size());
    }
    return hash;
}

/* --- TOML (toml++) ------------------------------------------------------- */

static uint64_t op_toml_read(size_t count, size_t reps) {
    auto items = make_records(9, count);
    std::string src;
    src.reserve(count * 128);
    char nbuf[10], line[256];
    for (size_t i = 0; i < count; i++) {
        const auto &r = items[i];
        format_item_name(r.name_num, nbuf);
        int n = std::snprintf(
            line, sizeof(line),
            "[section_%zu]\nid = %llu\nname = \"%s\"\nvalue = %lld\nok = %s\ntags = [%lld, %lld, %lld, %lld]\n",
            i, static_cast<unsigned long long>(r.id), nbuf,
            static_cast<long long>(r.value), r.ok ? "true" : "false",
            static_cast<long long>(r.tags[0]), static_cast<long long>(r.tags[1]),
            static_cast<long long>(r.tags[2]), static_cast<long long>(r.tags[3]));
        src.append(line, static_cast<size_t>(n));
    }
    uint64_t hash = FNV_OFFSET;
    char sname[32];
    for (size_t rep = 0; rep < reps; rep++) {
        toml::table tbl = toml::parse(src);
        for (size_t i = 0; i < count; i++) {
            std::snprintf(sname, sizeof(sname), "section_%zu", i);
            auto *sec = tbl[sname].as_table();
            fold_u64(hash, static_cast<uint64_t>(sec->get("id")->value_or<int64_t>(0)));
            auto name = sec->get("name")->value_or<std::string_view>("");
            fold_str(hash, name.data(), name.size());
            fold_u64(hash, static_cast<uint64_t>(sec->get("value")->value_or<int64_t>(0)));
            fold_u64(hash, sec->get("ok")->value_or<bool>(false) ? 1 : 0);
        }
    }
    return hash;
}

static void fold_toml_canonical(uint64_t &hash, const std::string &s) {
    for (unsigned char b : s) {
        if (b != ' ' && b != '"' && b != '\'') {
            hash = (hash ^ b) * FNV_PRIME;
        }
    }
}

static uint64_t op_toml_write(size_t count, size_t reps) {
    auto items = make_records(10, count);
    uint64_t hash = FNV_OFFSET;
    char kbuf[8], nbuf[10];
    for (size_t rep = 0; rep < reps; rep++) {
        toml::table tbl;
        for (size_t i = 0; i < count; i++) {
            std::snprintf(kbuf, sizeof(kbuf), "k%04zu", i);
            format_item_name(items[i].name_num, nbuf);
            tbl.insert(kbuf, std::string(nbuf, 9));
        }
        std::ostringstream oss;
        oss << tbl << '\n';
        fold_toml_canonical(hash, oss.str());
    }
    return hash;
}

/* --- XML (Expat + pugixml) ----------------------------------------------- */

static std::string build_xml(const std::vector<WireRecord> &items) {
    std::string out;
    out.reserve(items.size() * 96 + 32);
    out.append("<root>");
    char nbuf[10], chunk[128];
    for (const auto &r : items) {
        format_item_name(r.name_num, nbuf);
        int n = std::snprintf(
            chunk, sizeof(chunk),
            "<item id=\"%llu\" kind=\"%s\"><name>%s</name><value>%lld</value></item>",
            static_cast<unsigned long long>(r.id), r.ok ? "a" : "b", nbuf,
            static_cast<long long>(r.value));
        out.append(chunk, static_cast<size_t>(n));
    }
    out.append("</root>");
    return out;
}

static void XMLCALL expat_start(void *ud, const XML_Char *name, const XML_Char **atts) {
    uint64_t *hash = static_cast<uint64_t *>(ud);
    fold_str(*hash, name, std::strlen(name));
    if (std::strcmp(name, "item") == 0) {
        const char *id_val = "";
        const char *kind_val = "";
        for (int i = 0; atts[i]; i += 2) {
            if (std::strcmp(atts[i], "id") == 0) id_val = atts[i + 1];
            else if (std::strcmp(atts[i], "kind") == 0) kind_val = atts[i + 1];
        }
        fold_str(*hash, id_val, std::strlen(id_val));
        fold_str(*hash, kind_val, std::strlen(kind_val));
    }
}

static void XMLCALL expat_text(void *ud, const XML_Char *s, int len) {
    uint64_t *hash = static_cast<uint64_t *>(ud);
    fold_str(*hash, s, static_cast<size_t>(len));
}

static uint64_t op_xml_read(size_t count, size_t reps) {
    auto items = make_records(11, count);
    std::string src = build_xml(items);
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        XML_Parser p = XML_ParserCreate(nullptr);
        XML_SetUserData(p, &hash);
        XML_SetStartElementHandler(p, expat_start);
        XML_SetCharacterDataHandler(p, expat_text);
        XML_Parse(p, src.data(), static_cast<int>(src.size()), XML_TRUE);
        XML_ParserFree(p);
    }
    return hash;
}

static uint64_t op_xml_dom(size_t count, size_t reps) {
    auto items = make_records(12, count);
    std::string src = build_xml(items);
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        pugi::xml_document doc;
        doc.load_buffer(src.data(), src.size());
        pugi::xml_node root = doc.child("root");
        for (pugi::xml_node child = root.first_child(); child; child = child.next_sibling()) {
            const char *id_v = child.attribute("id").value();
            const char *kind_v = child.attribute("kind").value();
            fold_str(hash, id_v, std::strlen(id_v));
            fold_str(hash, kind_v, std::strlen(kind_v));
            const char *nv = child.child("name").text().get();
            fold_str(hash, nv, std::strlen(nv));
            const char *vv = child.child("value").text().get();
            fold_str(hash, vv, std::strlen(vv));
        }
    }
    return hash;
}

struct StringXmlWriter : pugi::xml_writer {
    std::string out;
    void write(const void *data, size_t size) override {
        out.append(static_cast<const char *>(data), size);
    }
};

static uint64_t op_xml_write(size_t count, size_t reps) {
    auto items = make_records(13, count);
    uint64_t hash = FNV_OFFSET;
    char id_buf[32], val_buf[32], nbuf[10];
    StringXmlWriter writer;
    writer.out.reserve(count * 96 + 32);
    for (size_t rep = 0; rep < reps; rep++) {
        pugi::xml_document doc;
        pugi::xml_node root = doc.append_child("root");
        for (const auto &r : items) {
            std::snprintf(id_buf, sizeof(id_buf), "%llu", static_cast<unsigned long long>(r.id));
            std::snprintf(val_buf, sizeof(val_buf), "%lld", static_cast<long long>(r.value));
            format_item_name(r.name_num, nbuf);
            pugi::xml_node item = root.append_child("item");
            item.append_attribute("id").set_value(id_buf);
            item.append_attribute("kind").set_value(r.ok ? "a" : "b");
            item.append_child("name").text().set(nbuf);
            item.append_child("value").text().set(val_buf);
        }
        writer.out.clear();
        doc.save(writer, "", pugi::format_raw | pugi::format_no_declaration);
        fold_sampled(hash, reinterpret_cast<const uint8_t *>(writer.out.data()), writer.out.size());
    }
    return hash;
}

/* --- Base64 & Hex (libsodium) -------------------------------------------- */

static uint64_t op_base64_encode(size_t size, size_t reps) {
    uint64_t st = 14;
    std::vector<uint8_t> raw(size);
    fill_bytes(st, raw.data(), size);
    size_t max_len = sodium_base64_encoded_len(size, sodium_base64_VARIANT_ORIGINAL);
    std::vector<char> out(max_len);
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        sodium_bin2base64(out.data(), out.size(), raw.data(), size,
                          sodium_base64_VARIANT_ORIGINAL);
        fold_sampled(hash, reinterpret_cast<const uint8_t *>(out.data()), max_len - 1);
    }
    return hash;
}

static uint64_t op_base64_decode(size_t size, size_t reps) {
    uint64_t st = 15;
    std::vector<uint8_t> raw(size);
    fill_bytes(st, raw.data(), size);
    size_t max_len = sodium_base64_encoded_len(size, sodium_base64_VARIANT_ORIGINAL);
    std::vector<char> enc(max_len);
    sodium_bin2base64(enc.data(), enc.size(), raw.data(), size,
                      sodium_base64_VARIANT_ORIGINAL);
    std::vector<uint8_t> out(size + 4);
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        size_t bin_len = 0;
        sodium_base642bin(out.data(), out.size(), enc.data(), max_len - 1,
                          nullptr, &bin_len, nullptr, sodium_base64_VARIANT_ORIGINAL);
        fold_sampled(hash, out.data(), bin_len);
    }
    return hash;
}

static uint64_t op_hex_encode(size_t size, size_t reps) {
    uint64_t st = 16;
    std::vector<uint8_t> raw(size);
    fill_bytes(st, raw.data(), size);
    std::vector<char> out(size * 2 + 1);
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        sodium_bin2hex(out.data(), out.size(), raw.data(), size);
        fold_sampled(hash, reinterpret_cast<const uint8_t *>(out.data()), size * 2);
    }
    return hash;
}

static uint64_t op_hex_decode(size_t size, size_t reps) {
    uint64_t st = 17;
    std::vector<uint8_t> raw(size);
    fill_bytes(st, raw.data(), size);
    std::vector<char> enc(size * 2 + 1);
    sodium_bin2hex(enc.data(), enc.size(), raw.data(), size);
    std::vector<uint8_t> out(size);
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        size_t bin_len = 0;
        sodium_hex2bin(out.data(), out.size(), enc.data(), size * 2,
                       nullptr, &bin_len, nullptr);
        fold_sampled(hash, out.data(), bin_len);
    }
    return hash;
}

/* --- URL (uriparser) ----------------------------------------------------- */

static inline size_t uri_range_len(const UriTextRangeA &r) {
    return (r.first && r.afterLast) ? static_cast<size_t>(r.afterLast - r.first) : 0;
}

static size_t uri_path_len(const UriUriA &u) {
    size_t len = (u.absolutePath || (u.hostText.first && u.pathHead)) ? 1 : 0;
    bool first = true;
    for (const UriPathSegmentA *seg = u.pathHead; seg; seg = seg->next) {
        if (!first) len += 1;
        first = false;
        len += uri_range_len(seg->text);
    }
    return len;
}

static uint64_t op_url_parse(size_t count, size_t reps) {
    uint64_t st = 18;
    std::vector<std::string> urls;
    urls.reserve(count);
    char buf[128];
    for (size_t i = 0; i < count; i++) {
        uint64_t w = mix(st);
        int n = std::snprintf(
            buf, sizeof(buf),
            "https://host%llu.example.com:8080/api/v%llu/items?id=%llu&ok=1#sec%llu",
            static_cast<unsigned long long>(w % 1000),
            static_cast<unsigned long long>((w >> 10) % 100),
            static_cast<unsigned long long>((w >> 20) % 10000),
            static_cast<unsigned long long>((w >> 34) % 100));
        urls.emplace_back(buf, static_cast<size_t>(n));
    }
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        for (const auto &s : urls) {
            UriUriA u{};
            uriParseSingleUriExA(&u, s.data(), s.data() + s.size(), nullptr);
            uint64_t len_sum = uri_range_len(u.scheme)
                             + uri_range_len(u.hostText)
                             + uri_range_len(u.portText)
                             + uri_path_len(u)
                             + uri_range_len(u.query)
                             + uri_range_len(u.fragment);
            fold_u64(hash, len_sum);
            uriFreeUriMembersA(&u);
        }
    }
    return hash;
}

static uint64_t op_url_resolve(size_t count, size_t reps) {
    uint64_t st = 19;
    const char *base_str = "https://example.com/a/b/c/d";
    std::vector<std::string> refs;
    refs.reserve(count);
    char buf[64];
    for (size_t i = 0; i < count; i++) {
        uint64_t w = mix(st);
        uint64_t kind = w & 3;
        unsigned long long n = static_cast<unsigned long long>((w >> 4) % 1000);
        int len = 0;
        if (kind == 0) len = std::snprintf(buf, sizeof(buf), "../x/y%llu?k=1", n);
        else if (kind == 1) len = std::snprintf(buf, sizeof(buf), "./item/%llu/view", n);
        else if (kind == 2) len = std::snprintf(buf, sizeof(buf), "/root/%llu#top", n);
        else len = std::snprintf(buf, sizeof(buf), "../../z/%llu", n);
        refs.emplace_back(buf, static_cast<size_t>(len));
    }
    char out[128];
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        for (const auto &s : refs) {
            UriUriA base_u{}, rel_u{}, res_u{};
            uriParseSingleUriA(&base_u, base_str, nullptr);
            uriParseSingleUriExA(&rel_u, s.data(), s.data() + s.size(), nullptr);
            uriAddBaseUriA(&res_u, &rel_u, &base_u);
            int written = 0;
            uriToStringA(out, &res_u, static_cast<int>(sizeof(out)), &written);
            fold_str(hash, out, static_cast<size_t>(written - 1));
            uriFreeUriMembersA(&res_u);
            uriFreeUriMembersA(&rel_u);
            uriFreeUriMembersA(&base_u);
        }
    }
    return hash;
}

static uint64_t op_url_encode(size_t count, size_t reps) {
    uint64_t st = 20;
    static const char alpha[] = "abcdef0123456789 -._~/+&=:%?#@";
    const size_t alen = sizeof(alpha) - 1;
    std::vector<char> raw(count * 48);
    for (size_t i = 0; i < raw.size(); i++) {
        raw[i] = alpha[mix(st) % alen];
    }
    char out[160];
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        for (size_t i = 0; i < count; i++) {
            const char *first = raw.data() + i * 48;
            char *end = uriEscapeExA(first, first + 48, out, URI_FALSE, URI_FALSE);
            fold_str(hash, out, static_cast<size_t>(end - out));
        }
    }
    return hash;
}

static uint64_t op_url_decode(size_t count, size_t reps) {
    uint64_t st = 21;
    static const char alpha[] = "abcdef0123456789 -._~/+&=:%?#@";
    const size_t alen = sizeof(alpha) - 1;
    std::vector<char> raw(count * 48);
    for (size_t i = 0; i < raw.size(); i++) {
        raw[i] = alpha[mix(st) % alen];
    }
    std::vector<std::string> encs;
    encs.reserve(count);
    char tmp[160];
    for (size_t i = 0; i < count; i++) {
        const char *first = raw.data() + i * 48;
        char *end = uriEscapeExA(first, first + 48, tmp, URI_FALSE, URI_FALSE);
        encs.emplace_back(tmp, static_cast<size_t>(end - tmp));
    }
    char out[160];
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        for (const auto &s : encs) {
            std::memcpy(out, s.data(), s.size());
            out[s.size()] = '\0';
            const char *end = uriUnescapeInPlaceExA(out, URI_FALSE, URI_BR_DONT_TOUCH);
            fold_str(hash, out, static_cast<size_t>(end - out));
        }
    }
    return hash;
}

/* --- Date RFC 3339 (cctz) ------------------------------------------------ */

static const int32_t OFFSET_TABLE[6] = {-28800, -18000, 3600, 7200, 19800, 32400};

static uint64_t op_date_parse(size_t count, size_t reps) {
    uint64_t st = 22;
    std::vector<std::string> texts;
    texts.reserve(count);
    cctz::time_zone tzs[6];
    for (int k = 0; k < 6; k++) tzs[k] = cctz::fixed_time_zone(std::chrono::seconds(OFFSET_TABLE[k]));
    for (size_t i = 0; i < count; i++) {
        uint64_t w = mix(st);
        int64_t secs = static_cast<int64_t>(w % 3000000000ULL);
        int oi = static_cast<int>((w >> 32) % 6);
        auto tp = std::chrono::system_clock::time_point(std::chrono::seconds(secs));
        texts.push_back(cctz::format("%Y-%m-%dT%H:%M:%S%Ez", tp, tzs[oi]));
    }
    cctz::time_zone utc = cctz::utc_time_zone();
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        for (const auto &s : texts) {
            std::chrono::system_clock::time_point tp;
            cctz::parse("%Y-%m-%dT%H:%M:%S%Ez", s, utc, &tp);
            int64_t secs = std::chrono::duration_cast<std::chrono::seconds>(tp.time_since_epoch()).count();
            fold_u64(hash, static_cast<uint64_t>(secs));
        }
    }
    return hash;
}

static uint64_t op_date_format(size_t count, size_t reps) {
    uint64_t st = 23;
    cctz::time_zone tzs[6];
    for (int k = 0; k < 6; k++) tzs[k] = cctz::fixed_time_zone(std::chrono::seconds(OFFSET_TABLE[k]));
    struct Entry {
        std::chrono::system_clock::time_point tp;
        int oi;
    };
    std::vector<Entry> entries;
    entries.reserve(count);
    for (size_t i = 0; i < count; i++) {
        uint64_t w = mix(st);
        int64_t secs = static_cast<int64_t>(w % 3000000000ULL);
        int oi = static_cast<int>((w >> 32) % 6);
        entries.push_back({std::chrono::system_clock::time_point(std::chrono::seconds(secs)), oi});
    }
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        for (const auto &e : entries) {
            std::string s = cctz::format("%Y-%m-%dT%H:%M:%S%Ez", e.tp, tzs[e.oi]);
            fold_str(hash, s.data(), s.size());
        }
    }
    return hash;
}

static const char *levels[4] = {"INFO", "WARN", "ERROR", "DEBUG"};
static const char *methods[4] = {"GET", "POST", "PUT", "GET"};
static const unsigned statuses[8] = {200, 200, 200, 404, 500, 302, 200, 301};
static const char *words[16] = {"alpha", "beta", "gamma", "delta", "cache", "miss",
                                "hit", "request", "timeout", "retry", "socket",
                                "closed", "open", "read", "write", "error"};

static std::string make_log(size_t size) {
    std::string s;
    uint64_t st = 0x10c;
    char line[256];
    while (s.size() < size) {
        uint64_t r = mix(st), w = mix(st);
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

static size_t zlib_pack(const std::string &plain, std::vector<uint8_t> &encoded,
                        int window, int level, int strategy) {
    z_stream z{};
    if (deflateInit2(&z, level, Z_DEFLATED, window, 8, strategy) != Z_OK) std::abort();
    z.next_in = reinterpret_cast<Bytef *>(const_cast<char *>(plain.data()));
    z.avail_in = plain.size();
    z.next_out = encoded.data();
    z.avail_out = encoded.size();
    if (deflate(&z, Z_FINISH) != Z_STREAM_END) std::abort();
    size_t written = z.total_out;
    if (deflateEnd(&z) != Z_OK) std::abort();
    return written;
}

static size_t zlib_unpack(const std::vector<uint8_t> &encoded, size_t n,
                          std::vector<uint8_t> &plain, int window) {
    z_stream z{};
    if (inflateInit2(&z, window) != Z_OK) std::abort();
    z.next_in = const_cast<Bytef *>(encoded.data());
    z.avail_in = n;
    z.next_out = plain.data();
    z.avail_out = plain.size();
    if (inflate(&z, Z_FINISH) != Z_STREAM_END || z.avail_in != 0) std::abort();
    size_t written = z.total_out;
    if (inflateEnd(&z) != Z_OK) std::abort();
    return written;
}

static size_t stored_log(const std::string &plain, std::vector<uint8_t> &encoded) {
    size_t size = 0;
    for (size_t at = 0; at < plain.size();) {
        size_t n = std::min<size_t>(plain.size() - at, 65535);
        encoded[size++] = at + n == plain.size();
        encoded[size++] = n & 255;
        encoded[size++] = n >> 8;
        encoded[size++] = (~n) & 255;
        encoded[size++] = (~n >> 8) & 255;
        std::memcpy(encoded.data() + size, plain.data() + at, n);
        size += n;
        at += n;
    }
    return size;
}

// Canonical decoder input, generated just as in the Landin fixture.
static size_t decoder_input(const std::string &plain, std::vector<uint8_t> &encoded,
                            bool wrapped) {
    size_t pos = 0;
    if (wrapped) {
        const uint8_t header[] = {31, 139, 8, 0, 0, 0, 0, 0, 0, 255};
        std::memcpy(encoded.data(), header, sizeof header);
        pos = sizeof header;
    }
    unsigned bits = 0, pending = 0;
    auto send = [&](unsigned value, unsigned width) {
        bits |= value << pending;
        pending += width;
        while (pending >= 8) {
            encoded.at(pos++) = bits & 255;
            bits >>= 8;
            pending -= 8;
        }
    };
    auto huffman = [&](unsigned value, unsigned width) {
        unsigned reversed = 0;
        for (unsigned i = 0; i < width; ++i) reversed = reversed * 2 + ((value >> i) & 1);
        send(reversed, width);
    };
    send(3, 3);
    size_t recent[256]{};
    for (size_t at = 0; at < plain.size();) {
        auto key = static_cast<uint8_t>(plain[at]);
        size_t prev = recent[key];
        recent[key] = at;
        size_t length = 0, distance = at - prev;
        if (distance > 0 && distance <= 256) {
            while (length < 10 && length < plain.size() - at &&
                   plain[at + length] == plain[prev + length]) ++length;
        }
        if (length >= 3) {
            huffman(1 + length - 3, 7);
            static const unsigned bases[] = {1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193};
            unsigned index = 15;
            while (bases[index] > distance) --index;
            huffman(index, 5);
            send(distance - bases[index], index < 4 ? 0 : index / 2 - 1);
            at += length;
        } else {
            // Generated log lines are ASCII, all literal codes are eight bits.
            huffman(48 + key, 8);
            ++at;
        }
    }
    huffman(0, 7);
    if (pending) encoded.at(pos++) = bits;
    if (wrapped) {
        auto bytes = reinterpret_cast<const Bytef *>(plain.data());
        for (uint32_t value : {uint32_t(crc32(0, bytes, plain.size())), uint32_t(plain.size())})
            for (unsigned shift = 0; shift < 32; shift += 8)
                encoded.at(pos++) = (value >> shift) & 255;
    }
    return pos;
}

static uint64_t op_compression(size_t which, bool small, size_t reps) {
    auto plain = make_log(which == 26 ? 256 : small ? 8192 : 1048576);
    auto bytes = reinterpret_cast<const Bytef *>(plain.data());
    uint64_t hash = FNV_OFFSET;
    if (which >= 27) {
        for (size_t rep = 0; rep < reps; ++rep) {
            auto sum = which == 27 ? crc32(0, bytes, plain.size())
                                   : adler32(1, bytes, plain.size());
            fold_u64(hash, sum);
        }
        return hash;
    }
    int window = which == 26 ? 31 : -15;
    std::vector<uint8_t> encoded(plain.size() * 2 + 64), decoded(plain.size());
    size_t n;
    if (which == 25) n = stored_log(plain, encoded);
    else if (which == 23) n = zlib_pack(plain, encoded, window, 1, Z_FIXED);
    else n = decoder_input(plain, encoded, which == 26);
    for (size_t rep = 0; rep < reps; ++rep) {
        if (which == 23) {
            n = zlib_pack(plain, encoded, window, 1, Z_FIXED);
            fold_u64(hash, plain.size());
        } else {
            auto written = zlib_unpack(encoded, n, decoded, window);
            fold_sampled(hash, decoded.data(), written);
        }
    }
    if (zlib_unpack(encoded, n, decoded, window) != plain.size()
        || std::memcmp(decoded.data(), plain.data(), plain.size()) != 0) std::abort();
    return hash;
}

static const char *NAMES[] = {
    "json-read", "json-write",
    "cbor-read", "cbor-write",
    "msgpack-read", "msgpack-write",
    "csv-read", "csv-write",
    "toml-read", "toml-write",
    "xml-read", "xml-dom", "xml-write",
    "base64-encode", "base64-decode",
    "hex-encode", "hex-decode",
    "url-parse", "url-resolve", "url-encode", "url-decode",
    "date-parse-rfc3339", "date-format-rfc3339",
    "deflate-encode", "deflate-decode", "deflate-stored", "gzip-small", "crc32", "adler32",
};

static uint64_t run_one(size_t which, bool small, size_t reps) {
    size_t recs     = small ? 20 : 2000;
    size_t csv_rows = small ? 50 : 10000;
    size_t toml_n   = small ? 10 : 500;
    size_t blob     = small ? 4096 : 1048576;
    size_t url_p    = small ? 100 : 20000;
    size_t url_n    = small ? 50 : 10000;
    size_t date_n   = small ? 100 : 50000;
    switch (which) {
        case  0: return op_json_read(recs, reps);
        case  1: return op_json_write(recs, reps);
        case  2: return op_cbor_read(recs, reps);
        case  3: return op_cbor_write(recs, reps);
        case  4: return op_msgpack_read(recs, reps);
        case  5: return op_msgpack_write(recs, reps);
        case  6: return op_csv_read(csv_rows, reps);
        case  7: return op_csv_write(csv_rows, reps);
        case  8: return op_toml_read(toml_n, reps);
        case  9: return op_toml_write(toml_n, reps);
        case 10: return op_xml_read(recs, reps);
        case 11: return op_xml_dom(recs, reps);
        case 12: return op_xml_write(recs, reps);
        case 13: return op_base64_encode(blob, reps);
        case 14: return op_base64_decode(blob, reps);
        case 15: return op_hex_encode(blob, reps);
        case 16: return op_hex_decode(blob, reps);
        case 17: return op_url_parse(url_p, reps);
        case 18: return op_url_resolve(url_n, reps);
        case 19: return op_url_encode(url_n, reps);
        case 20: return op_url_decode(url_n, reps);
        case 21: return op_date_parse(date_n, reps);
        case 22: return op_date_format(date_n, reps);
        default: return op_compression(which, small, reps);
    }
}

int main(int argc, char **argv) {
    if (sodium_init() < 0) return 1;
    if (argc == 1) {
        for (size_t i = 0; i < sizeof(NAMES)/sizeof(NAMES[0]); i++) {
            uint64_t h = run_one(i, true, 1);
            std::printf("%s %llu\n", NAMES[i], static_cast<unsigned long long>(h));
        }
        return 0;
    }
    if (argc == 2 && std::strcmp(argv[1], "deflate-size") == 0) {
        auto plain = make_log(1048576);
        std::vector<uint8_t> encoded(plain.size() * 2 + 64);
        std::printf("deflate-size %zu\n", zlib_pack(plain, encoded, -15, 1, Z_FIXED));
        std::printf("deflate-size-default %zu\n",
                    zlib_pack(plain, encoded, -15, Z_DEFAULT_COMPRESSION, Z_DEFAULT_STRATEGY));
        return 0;
    }
    if (argc != 3) {
        std::fprintf(stderr, "usage: wire [OP REPS | all REPS]\n");
        return 1;
    }
    const char *op = argv[1];
    size_t reps = static_cast<size_t>(std::strtoull(argv[2], nullptr, 10));
    if (std::strcmp(op, "all") == 0) {
        for (size_t i = 0; i < sizeof(NAMES)/sizeof(NAMES[0]); i++) {
            uint64_t h = run_one(i, false, reps);
            std::printf("%s %llu\n", NAMES[i], static_cast<unsigned long long>(h));
        }
        return 0;
    }
    for (size_t i = 0; i < sizeof(NAMES)/sizeof(NAMES[0]); i++) {
        if (std::strcmp(op, NAMES[i]) == 0) {
            uint64_t h = run_one(i, false, reps);
            std::printf("%s %llu\n", NAMES[i], static_cast<unsigned long long>(h));
            return 0;
        }
    }
    std::fprintf(stderr, "unknown operation: %s\n", op);
    return 1;
}
