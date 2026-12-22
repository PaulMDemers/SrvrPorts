/* Trusted repositories on Git's smart HTTP v0 protocol.
 * SPDX-License-Identifier: GPL-2.0-only
 *
 * The command dispatcher calls one of these entry points per process.
 * No external remote helpers, shell expansions, or redirects.
 */
#define USE_THE_REPOSITORY_VARIABLE
#include "builtin.h"
#include "repository.h"
#include "config.h"
#include "commit.h"
#include "commit-reach.h"
#include "environment.h"
#include "hex.h"
#include "odb.h"
#include "path.h"
#include "refspec.h"
#include "strbuf.h"
#include "version-def.h"
#include "refs.h"
#include "dir.h"
#include "object-name.h"
#include "tree-walk.h"
#include "submodule-config.h"
#include "remote.h"
#include "write-or-die.h"
#include "srvr-https.h"
#include <curl/curl.h>

#define MAX_TRANSFER (16u * 1024 * 1024)
#define MAX_INFLATED (8ull * 1024 * 1024 * 1024)
#define MAX_BRANCH 128
#define UPLOAD "git-upload-pack"
#define RECEIVE "git-receive-pack"

struct remote_tip {
    const char *url;
    char branch[MAX_BRANCH];
    char head[MAX_BRANCH + 16];
    char tracking[MAX_BRANCH + 32];
    struct object_id id;
};

static void branch_name(struct remote_tip *r, const char *name)
{
    if (!name || !*name || strlen(name) >= sizeof(r->branch) || *name == '-')
        die("invalid HTTPS branch name");
    for (const char *p = name; *p; ++p)
        if (!isalnum(*p) && !strchr("/-_.", *p))
            die("unsupported HTTPS branch name");
    memcpy(r->branch, name, strlen(name) + 1);
    xsnprintf(r->head, sizeof(r->head), "refs/heads/%s", name);
    xsnprintf(r->tracking, sizeof(r->tracking), "refs/remotes/origin/%s", name);
    if (check_refname_format(r->head, 0))
        die("invalid HTTPS branch");
}

static int origin_url(const char *key, const char *value, const struct config_context *config, void *ctx)
{
    struct remote_tip *r = ctx;
    if (!strcmp(key, "remote.origin.url")) {
        if (!value || r->url) die("expected one origin URL");
        r->url = xstrdup(value);
    }
    return 0;
}

static void open_remote(struct remote_tip *r)
{
    const char *url = r->url;
    const char *path;
    if (!url || !starts_with(url, "https://") || strlen(url) > 768 ||
        !(path = strchr(url + 8, '/')) || path == url + 8 || !path[1])
        die("expected https://host/path");
    for (const char *p = url + 8; *p; ++p)
        if (!isalnum(*p) && !strchr("-._", *p) &&
            !(p < path && *p == ':') && !(p >= path && *p == '/'))
            die("expected a plain HTTPS repository URL without credentials");
    if (strstr(path, "//") || strstr(path, "/../") || strstr(path, "/./") ||
        url[strlen(url)-1] == '/' || ends_with(path, "/..") || ends_with(path, "/."))
        die("invalid repository path");
    if (curl_global_init(CURL_GLOBAL_DEFAULT) != CURLE_OK)
        die("cannot start libcurl");
    atexit(curl_global_cleanup);
}

/* Read only an explicitly selected, absolute credential file. Never use
 * repository config for helper commands or follow a redirect with a token.
 * The three lines are the exact repository URL, username and password/token.
 * libcurl copies the strings. Wipe our buffer even when setup fails. */
