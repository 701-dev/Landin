/* OpenSSL reference for the hosted X.509 and TLS operations. */
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <openssl/err.h>
#include <openssl/pem.h>
#include <openssl/ssl.h>
#include <openssl/x509v3.h>

#include "identity.h"
#include "connection.h"

static void *allocate(size_t n, const char *file, int line) {
    (void)file; (void)line;
    return new_block(n);
}
static void *resize(void *p, size_t n, const char *file, int line) {
    (void)file; (void)line;
    return resize_block(p, n);
}
static void discard(void *p, const char *file, int line) {
    (void)file; (void)line;
    free_block(p);
}

static void check(int success, const char *what) {
    if (!success) {
        fprintf(stderr, "OpenSSL reference: %s\n", what);
        ERR_print_errors_fp(stderr);
        exit(1);
    }
}

static X509 *decode(const unsigned char *der, size_t size) {
    const unsigned char *at = der;
    X509 *cert = d2i_X509(NULL, &at, (long)size);
    check(cert && at == der + size, "read DER certificate");
    return cert;
}

static void peer_policy(X509_VERIFY_PARAM *params) {
    X509_VERIFY_PARAM_set_time(params, ISSUED);
    check(X509_VERIFY_PARAM_set1_host(params, "localhost", 0), "set peer name");
    check(X509_VERIFY_PARAM_set_purpose(params, X509_PURPOSE_SSL_SERVER), "set server purpose");
}

static uint64_t chain(uint64_t reps) {
    for (uint64_t i = 0; i < reps; ++i) {
        X509 *anchor = decode(root, sizeof root), *cert = decode(leaf, sizeof leaf);
        X509_STORE *store = X509_STORE_new();
        X509_STORE_CTX *ctx = X509_STORE_CTX_new();
        check(store && ctx && X509_STORE_add_cert(store, anchor) &&
              X509_STORE_CTX_init(ctx, store, cert, NULL), "initialize chain verifier");
        peer_policy(X509_STORE_CTX_get0_param(ctx));
        check(X509_verify_cert(ctx) == 1, "verify server chain");
        X509_STORE_CTX_free(ctx);
        X509_STORE_free(store);
        X509_free(cert);
        X509_free(anchor);
    }
    return reps;
}

static uint64_t parse(uint64_t reps, int malformed) {
    for (uint64_t i = 0; i < reps; ++i) {
        if (malformed) {
            const unsigned char *at = leaf;
            X509 *cert = d2i_X509(NULL, &at, sizeof leaf - 1);
            check(cert == NULL, "truncated DER accepted");
            ERR_clear_error();
        } else {
            X509_free(decode(leaf, sizeof leaf));
        }
    }
    return reps;
}

static uint64_t trust(uint64_t reps) {
    X509 *anchor = decode(root, sizeof root);
    BIO *pem = BIO_new(BIO_s_mem());
    check(pem && PEM_write_bio_X509(pem, anchor), "make PEM bundle");
    char *bytes;
    long size = BIO_get_mem_data(pem, &bytes);
    BIO *input = BIO_new_mem_buf(bytes, (int)size);
    check(input != NULL, "open PEM bundle");
    X509 *stored = PEM_read_bio_X509(input, NULL, NULL, NULL);
    X509_STORE *store = X509_STORE_new();
    X509_STORE_CTX *ctx = X509_STORE_CTX_new();
    check(stored && store && ctx && X509_STORE_add_cert(store, stored) &&
          X509_STORE_CTX_init(ctx, store, NULL, NULL), "load trust store");
    for (uint64_t i = 0; i < reps; ++i) {
        X509_OBJECT *match = X509_OBJECT_new();
        check(match && X509_STORE_CTX_get_by_subject(ctx, X509_LU_X509,
              X509_get_subject_name(anchor), match) == 1 &&
              X509_cmp(X509_OBJECT_get0_X509(match), anchor) == 0, "find anchor in store");
        X509_OBJECT_free(match);
    }
    X509_STORE_CTX_free(ctx);
    X509_STORE_free(store);
    X509_free(stored);
    BIO_free(input);
    BIO_free(pem);
    X509_free(anchor);
    return reps;
}

struct connection {
    SSL *client;
    SSL *server;
};

static void advance(SSL *ssl) {
    int result = SSL_do_handshake(ssl);
    if (result != 1) {
        int error = SSL_get_error(ssl, result);
        check(error == SSL_ERROR_WANT_READ || error == SSL_ERROR_WANT_WRITE,
              "advance TLS handshake");
    }
}

static struct connection connect_pair(SSL_CTX *client, SSL_CTX *server) {
    struct connection conn = {SSL_new(client), SSL_new(server)};
    BIO *a, *b;
    check(conn.client && conn.server && BIO_new_bio_pair(&a, 65536, &b, 65536),
          "allocate in-memory TLS peers");
    SSL_set_bio(conn.client, a, a);
    SSL_set_bio(conn.server, b, b);
    SSL_set_connect_state(conn.client);
    SSL_set_accept_state(conn.server);
    for (int flight = 0; flight < 16; ++flight) {
        if (!SSL_is_init_finished(conn.client)) advance(conn.client);
        if (!SSL_is_init_finished(conn.server)) advance(conn.server);
        if (SSL_is_init_finished(conn.client) && SSL_is_init_finished(conn.server)) {
            check(SSL_get_verify_result(conn.client) == X509_V_OK, "verify TLS peer");
            return conn;
        }
    }
    check(0, "TLS peers did not finish their handshake");
    return conn;
}

