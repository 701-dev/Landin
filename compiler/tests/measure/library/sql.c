#include <inttypes.h>
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void check(int rc, int expected)
{
    if (rc != expected) {
        fprintf(stderr, "SQLite returned %d (%s), expected %d\n",
                rc, sqlite3_errstr(rc), expected);
        exit(1);
    }
}

static sqlite3_stmt *prepare(sqlite3 *db, const char *sql)
{
    sqlite3_stmt *s;
    check(sqlite3_prepare_v2(db, sql, (int)strlen(sql), &s, NULL), SQLITE_OK);
    return s;
}

static void execute(sqlite3 *db, const char *sql)
{
    sqlite3_stmt *s = prepare(db, sql);
    check(sqlite3_step(s), SQLITE_DONE);
    check(sqlite3_finalize(s), SQLITE_OK);
}

static uint64_t read_rows(sqlite3 *db, const char *sql, int point, size_t key)
{
    sqlite3_stmt *s = prepare(db, sql);
    if (point) check(sqlite3_bind_int64(s, 1, (sqlite3_int64)key), SQLITE_OK);
    uint64_t sum = 0;
    int rc;
    while ((rc = sqlite3_step(s)) == SQLITE_ROW)
        sum += (uint64_t)sqlite3_column_int64(s, 0);
    check(rc, SQLITE_DONE);
    check(sqlite3_finalize(s), SQLITE_OK);
    return sum;
}

static uint64_t run(int which, size_t n, size_t reps)
{
    sqlite3 *db;
    check(sqlite3_open(":memory:", &db), SQLITE_OK);
    execute(db, "CREATE TABLE items(k INTEGER PRIMARY KEY,v INTEGER NOT NULL)");
    if (which != 0) {
        sqlite3_stmt *seed = prepare(db, "WITH RECURSIVE seq(k) AS (VALUES(0) UNION ALL SELECT k+1 FROM seq WHERE k+1<?) INSERT INTO items SELECT k,3*k+7 FROM seq");
        check(sqlite3_bind_int64(seed, 1, (sqlite3_int64)n), SQLITE_OK);
        check(sqlite3_step(seed), SQLITE_DONE);
        check(sqlite3_finalize(seed), SQLITE_OK);
    }
    uint64_t sum = 0;
    for (size_t rep = 0; rep < reps; ++rep) {
        if (which == 0) {
            execute(db, "BEGIN");
            for (size_t k = 0; k < n; ++k) {
                sqlite3_stmt *s = prepare(db, "INSERT INTO items VALUES (?,?)");
                check(sqlite3_bind_int64(s, 1, (sqlite3_int64)k), SQLITE_OK);
                check(sqlite3_bind_int64(s, 2, (sqlite3_int64)(3*k+7)), SQLITE_OK);
                check(sqlite3_step(s), SQLITE_DONE);
                check(sqlite3_finalize(s), SQLITE_OK);
            }
            sum += read_rows(db, "SELECT sum(v) FROM items", 0, 0);
            execute(db, "ROLLBACK");
        } else if (which == 1) {
            for (size_t i = 0; i < n; ++i)
                sum += read_rows(db, "SELECT v FROM items WHERE k=?", 1,
                                 (4051*i+17) % n);
        } else {
            sum += read_rows(db, "SELECT v FROM items", 0, 0);
        }
    }
    check(sqlite3_close(db), SQLITE_OK);
    return sum;
}

int main(int argc, char **argv)
{
    const char *names[] = {"sqlite-insert", "sqlite-point-select", "sqlite-scan"};
    size_t reps = 1;
    if (argc != 1 && argc != 3) return 1;
    if (argc == 3) {
        char *end;
        reps = strtoull(argv[2], &end, 10);
        if (!argv[2][0] || *end || argv[2][0] == '-') return 1;
    }
    int matched = 0;
    for (int i = 0; i < 3; ++i) {
        if (argc == 1 || strcmp(argv[1], "all") == 0 || strcmp(argv[1], names[i]) == 0) {
            printf("%s %" PRIu64 "\n", names[i], run(i, argc == 1 ? 32 : 8192, reps));
            matched = 1;
        }
    }
    return !matched;
}