static void authenticate(CURL *curl, const char *url)
{
    const char *file = getenv("SRVR_GIT_CREDENTIAL_FILE");
    char data[2048], *user, *token;
    volatile char *clear = data;
    ssize_t count;
    int fd, ok = 0;
    if (!file || !*file) return;
    if (*file != '/' || (fd = open(file, O_RDONLY)) < 0)
        die("cannot open absolute HTTPS credential file");
    count = read_in_full(fd, data, sizeof(data));
    close(fd);
    if (count <= 0 || count == sizeof(data) || data[count-1] != '\n' ||
        memchr(data, 0, count)) goto done;
    data[count-1] = 0;
    user = strchr(data, '\n');
    if (!user) goto done;
    *user++ = 0;
    if (strcmp(data, url)) goto done;
    token = strchr(user, '\n');
    if (!token) goto done;
    *token++ = 0;
    if (!*user || !*token || strchr(user, ':')) goto done;
    for (char *p = user; p < data + count - 1; p++)
        if (p != token - 1 && (*p < 33 || *p > 126)) goto done;
    ok = !curl_easy_setopt(curl, CURLOPT_HTTPAUTH, (long)CURLAUTH_BASIC) &&
         !curl_easy_setopt(curl, CURLOPT_USERNAME, user) &&
         !curl_easy_setopt(curl, CURLOPT_PASSWORD, token);
done:
    for (size_t i = 0; i < sizeof(data); i++) clear[i] = 0;
    if (!ok) die("invalid HTTPS credential or repository URL mismatch");
}

/* Keep chunks stable during the indexer's random-access delta pass.
 * The SDK cannot grow a contiguous strbuf by copying an entire large pack. */
#define CHUNK (1024u * 1024)
#define MAX_PACK (128u * CHUNK)
static unsigned char *chunks[MAX_PACK / CHUNK];
static size_t received, cursor, inflated;

static size_t receive_pack(char *data, size_t size, size_t count, void *ctx)
{
    if (size && count > (MAX_PACK - received) / size) return 0;
    size_t left = size * count;
    while (left) {
        size_t offset = received % CHUNK, n = CHUNK - offset;
        unsigned char **slot = &chunks[received / CHUNK];
        if (!offset) *slot = xmalloc(CHUNK);
        if (n > left) n = left;
        memcpy(*slot + offset, data, n);
        data += n;
        received += n;
        left -= n;
        if (!(received % (8 * CHUNK)))
            fprintf(stderr, "Received %lu MiB\n", (unsigned long)(received / CHUNK));
    }
    return size * count;
}

ssize_t srvr_pack_pread(void *buf, size_t count, off_t offset)
{
    /* The protocol's 0008NAK newline precedes the pack. */
    if (offset < 0 || (size_t)offset > received - 8) return -1;
    size_t pos = offset + 8;
    if (count > received - pos) count = received - pos;
    for (size_t i = 0; i < count;) {
        size_t n = CHUNK - pos % CHUNK;
        if (n > count - i) n = count - i;
        memcpy((char *)buf + i, chunks[pos / CHUNK] + pos % CHUNK, n);
        i += n;
        pos += n;
    }
    return count;
}

ssize_t srvr_pack_read(void *buf, size_t count)
{
    ssize_t n = srvr_pack_pread(buf, count, cursor);
    if (n > 0) cursor += n;
    return n;
}

size_t srvr_pack_remaining(void) { return received - 8 - cursor; }

void srvr_pack_limit(unsigned long size)
{
    if (size > 32u * CHUNK || size > MAX_INFLATED - inflated)
        die("HTTPS pack exceeds object limits");
    inflated += size;
}

static size_t collect(char *data, size_t size, size_t count, void *ctx)
{
    struct strbuf *buf = ctx;
    if (size && count > (MAX_TRANSFER - buf->len) / size) return 0;
    strbuf_add(buf, data, size * count);
    return size * count;
}

