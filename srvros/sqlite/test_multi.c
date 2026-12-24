/* Exercise the actual SQLite engine and the threaded SrvrOS VFS on Linux. */
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#include "sqlite3.h"

static void ok(sqlite3 *db, int rc) {
    if (rc != SQLITE_OK) {
        fprintf(stderr, "SQLite %d: %s\n", rc, sqlite3_errmsg(db));
        abort();
    }
}

static sqlite3 *connect_db(void) {
    sqlite3 *db = NULL;
    int rc = sqlite3_open("test.db", &db);
    ok(db, rc);
    return db;
}

static void sql(sqlite3 *db, const char *text) {
    ok(db, sqlite3_exec(db, text, NULL, NULL, NULL));
}

static int value(sqlite3 *db, const char *text) {
    sqlite3_stmt *stmt;
    ok(db, sqlite3_prepare_v2(db, text, -1, &stmt, NULL));
    assert(sqlite3_step(stmt) == SQLITE_ROW);
    int result = sqlite3_column_int(stmt, 0);
    ok(db, sqlite3_finalize(stmt));
    return result;
}

static void check_process_lock(int held) {
    pid_t pid = fork();
    assert(pid >= 0);
    if (!pid) {
        int fd = open("test.db", O_RDWR);
        struct flock lock = { .l_type = F_WRLCK, .l_whence = SEEK_SET };
        if (fd < 0) _exit(2);
        int rc = fcntl(fd, F_SETLK, &lock);
        _exit(held ? !(rc == -1 && (errno == EAGAIN || errno == EACCES)) : rc != 0);
    }
    int status;
    assert(waitpid(pid, &status, 0) == pid && WIFEXITED(status) && WEXITSTATUS(status) == 0);
}

enum { WORKERS = 6, WRITES = 40 };
static pthread_barrier_t barrier;

static void *increment(void *unused) {
    (void)unused;
    sqlite3 *db = connect_db();
    ok(db, sqlite3_busy_timeout(db, 10000));
    pthread_barrier_wait(&barrier);
    for (int i = 0; i < WRITES; ++i) {
        sql(db, "BEGIN IMMEDIATE; UPDATE counters SET n=n+1; COMMIT");
    }
    ok(db, sqlite3_close(db));
    return NULL;
}

static void expect_byte(int fd) {
    char c;
    assert(read(fd, &c, 1) == 1 && c == 'x');
}

