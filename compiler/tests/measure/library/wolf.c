#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wolfssl/options.h>
#include <wolfssl/ssl.h>
#include <wolfssl/error-ssl.h>
#include <wolfssl/wolfcrypt/asn.h>
#include <wolfssl/wolfcrypt/asn_public.h>

#include "identity.h"
#include "connection.h"

static void check(int ok, const char *what)
{
    if (!ok) {
        fprintf(stderr, "wolfSSL benchmark failed at %s\n", what);
        exit(1);
    }
}

static time_t clock_for_fixture(time_t *out)
{
    if (out) *out = ISSUED;
    return ISSUED;
}

/* Each peer consumes the other's output before more than one flight builds up. */
struct queue {
    unsigned char data[32768];
    size_t read, written;
};

static int put(WOLFSSL *ssl, char *buf, int size, void *ctx)
{
    (void)ssl;
    struct queue *q = ctx;
    if ((size_t)size > sizeof(q->data) - q->written) return WOLFSSL_CBIO_ERR_GENERAL;
    memcpy(q->data + q->written, buf, size);
    q->written += size;
    return size;
}

static int get(WOLFSSL *ssl, char *buf, int size, void *ctx)
{
    (void)ssl;
    struct queue *q = ctx;
    size_t available = q->written - q->read;
    if (!available) return WOLFSSL_CBIO_ERR_WANT_READ;
    if ((size_t)size > available) size = (int)available;
    memcpy(buf, q->data + q->read, size);
    q->read += size;
    if (q->read == q->written) q->read = q->written = 0;
    return size;
}

struct peers {
    WOLFSSL *client, *server;
    struct queue to_server, to_client;
};

static int advance(WOLFSSL *peer, int result)
{
    if (result == WOLFSSL_SUCCESS) return 1;
    int err = wolfSSL_get_error(peer, result);
    if (err == WOLFSSL_ERROR_WANT_READ) return 0;
    fprintf(stderr, "wolfSSL handshake error %d\n", err);
    exit(1);
}

static void handshake(struct peers *p, WOLFSSL_CTX *client, WOLFSSL_CTX *server)
{
    p->client = wolfSSL_new(client);
    p->server = wolfSSL_new(server);
    check(p->client && p->server, "create peers");
    p->to_server.read = p->to_server.written = 0;
    p->to_client.read = p->to_client.written = 0;
    wolfSSL_SetIOReadCtx(p->client, &p->to_client);
    wolfSSL_SetIOWriteCtx(p->client, &p->to_server);
    wolfSSL_SetIOReadCtx(p->server, &p->to_server);
    wolfSSL_SetIOWriteCtx(p->server, &p->to_client);
    check(wolfSSL_check_domain_name(p->client, "localhost") == WOLFSSL_SUCCESS, "hostname");
    int c = 0, s = 0;
    for (int i = 0; i < 16 && !(c && s); i++) {
        if (!c) c = advance(p->client, wolfSSL_connect(p->client));
        if (!s) s = advance(p->server, wolfSSL_accept(p->server));
    }
    check(c && s, "complete handshake");
}

static void finish(struct peers *p)
{
    wolfSSL_free(p->client);
    wolfSSL_free(p->server);
}