/* One service discovery GET or one packet/pack RPC POST. */
static void request(struct remote_tip *r, const char *service,
                    const struct strbuf *body, struct strbuf *out)
{
    CURL *curl = curl_easy_init();
    const char *ca = getenv("GIT_SSL_CAINFO");
    struct curl_slist *headers = NULL;
    struct strbuf url = STRBUF_INIT;
    char expected[96], content[96], *type = NULL;
    long status = 0;
    CURLcode rc;
    char detail[CURL_ERROR_SIZE] = {0};
    if (!curl) die("cannot initialize HTTPS");
    if (body && body->len > MAX_TRANSFER) die("HTTPS request too large");
    if (!ca || !*ca) ca = "/devkit/sdk/certs.pem";
    strbuf_addf(&url, "%s/%s%s", r->url, body ? "" : "info/refs?service=", service);
    xsnprintf(expected, sizeof(expected), "application/x-%s-%s", service, body ? "result" : "advertisement");
#define SET(opt, value) do { if (curl_easy_setopt(curl, CURLOPT_##opt, value) != CURLE_OK) \
    die("cannot configure HTTPS option " #opt); } while (0)
    SET(URL, url.buf);
    SET(ERRORBUFFER, detail);
    SET(PROTOCOLS_STR, "https");
    SET(SSL_VERIFYPEER, 1L);
    SET(SSL_VERIFYHOST, 2L);
    SET(CAINFO, ca);
    SET(PROXY, "");
    SET(FOLLOWLOCATION, 0L);
    SET(NOSIGNAL, 1L);
    SET(CONNECTTIMEOUT, 30L);
    SET(TIMEOUT, 1800L);
    SET(USERAGENT, GIT_USER_AGENT);
    SET(WRITEFUNCTION, out ? collect : receive_pack);
    SET(WRITEDATA, out);
    if (body) {
        xsnprintf(content, sizeof(content), "Content-Type: application/x-%s-request", service);
        headers = curl_slist_append(NULL, content);
        if (!headers || !(headers = curl_slist_append(headers, "Expect:")))
            die("cannot allocate request headers");
        SET(HTTPHEADER, headers);
        SET(POSTFIELDSIZE, (long)body->len);
        SET(POSTFIELDS, body->buf);
    }
#undef SET
    authenticate(curl, r->url);
    rc = curl_easy_perform(curl);
    if (rc != CURLE_OK) die("HTTPS request failed after %lu bytes: %s",
        (unsigned long)(out ? out->len : received),
        *detail && !getenv("SRVR_GIT_CREDENTIAL_FILE") ? detail : curl_easy_strerror(rc));
    if (curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &status) || status != 200)
        die("Git HTTPS server returned HTTP %ld", status);
    if (curl_easy_getinfo(curl, CURLINFO_CONTENT_TYPE, &type) || !type ||
        strcasecmp(type, expected))
        die("unexpected Git HTTPS response type");
    curl_easy_cleanup(curl);
    curl_slist_free_all(headers);
    strbuf_release(&url);
}

struct packets { const char *p; size_t left; };
static char packet[65521];

static size_t next_packet(struct packets *in)
{
    unsigned int n = 0;
    if (in->left < 4) die("truncated Git packet");
    for (int i = 0; i < 4; i++) {
        int d = hexval(in->p[i]);
        if (d > 15) die("invalid Git packet header");
        n = n * 16 + d;
    }
    in->p += 4;
    in->left -= 4;
    if (!n) return 0;
    if (n <= 4 || n > 65520 || n - 4 > in->left) die("invalid Git packet length");
    n -= 4;
    memcpy(packet, in->p, n);
    in->p += n;
    in->left -= n;
    if (packet[n-1] == '\n') n--;
    packet[n] = 0;
    if (!n) die("empty Git packet");
    return n;
}

static void put_packet(struct strbuf *out, const struct strbuf *data)
{
    if (data->len > 65516) die("Git packet too large");
    strbuf_addf(out, "%04x", (unsigned int)data->len + 4);
    strbuf_addbuf(out, data);
}

static void discover(struct remote_tip *r, const char *service)
{
    struct strbuf response = STRBUF_INIT;
    char service_line[48], fallback[MAX_BRANCH] = "";
    struct object_id head = {0};
    int first = 1, report = 0, found = 0;
    size_t n;
    if (the_hash_algo->rawsz != 20) die("expected a SHA-1 repository");
    request(r, service, NULL, &response);
    struct packets in = {response.buf, response.len};
    xsnprintf(service_line, sizeof(service_line), "# service=%s", service);
    if (next_packet(&in) != strlen(service_line) || strcmp(packet, service_line) ||
        next_packet(&in)) die("missing smart HTTP service header");
    while ((n = next_packet(&in)) != 0) {
        struct object_id id;
        if (n < 42 || packet[40] != ' ' || get_oid_hex(packet, &id))
            die("invalid Git ref advertisement");
        if (first) {
            char *caps = memchr(packet, 0, n);
            if (caps) {
                char *token = caps + 1;
                while (token && *token) {
                    char *next = strchr(token, ' ');
                    if (next) *next++ = 0;
                    if (!strcmp(token, "report-status")) report = 1;
                    if (!r->branch[0] && starts_with(token, "symref=HEAD:refs/heads/"))
                        branch_name(r, token + strlen("symref=HEAD:refs/heads/"));
                    token = next;
                }
            }
            first = 0;
        }
        const char *ref = packet + 41;
        if (!strcmp(ref, "HEAD")) oidcpy(&head, &id);
        if (r->branch[0] && !strcmp(ref, r->head)) {
            if (found++) die("duplicate branch advertisement");
            oidcpy(&r->id, &id);
        } else if (!r->branch[0] && starts_with(ref, "refs/heads/") &&
                   oideq(&id, &head) && !*fallback && strlen(ref + 11) < sizeof(fallback))
            memcpy(fallback, ref + 11, strlen(ref + 11) + 1);
    }
    if (in.left) die("extra Git advertisement data");
    if (!found && *fallback) {
        branch_name(r, fallback);
        oidcpy(&r->id, &head);
        found = 1;
    }
    if (!found || is_null_oid(&r->id)) die("remote branch missing or empty");
    if (!strcmp(service, RECEIVE) && !report) die("server lacks push status reporting");
    strbuf_release(&response);
}