/* Fork with no open SQLite handles. Each process must attach independently. */
static void process_pair(int initial) {
    int ready[2], step[2];
    assert(pipe(ready) == 0 && pipe(step) == 0);
    pid_t pid = fork();
    assert(pid >= 0);
    if (!pid) {
        close(ready[0]);
        close(step[1]);
        sqlite3 *child = connect_db();
        sql(child, "BEGIN");
        assert(value(child, "SELECT n FROM counters") == initial);
        assert(write(ready[1], "x", 1) == 1);
        expect_byte(step[0]);
        assert(value(child, "SELECT n FROM counters") == initial);
        sql(child, "COMMIT");
        assert(value(child, "SELECT n FROM counters") == initial + 1);
        assert(sqlite3_exec(child, "BEGIN IMMEDIATE", NULL, NULL, NULL) == SQLITE_BUSY);
        assert(write(ready[1], "x", 1) == 1);
        expect_byte(step[0]);
        sql(child, "UPDATE counters SET n=n+1; BEGIN IMMEDIATE; UPDATE counters SET n=-1");
        _exit(0); /* abandon the write lock and uncommitted transaction */
    }
    close(ready[1]);
    close(step[0]);
    expect_byte(ready[0]);
    sqlite3 *parent = connect_db();
    sql(parent, "UPDATE counters SET n=n+1");
    assert(value(parent, "PRAGMA wal_checkpoint(TRUNCATE)") == 1);
    sql(parent, "BEGIN IMMEDIATE");
    assert(write(step[1], "x", 1) == 1);
    expect_byte(ready[0]);
    sql(parent, "ROLLBACK");
    assert(write(step[1], "x", 1) == 1);
    int status;
    assert(waitpid(pid, &status, 0) == pid && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    close(step[1]);
    close(ready[0]);
    sql(parent, "BEGIN IMMEDIATE");
    assert(value(parent, "SELECT n FROM counters") == initial + 2);
    sql(parent, "COMMIT");
    assert(value(parent, "PRAGMA wal_checkpoint(TRUNCATE)") == 0);
    ok(parent, sqlite3_close(parent));
}

int main(void) {
    char dir[] = "/tmp/srvros-sqlite-XXXXXX";
    assert(mkdtemp(dir) && chdir(dir) == 0);
    sqlite3 *a = connect_db();
    sqlite3 *b = connect_db();
    sqlite3 *c = connect_db();
    sql(a, "PRAGMA page_size=1024; CREATE TABLE counters(n INTEGER); INSERT INTO counters VALUES (0)");
    sql(b, "BEGIN; SELECT * FROM counters");
    sql(a, "BEGIN IMMEDIATE; UPDATE counters SET n=1");
    assert(sqlite3_exec(c, "BEGIN IMMEDIATE", NULL, NULL, NULL) == SQLITE_BUSY);
    assert(sqlite3_exec(a, "COMMIT", NULL, NULL, NULL) == SQLITE_BUSY);
    assert(sqlite3_exec(c, "SELECT * FROM counters", NULL, NULL, NULL) == SQLITE_BUSY);
    sql(b, "COMMIT");
    sql(a, "COMMIT");
    sql(a, "PRAGMA journal_mode=WAL; PRAGMA wal_autocheckpoint=0");
    assert(value(a, "SELECT journal_mode='wal' FROM pragma_journal_mode") == 1);
    sql(b, "BEGIN");
    assert(value(b, "SELECT n FROM counters") == 1);
    sql(a, "UPDATE counters SET n=2");
    assert(value(c, "SELECT n FROM counters") == 2);
    assert(value(b, "SELECT n FROM counters") == 1);
    assert(sqlite3_exec(b, "UPDATE counters SET n=3", NULL, NULL, NULL) == SQLITE_BUSY);
    assert(sqlite3_extended_errcode(b) == SQLITE_BUSY_SNAPSHOT);
    assert(value(a, "PRAGMA wal_checkpoint(TRUNCATE)") == 1);
    sql(b, "ROLLBACK");
    /* Keep a reader pinned while growing past the former eight regions. */
    struct stat index;
    assert(stat("test.db-shm", &index) == 0 && index.st_size == 32768);
    sql(a, "CREATE TABLE pages(b BLOB)");
    sql(b, "BEGIN");
    assert(value(b, "SELECT count(*) FROM pages") == 0);
    sql(a, "WITH RECURSIVE seq(i) AS (VALUES(1) UNION ALL SELECT i+1 FROM seq WHERE i<34000) "
           "INSERT INTO pages SELECT zeroblob(640) FROM seq");
    assert(value(c, "SELECT sum(length(b)) FROM pages") == 34000 * 640);
    assert(stat("test.db-shm", &index) == 0 && index.st_size == 9 * 32768);
    assert(value(b, "SELECT count(*) FROM pages") == 0);
    sql(b, "COMMIT");
    ok(a, sqlite3_close(a));
    ok(c, sqlite3_close(c));
    assert(link("test.db", "alias") == 0);
    sqlite3 *alias;
    assert(sqlite3_open("alias", &alias) == SQLITE_CANTOPEN);
    sqlite3_close(alias);
    unlink("alias");
    assert(sqlite3_open("test.db-WAL", &alias) == SQLITE_CANTOPEN);
    sqlite3_close(alias);
    check_process_lock(1);
    pthread_t threads[WORKERS];
    assert(!pthread_barrier_init(&barrier, NULL, WORKERS));
    for (int i = 0; i < WORKERS; ++i)
        assert(!pthread_create(&threads[i], NULL, increment, NULL));
    for (int i = 0; i < WORKERS; ++i) assert(!pthread_join(threads[i], NULL));
    pthread_barrier_destroy(&barrier);
    assert(value(b, "SELECT n FROM counters") == 2 + WORKERS * WRITES);
    assert(value(b, "PRAGMA wal_checkpoint(TRUNCATE)") == 0);
    /* A requested limit alone does not establish that xFetch ran. */
    assert(value(b, "PRAGMA mmap_size=67108864") == 67108864);
    assert(value(b, "SELECT sum(length(b)) FROM pages") == 34000 * 640);
    struct stat main_db;
    assert(!stat("test.db", &main_db));
    assert(value(b, "PRAGMA srvros_mmap") == main_db.st_size);
    assert(value(b, "PRAGMA mmap_size=0") == 0);
    assert(value(b, "SELECT count(*) FROM pages") == 34000);
    puts("sqlite-multi: full database mapped, scanned and unmapped");
    ok(b, sqlite3_close(b));
    check_process_lock(0);
    process_pair(2 + WORKERS * WRITES);
    a = connect_db();
    assert(value(a, "SELECT n FROM counters") == 4 + WORKERS * WRITES);
    ok(a, sqlite3_close(a));
    assert(unlink("test.db") == 0 && !chdir("/") && rmdir(dir) == 0);
    puts("sqlite-multi: nine WAL index regions, lock promotion, snapshots, six threads, independent writers and abrupt exit passed");
}