static uint64_t tls(int op, uint64_t reps)
{
    WOLFSSL_CTX *client = wolfSSL_CTX_new(wolfTLSv1_3_client_method());
    WOLFSSL_CTX *server = wolfSSL_CTX_new(wolfTLSv1_3_server_method());
    check(client && server, "contexts");
    WOLFSSL_CTX *contexts[] = {client, server};
    const char *cipher = op == 6 ? "TLS13-AES128-GCM-SHA256" : "TLS13-CHACHA20-POLY1305-SHA256";
    for (int i = 0; i < 2; i++) {
        check(wolfSSL_CTX_set_cipher_list(contexts[i], cipher) == WOLFSSL_SUCCESS, "suite");
        check(wolfSSL_CTX_set1_groups_list(contexts[i], "X25519") == WOLFSSL_SUCCESS, "group");
        wolfSSL_CTX_SetIORecv(contexts[i], get);
        wolfSSL_CTX_SetIOSend(contexts[i], put);
    }
    check(wolfSSL_CTX_no_ticket_TLSv13(server) == 0, "no tickets");
    check(wolfSSL_CTX_use_certificate_buffer(server, leaf, sizeof(leaf),
          WOLFSSL_FILETYPE_ASN1) == WOLFSSL_SUCCESS, "certificate");
    check(wolfSSL_CTX_use_PrivateKey_buffer(server, key_der, sizeof(key_der),
          WOLFSSL_FILETYPE_ASN1) == WOLFSSL_SUCCESS, "key");
    check(wolfSSL_CTX_load_verify_buffer(client, root, sizeof(root),
          WOLFSSL_FILETYPE_ASN1) == WOLFSSL_SUCCESS, "trust anchor");
    wolfSSL_CTX_set_verify(client, WOLFSSL_VERIFY_PEER, NULL);
    struct peers p;
    uint64_t result = 0;
    if (op == 8) {
        handshake(&p, client, server);
        finish(&p);
        size_t before = live_bytes;
        handshake(&p, client, server);
        check(live_bytes > before, "live peer storage");
        result = live_bytes - before;
        finish(&p);
    } else if (op == 4) {
        for (uint64_t rep = 0; rep < reps; ++rep) {
            handshake(&p, client, server);
            result++;
            finish(&p);
        }
    } else {
        unsigned char sent[16384], received[16384];
        int n = op == 7 ? 64 : 16384;
        for (int i = 0; i < n; ++i) sent[i] = (unsigned char)i;
        handshake(&p, client, server);
        for (uint64_t rep = 0; rep < reps; ++rep) {
            check(wolfSSL_write(p.client, sent, n) == n, "write");
            check(wolfSSL_read(p.server, received, n) == n, "read");
            check(!memcmp(sent, received, n), "record contents");
            for (int i = 0; i < n; ++i) result += received[i];
        }
        finish(&p);
    }
    wolfSSL_CTX_free(client);
    wolfSSL_CTX_free(server);
    return result;
}

static uint64_t x509(int op, uint64_t reps)
{
    WOLFSSL_CERT_MANAGER *manager = NULL;
    unsigned char pem[1024];
    int pem_size = 0;
    if (op == 0) {
        manager = wolfSSL_CertManagerNew();
        check(manager != NULL, "certificate manager");
        check(wolfSSL_CertManagerLoadCABuffer(manager, root, sizeof(root),
              WOLFSSL_FILETYPE_ASN1) == WOLFSSL_SUCCESS, "root");
    } else if (op == 3) {
        pem_size = wc_DerToPem(root, sizeof(root), pem, sizeof(pem), CERT_TYPE);
        check(pem_size > 0, "root PEM");
    }
    for (uint64_t i = 0; i < reps; ++i) {
        if (op == 0) {
            check(wolfSSL_CertManagerVerifyBuffer(manager, leaf, sizeof(leaf),
                  WOLFSSL_FILETYPE_ASN1) == WOLFSSL_SUCCESS, "verify certificate");
        } else if (op == 3) {
            unsigned char der[sizeof(root)];
            int size = wc_CertPemToDer(pem, pem_size, der, sizeof(der), CERT_TYPE);
            check(size == (int)sizeof(root) && !memcmp(der, root, sizeof(root)), "root identity");
        } else {
            DecodedCert cert;
            wc_InitDecodedCert(&cert, leaf, (word32)sizeof(leaf) - (op == 2), NULL);
            int rc = wc_ParseCert(&cert, CERT_TYPE, NO_VERIFY, NULL);
            wc_FreeDecodedCert(&cert);
            check((rc == 0) == (op == 1), "leaf parse result");
        }
    }
    if (manager) wolfSSL_CertManagerFree(manager);
    return reps;
}

int main(int argc, char **argv)
{
    const char *ops[] = {"x509-chain", "x509-parse", "x509-malformed", "x509-trust",
                         "tls-handshake", "tls-chacha", "tls-aes", "tls-small", "tls-memory"};
    if (argc != 3 || argv[2][0] < '0' || argv[2][0] > '9') return 1;
    char *end;
    errno = 0;
    uint64_t reps = strtoull(argv[2], &end, 10);
    if (errno || *end) return 1;
    size_t len = strcspn(argv[1], "@");
    for (int i = 0; i < 9; ++i) {
        if (strlen(ops[i]) != len || strncmp(ops[i], argv[1], len)) continue;
        if (i == 8)
            check(wolfSSL_SetAllocators(new_block, free_block, resize_block) == 0, "memory hooks");
        check(wolfSSL_Init() == WOLFSSL_SUCCESS, "initialize");
        check(wc_SetTimeCb(clock_for_fixture) == 0, "validation time");
        uint64_t result = i < 4 ? x509(i, reps) : tls(i, reps);
        printf("%s %" PRIu64 "\n", argv[1], result);
        wolfSSL_Cleanup();
        return 0;
    }
    return 1;
}