#ifdef __srvros__
#include <srvros/sys.h>
static long pack_stream(unsigned op, long handle, const char *path, void *data, size_t len)
{
    struct srv_file_stream_request req = {
        .version = SRV_FILE_STREAM_VERSION, .size = sizeof(req), .operation = op,
        .handle = handle, .path = (uintptr_t)path, .buffer = (uintptr_t)data, .length = len
    };
    if (op == SRV_FILE_STREAM_CREATE_APPEND) req.mode = 0600;
    long result = srv_file_stream(&req);
    if (result < 0) die("pack stream operation %u failed (%ld)", op, result);
    return result;
}
#endif

void srvr_pack_write(int fd, const void *buf, size_t len)
{
#ifndef __srvros__
    write_or_die(fd, buf, len);
#endif
}

void srvr_pack_publish(const char *path)
{
#ifdef __srvros__
    /* Git created an exclusive empty placeholder. The streaming API
     * requires a new path and owns its own handle until the close. */
    if (unlink(path)) die_errno("cannot prepare pack stream");
    long h = pack_stream(SRV_FILE_STREAM_CREATE_APPEND, 0, path, NULL, 0);
    for (size_t pos = 8; pos < received;) {
        size_t n = CHUNK - pos % CHUNK;
        if (n > SRV_FILE_STREAM_CHUNK) n = SRV_FILE_STREAM_CHUNK;
        if (n > received - pos) n = received - pos;
        if (pack_stream(SRV_FILE_STREAM_APPEND, h, NULL, chunks[pos / CHUNK] + pos % CHUNK, n) != n)
            die("short pack write");
        pos += n;
    }
    pack_stream(SRV_FILE_STREAM_SYNC, h, NULL, NULL, 0);
    pack_stream(SRV_FILE_STREAM_CLOSE, h, NULL, NULL, 0);
#endif
}

static void download(struct remote_tip *r)
{
    struct strbuf line = STRBUF_INIT, body = STRBUF_INIT;
    const char *args[] = {"index-pack", "--stdin", "--strict", NULL};
    if (!r->id.algo) discover(r, UPLOAD);
    if (odb_has_object(the_repository->objects, &r->id, 0)) return;
    strbuf_addf(&line, "want %s\n", oid_to_hex(&r->id));
    put_packet(&body, &line);
    strbuf_addstr(&body, "00000009done\n");
    request(r, UPLOAD, &body, NULL);
    if (received < 40 || memcmp(chunks[0], "0008NAK\nPACK", 12))
        die("expected full Git pack after NAK");
    fprintf(stderr, "Indexing %lu bytes\n", (unsigned long)(received - 8));
    if (cmd_index_pack(3, args, NULL, the_repository)) die("cannot index HTTPS pack");
    for (size_t i = 0; i < received; i += CHUNK) free(chunks[i / CHUNK]);
    odb_reprepare(the_repository->objects);
    strbuf_release(&line);
    strbuf_release(&body);
}