static void release_pair(struct connection conn) {
    SSL_free(conn.client);
    SSL_free(conn.server);
}

static SSL_CTX *context(const SSL_METHOD *method, const char *suite) {
    SSL_CTX *ctx = SSL_CTX_new(method);
    check(ctx && SSL_CTX_set_min_proto_version(ctx, TLS1_3_VERSION) &&
          SSL_CTX_set_max_proto_version(ctx, TLS1_3_VERSION) &&
          SSL_CTX_set_ciphersuites(ctx, suite) &&
          SSL_CTX_set1_groups_list(ctx, "X25519"), "set TLS suite and group");
    return ctx;
}

static uint64_t tls(uint64_t reps, int handshake, size_t record_size, int aes) {
    const char *suite = aes ? "TLS_AES_128_GCM_SHA256" : "TLS_CHACHA20_POLY1305_SHA256";
    SSL_CTX *client = context(TLS_client_method(), suite);
    SSL_CTX *server = context(TLS_server_method(), suite);
    X509 *anchor = decode(root, sizeof root), *cert = decode(leaf, sizeof leaf);
    const unsigned char *at = key_der;
    EVP_PKEY *key = d2i_AutoPrivateKey(NULL, &at, sizeof key_der);
    check(key && SSL_CTX_use_PrivateKey(server, key) &&
          SSL_CTX_use_certificate(server, cert) && SSL_CTX_check_private_key(server),
          "load server identity");
    check(SSL_CTX_set_num_tickets(server, 0), "disable tickets");
    check(X509_STORE_add_cert(SSL_CTX_get_cert_store(client), anchor), "trust root");
    SSL_CTX_set_verify(client, SSL_VERIFY_PEER, NULL);
    peer_policy(SSL_CTX_get0_param(client));
    uint64_t result = 0;
    if (handshake == 2) {
        release_pair(connect_pair(client, server));
        size_t before = live_bytes;
        struct connection conn = connect_pair(client, server);
        check(live_bytes > before, "live peer storage");
        result = live_bytes - before;
        release_pair(conn);
    } else if (handshake) {
        for (uint64_t i = 0; i < reps; ++i) {
            release_pair(connect_pair(client, server));
            ++result;
        }
    } else {
        struct connection conn = connect_pair(client, server);
        unsigned char sent[16384], received[16384];
        for (size_t j = 0; j < record_size; ++j) sent[j] = (unsigned char)j;
        for (uint64_t i = 0; i < reps; ++i) {
            size_t nw, nr;
            check(SSL_write_ex(conn.client, sent, record_size, &nw) && nw == record_size,
                  "write TLS record");
            check(SSL_read_ex(conn.server, received, record_size, &nr) && nr == record_size,
                  "read TLS record");
            check(memcmp(sent, received, nr) == 0, "TLS record differs");
            for (size_t j = 0; j < nr; ++j) result += received[j];
        }
        release_pair(conn);
    }
    EVP_PKEY_free(key);
    X509_free(anchor);
    X509_free(cert);
    SSL_CTX_free(client);
    SSL_CTX_free(server);
    return result;
}

int main(int argc, char **argv) {
    if (argc != 3 || argv[2][0] < '0' || argv[2][0] > '9') {
        fprintf(stderr, "usage: openssl-reference OP REPS\n");
        return 2;
    }
    char *end;
    errno = 0;
    uint64_t reps = strtoull(argv[2], &end, 10);
    if (errno || *end) return 2;
    char op[32];
    size_t n = strcspn(argv[1], "@");
    if (n >= sizeof op) return 2;
    memcpy(op, argv[1], n);
    op[n] = '\0';
    uint64_t result;
    if (!strcmp(op, "tls-memory")) {
        check(CRYPTO_set_mem_functions(allocate, resize, discard), "memory hooks");
        result = tls(0, 2, 0, 0);
    }
    else if (!strcmp(op, "x509-chain")) result = chain(reps);
    else if (!strcmp(op, "x509-parse")) result = parse(reps, 0);
    else if (!strcmp(op, "x509-malformed")) result = parse(reps, 1);
    else if (!strcmp(op, "x509-trust")) result = trust(reps);
    else if (!strcmp(op, "tls-handshake")) result = tls(reps, 1, 0, 0);
    else if (!strcmp(op, "tls-chacha")) result = tls(reps, 0, 16384, 0);
    else if (!strcmp(op, "tls-aes")) result = tls(reps, 0, 16384, 1);
    else if (!strcmp(op, "tls-small")) result = tls(reps, 0, 64, 0);
    else return 2;
    printf("%s %" PRIu64 "\n", argv[1], result);
    return 0;
}
