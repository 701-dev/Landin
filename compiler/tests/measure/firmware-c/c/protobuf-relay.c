/*  Protobuf relay: nanopb reads every field of the message
 *  (c/data/message.h) without a generated descriptor, by its tag and
 *  wire type, and writes it again from the decoded value. */
#include "bench.h"
#include "pb_decode.h"
#include "pb_encode.h"
#include "data/message.h"

static uint8_t relayed[sizeof message];

static int relay(pb_istream_t *in, pb_ostream_t *out)
{
    while (in->bytes_left) {
        pb_wire_type_t wire;
        uint32_t number;
        bool eof;
        if (!pb_decode_tag(in, &wire, &number, &eof) || eof)
            return 0;
        if (!pb_encode_tag(out, wire, number))
            return 0;
        if (wire == PB_WT_VARINT) {
            uint64_t value;
            if (!pb_decode_varint(in, &value) || !pb_encode_varint(out, value))
                return 0;
        } else if (wire == PB_WT_32BIT) {
            uint32_t value;
            if (!pb_decode_fixed32(in, &value) || !pb_encode_fixed32(out, &value))
                return 0;
        } else if (wire == PB_WT_64BIT) {
            uint64_t value;
            if (!pb_decode_fixed64(in, &value) || !pb_encode_fixed64(out, &value))
                return 0;
        } else if (wire == PB_WT_STRING) {
            uint32_t size;
            if (!pb_decode_varint32(in, &size) || size > in->bytes_left)
                return 0;
            const pb_byte_t *payload = (const pb_byte_t *)in->state;
            if (!pb_encode_string(out, payload, size) || !pb_read(in, 0, size))
                return 0;
        } else {
            return 0;
        }
    }
    return 1;
}

int bench(void)
{
    pb_istream_t in = pb_istream_from_buffer(OPAQUE(message), sizeof message);
    pb_ostream_t out = pb_ostream_from_buffer(relayed, sizeof relayed);
    if (!relay(&in, &out) || out.bytes_written != sizeof message)
        return 1;
    bench_digest = fnv(2166136261u, relayed, sizeof relayed);
    return 42;
}