static void track(struct remote_tip *r, const char *action)
{
    if (!lookup_commit_reference(the_repository, &r->id)) die("missing remote commit");
    refs_update_ref(get_main_ref_store(the_repository), action, r->tracking, &r->id, NULL, REF_NO_DEREF, UPDATE_REFS_DIE_ON_ERR);
    printf("%s -> %s\n", oid_to_hex(&r->id), r->tracking);
}

int cmd_clone(int argc, const char **argv, const char *prefix, struct repository *repo)
{
    struct remote_tip r = {0};
    const char *init[] = {"init", "-q", NULL};
    const char *reset[] = {"reset", "--hard", "-q", "HEAD", NULL};
    struct strbuf key = STRBUF_INIT, spec = STRBUF_INIT;
    struct strbuf dest = STRBUF_INIT;
    int no_checkout = 0;
    const char *revision = NULL;
    while (argc > 1 && argv[1][0] == '-') {
        if (!strcmp(argv[1], "--no-checkout")) no_checkout = 1;
        else if (starts_with(argv[1], "--revision=")) revision = argv[1] + 11;
        else die("unsupported clone option");
        argc--; argv++;
    }
    if ((argc != 2 && argc != 3) || getenv(GIT_DIR_ENVIRONMENT) ||
        getenv(GIT_WORK_TREE_ENVIRONMENT))
        usage("git clone [--revision=OID] [--no-checkout] https://host/project.git [DIRECTORY]");
    r.url = argv[1];
    open_remote(&r);
    if (argc == 3)
        strbuf_addstr(&dest, argv[2]);
    else {
        strbuf_addstr(&dest, strrchr(r.url, '/') + 1);
        if (ends_with(dest.buf, ".git")) strbuf_setlen(&dest, dest.len - 4);
    }
    if (!dest.len || *dest.buf == '-' || !strcmp(dest.buf, ".") || !strcmp(dest.buf, ".."))
        die("expected a new directory name");
    struct stat st;
    if ((mkdir(dest.buf, 0777) < 0 && (errno != EEXIST || lstat(dest.buf, &st) ||
         !S_ISDIR(st.st_mode) || !is_empty_dir(dest.buf))) || chdir(dest.buf) < 0)
        die_errno("cannot create new clone directory");
    strbuf_release(&dest);
    if (cmd_init_db(2, init, NULL, the_repository)) die("cannot initialize clone");
    repo_config_set(the_repository, "core.symlinks", "false");
    if (revision) {
        if (strlen(revision) != 40 || get_oid_hex(revision, &r.id) || is_null_oid(&r.id))
            die("expected full SHA-1 revision");
        download(&r);
        if (!lookup_commit_reference(the_repository, &r.id)) die("missing pinned commit");
        repo_config_set(the_repository, "remote.origin.url", r.url);
        refs_update_ref(get_main_ref_store(the_repository), "clone", "HEAD", &r.id, NULL,
                        REF_NO_DEREF, UPDATE_REFS_DIE_ON_ERR);
        return no_checkout ? 0 : cmd_reset(4, reset, NULL, the_repository);
    }
    download(&r);
    strbuf_addf(&spec, "+%s:%s", r.head, r.tracking);
    strbuf_addf(&key, "branch.%s.remote", r.branch);
    if (repo_config_set_gently(the_repository, "remote.origin.url", r.url) ||
        repo_config_set_gently(the_repository, "remote.origin.fetch", spec.buf) ||
        repo_config_set_gently(the_repository, key.buf, "origin")) die("cannot configure origin");
    strbuf_reset(&key);
    strbuf_addf(&key, "branch.%s.merge", r.branch);
    if (repo_config_set_gently(the_repository, key.buf, r.head)) die("cannot configure branch");
    track(&r, "clone");
    if (refs_update_symref(get_main_ref_store(the_repository), "HEAD", r.head, NULL) ||
        refs_update_symref(get_main_ref_store(the_repository), "refs/remotes/origin/HEAD", r.tracking, NULL))
        die("cannot set default branch");
    refs_update_ref(get_main_ref_store(the_repository), "clone", r.head, &r.id, null_oid(the_hash_algo), 0, UPDATE_REFS_DIE_ON_ERR);
    return no_checkout ? 0 : cmd_reset(4, reset, NULL, the_repository);
}

static void get_origin(struct remote_tip *r, const char *name, const char *branch)
{
    if (strcmp(name, "origin")) die("only origin is supported");
    if (branch) branch_name(r, branch);
    if (git_config_from_file(origin_url, repo_git_path(the_repository, "config"), r) < 0)
        die("cannot read origin URL");
    open_remote(r);
}

/* The abbreviated forms are available on a normal tracking clone. Never
 * guess which remote branch to update for detached or renamed branches. */
static const char *tracked_branch(void)
{
    struct branch *b = branch_get(NULL);
    if (!b || !b->remote_name || strcmp(b->remote_name, "origin") ||
        b->merge_nr != 1 || strcmp(b->merge[0]->src, b->refname))
        die("expected a branch tracking the same name on origin");
    return b->name;
}

static void fetch(struct remote_tip *r)
{
    download(r);
    track(r, "fetch");
    struct strbuf data = STRBUF_INIT;
    strbuf_addf(&data, "%s\t\tbranch '%s' of %s\n", oid_to_hex(&r->id), r->branch, r->url);
    int fd = open(git_path_fetch_head(the_repository), O_WRONLY | O_CREAT | O_TRUNC, 0666);
    if (fd < 0 || write_in_full(fd, data.buf, data.len) != data.len || close(fd))
        die_errno("cannot write FETCH_HEAD");
}

int cmd_fetch(int argc, const char **argv, const char *prefix, struct repository *repo)
{
    struct remote_tip r = {0};
    if (argc > 3) usage("git fetch [origin [BRANCH]]");
    get_origin(&r, argc > 1 ? argv[1] : "origin", argc == 3 ? argv[2] : NULL);
    fetch(&r);
    return 0;
}

int cmd_pull(int argc, const char **argv, const char *prefix, struct repository *repo)
{
    struct remote_tip r = {0};
    const char *merge[] = {"merge", "--ff-only", r.tracking, NULL};
    if (argc > 1 && !strcmp(argv[1], "--ff-only")) { argc--; argv++; }
    if (argc > 3) usage("git pull [--ff-only] [origin [BRANCH]]");
    get_origin(&r, argc > 1 ? argv[1] : "origin", argc == 3 ? argv[2] : tracked_branch());
    fetch(&r);
    return cmd_merge(3, merge, prefix, the_repository);
}

int srvr_pack_fd = -1;
static char revisions[2][43];
static char *pack_path;
static void remove_pack(void) { if (pack_path) unlink(pack_path); }

int srvr_pack_revision(char *line, size_t size)
{
    static int next;
    if (next == 2) return 0;
    if (strlen(revisions[next]) >= size) die("short revision buffer");
    memcpy(line, revisions[next], strlen(revisions[next]) + 1);
    next++;
    return 1;
}

static void append_pack(struct strbuf *body, const struct object_id *local,
                        const struct object_id *remote)
{
    const char *args[] = {"pack-objects", "--revs", "--stdout", "-q", "--window=0", "--threads=1", NULL};
    struct stat st;
    xsnprintf(revisions[0], sizeof(revisions[0]), "%s", oid_to_hex(local));
    xsnprintf(revisions[1], sizeof(revisions[1]), "^%s", oid_to_hex(remote));
    pack_path = repo_git_path(the_repository, "srvr-push-XXXXXX");
    srvr_pack_fd = xmkstemp(pack_path);
    atexit(remove_pack);
    if (cmd_pack_objects(6, args, NULL, the_repository)) die("cannot create push pack");
    if (stat(pack_path, &st) || st.st_size < 32 || st.st_size > MAX_TRANSFER - body->len)
        die("invalid or oversized push pack");
    if (strbuf_read_file(body, pack_path, 0) != st.st_size) die("cannot read push pack");
    remove_pack();
    pack_path = NULL;
}

int cmd_push(int argc, const char **argv, const char *prefix, struct repository *repo)
{
    struct remote_tip r = {0};
    struct strbuf line = STRBUF_INIT, body = STRBUF_INIT, response = STRBUF_INIT;
    struct object_id local;
    if (argc > 3) usage("git push [origin [BRANCH]]");
    get_origin(&r, argc > 1 ? argv[1] : "origin", argc == 3 ? argv[2] : tracked_branch());
    if (refs_read_ref(get_main_ref_store(the_repository), r.head, &local)) die("missing local branch");
    discover(&r, RECEIVE);
    if (oideq(&local, &r.id)) {
        track(&r, "push");
        puts("Everything up-to-date");
        return 0;
    }
    struct commit *old = lookup_commit_reference(the_repository, &r.id);
    struct commit *tip = lookup_commit_reference(the_repository, &local);
    if (!old || !tip || repo_in_merge_bases(the_repository, old, tip) != 1) die("non-fast-forward push refused");
    strbuf_addf(&line, "%s %s %s", oid_to_hex(&r.id), oid_to_hex(&local), r.head);
    strbuf_addch(&line, 0);
    strbuf_addstr(&line, "report-status\n");
    put_packet(&body, &line);
    strbuf_addstr(&body, "0000");
    append_pack(&body, &local, &r.id);
    request(&r, RECEIVE, &body, &response);
    struct packets in = {response.buf, response.len};
    strbuf_reset(&line);
    strbuf_addf(&line, "ok %s", r.head);
    if (next_packet(&in) != 9 || strcmp(packet, "unpack ok") ||
        next_packet(&in) != line.len || strcmp(packet, line.buf) ||
        next_packet(&in))
        die("remote did not confirm push");
    /* GitHub terminates the HTTP response with one extra flush after
     * report-status. Require the exact successful report above and allow
     * only this optional four-byte trailer. */
    if (in.left && (in.left != 4 || memcmp(in.p, "0000", 4)))
        die("unexpected data after push status");
    oidcpy(&r.id, &local);
    track(&r, "push");
    return 0;
}

/* Resolve both the gitlink and its URL from the committed superproject.
 * One path per invocation permits separate disks and explicit dependency
 * selection. No shell, local URLs, custom update commands or recursion. */
int srvr_submodule(int argc, const char **argv, const char *prefix, struct repository *repo)
{
    struct object_id parent, oid;
    unsigned short mode;
    int no_checkout = 0;
    const char *destination = NULL;
    if (prefix || argc < 4 || strcmp(argv[1], "update") || strcmp(argv[2], "--init"))
        usage("git submodule update --init [--no-checkout] [--directory=/volume/path] PATH");
    for (int i = 3; i < argc - 1; i++) {
        if (!strcmp(argv[i], "--no-checkout")) no_checkout = 1;
        else if (starts_with(argv[i], "--directory=/")) destination = argv[i] + 12;
        else die("invalid submodule option");
    }
    const char *path = argv[argc - 1];
    if (!destination) destination = path;
    if (!*path || *path == '-' || *path == '/' || strstr(path, "//") ||
        repo_get_oid_commit(repo, "HEAD", &parent) ||
        get_tree_entry(repo, &parent, path, &oid, &mode) || !S_ISGITLINK(mode))
        die("expected a committed submodule path");
    struct strbuf component = STRBUF_INIT;
    for (const char *p = path; ; p++) {
        if (*p && *p != '/') continue;
        struct stat st;
        strbuf_reset(&component);
        strbuf_add(&component, path, p - path);
        if (!lstat(component.buf, &st)) {
            if (!S_ISDIR(st.st_mode)) die("unsafe submodule destination");
        } else if (errno != ENOENT) die_errno("cannot check submodule destination");
        if (!*p) break;
    }
    const struct submodule *m = submodule_from_path(repo, &parent, path);
    if (!m || !m->url || !starts_with(m->url, "https://"))
        die("expected committed HTTPS submodule URL");
    char *revision = xstrfmt("--revision=%s", oid_to_hex(&oid));
    printf("Initializing %s at %s\n", path, oid_to_hex(&oid));
    fflush(stdout);
    /* Re-enter this exact executable with fresh Git library state. */
    char client[1024];
#ifdef __srvros__
    if (srv_exepath(client, sizeof(client)) < 0) die("cannot locate Git client");
#else
    ssize_t n = readlink("/proc/self/exe", client, sizeof(client));
    if (n <= 0 || n >= sizeof(client)) die("cannot locate Git client");
    client[n] = 0;
#endif
    if (no_checkout)
        execl(client, "git", "clone", revision, "--no-checkout", m->url, destination, NULL);
    else
        execl(client, "git", "clone", revision, m->url, destination, NULL);
    die_errno("cannot start Git submodule clone");
}
