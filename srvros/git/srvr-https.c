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
#include "promisor-remote.h"
#include "refspec.h"
#include "shallow.h"
#include "strbuf.h"
#include "version-def.h"
#include "refs.h"
#include "dir.h"
#include "object-name.h"
#include "tree-walk.h"
#include "submodule-config.h"
#include "remote.h"
#include "odb/streaming.h"
#include "srvr-https.h"
#include <curl/curl.h>

#define MAX_TRANSFER (16u * 1024 * 1024)
#define MAX_BRANCH 128
#define UPLOAD "git-upload-pack"
#define RECEIVE "git-receive-pack"
#define NAK "0008NAK\n"
#define ACK_LEN (sizeof("0031ACK \n") - 1 + GIT_SHA1_HEXSZ)

struct remote_tip {
    const char *url;
    char branch[MAX_BRANCH];
    char head[MAX_BRANCH + 16];
    char tracking[MAX_BRANCH + 32];
    struct object_id id;
    char expected_ack[ACK_LEN + 1];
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

/* The smart HTTP response starts with a pkt-line and then a full pack.
 * Keep only one append buffer. index-pack reads the same temporary file,
 * verifies it and installs it under its hash in the object store. */
#ifdef __srvros__
#include <srvros/sys.h>
#define IO_CHUNK SRV_FILE_STREAM_CHUNK
#else
#define IO_CHUNK 65536u
#endif
static size_t received, buffered, prelude_len;
static unsigned char block[IO_CHUNK];
#define BATCH_SIZE (8u << 20)
static unsigned char *batch;
static long incoming = -1;
char *srvr_pack_path;
off_t srvr_pack_size;

#ifdef __srvros__
static long stream_call(unsigned op, long handle, const char *path, unsigned mode,
                        const void *data, size_t len)
{
    struct srv_file_stream_request req = {
        .version = SRV_FILE_STREAM_VERSION, .size = sizeof(req), .operation = op,
        .handle = handle, .path = (uintptr_t)path, .mode = mode,
        .buffer = (uintptr_t)data, .length = len
    };
    return srv_file_stream(&req);
}
#endif

static int append_block(long h, const void *data, size_t len)
{
#ifdef __srvros__
    return stream_call(SRV_FILE_STREAM_APPEND, h, NULL, 0, data, len) == (long)len ? 0 : -1;
#else
    return write_in_full(h, data, len) == (ssize_t)len ? 0 : -1;
#endif
}

static int finish_file(long h, int success)
{
#ifdef __srvros__
    if (success && stream_call(SRV_FILE_STREAM_SYNC, h, NULL, 0, NULL, 0) < 0)
        success = 0;
    if (stream_call(SRV_FILE_STREAM_CLOSE, h, NULL, 0, NULL, 0) < 0)
        success = 0;
#else
    if (success && fsync(h)) success = 0;
    if (close(h)) success = 0;
#endif
    return success ? 0 : -1;
}

static void discard_incoming(void)
{
    if (incoming >= 0) finish_file(incoming, 0);
    if (srvr_pack_path) unlink(srvr_pack_path);
    incoming = -1;
    FREE_AND_NULL(srvr_pack_path);
    received = buffered = prelude_len = 0;
}

static void start_incoming(void)
{
    struct strbuf path = STRBUF_INIT;
    int fd = odb_mkstemp(the_repository->objects, &path, "pack/tmp_pack_XXXXXX");
#ifdef __srvros__
    /* CREATE_APPEND is exclusive. Hand off the unique placeholder name. */
    if (close(fd) || unlink(path.buf)) die_errno("cannot prepare pack file");
    incoming = stream_call(SRV_FILE_STREAM_CREATE_APPEND, 0, path.buf, 0600, NULL, 0);
    if (incoming < 0) die("cannot create pack stream (%ld)", incoming);
#else
    incoming = fd;
#endif
    srvr_pack_path = strbuf_detach(&path, NULL);
}

static void flush_batch(void)
{
    for (size_t pos = 0; pos < buffered; pos += IO_CHUNK) {
        size_t n = buffered - pos;
        if (n > IO_CHUNK) n = IO_CHUNK;
        if (append_block(incoming, batch + pos, n)) die("short pack write");
    }
    buffered = 0;
}

static size_t receive_pack(char *data, size_t size, size_t count, void *ctx)
{
    const struct remote_tip *r = ctx;
    static char prelude[ACK_LEN];
    if (size && count > (SIZE_MAX - received) / size) return 0;
    size_t left = size * count;
    /* No multi_ack or sideband. Exactly one pkt-line precedes the pack,
     * even when curl splits the response across several callbacks. */
    while (left && !prelude_len) {
        prelude[received++] = *data++;
        left--;
        if (received == sizeof(NAK)-1) {
            if (!memcmp(prelude, NAK, received)) prelude_len = received;
            else if (!r->expected_ack[0] || memcmp(prelude, r->expected_ack, received)) return 0;
        } else if (received == ACK_LEN) {
            if (memcmp(prelude, r->expected_ack, received)) return 0;
            prelude_len = received;
        }
    }
    while (left) {
        size_t n = BATCH_SIZE - buffered;
        if (n > left) n = left;
        memcpy(batch + buffered, data, n);
        buffered += n;
        received += n;
        data += n;
        left -= n;
        if (buffered == BATCH_SIZE) {
            flush_batch();
            size_t bytes = received - prelude_len;
            fprintf(stderr, "Received %lu MiB\n", (unsigned long)(bytes >> 20));
        }
    }
    return size * count;
}

#ifdef __srvros__
/* Stream filtered checkout data directly, including sparse zero ranges.
 * For non-streaming filters Git supplies the converted buffer instead. */
int srvr_checkout(const char *path, unsigned mode, struct odb_stream *st,
                  const char *data, size_t len)
{
    long h = stream_call(SRV_FILE_STREAM_CREATE_APPEND, 0, path,
                         (mode & 0100) ? 0777 : 0666, NULL, 0);
    int ok = h >= 0;
    while (ok) {
        size_t n;
        if (st) {
            ssize_t got = odb_stream_read(st, block, sizeof(block));
            if (got <= 0) {
                ok = got == 0;
                break;
            }
            data = (const char *)block;
            n = got;
        } else {
            if (!len) break;
            n = len > sizeof(block) ? sizeof(block) : len;
            len -= n;
        }
        if (append_block(h, data, n)) ok = 0;
        data += n;
    }
    if (st && odb_stream_close(st)) ok = 0;
    if (h < 0) return -1;
    if (finish_file(h, ok)) {
        unlink(path);
        return -1;
    }
    return 0;
}
#endif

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
    SET(WRITEDATA, out ? (void *)out : (void *)r);
    if (body) {
        xsnprintf(content, sizeof(content), "Content-Type: application/x-%s-request", service);
        headers = curl_slist_append(NULL, content);
        if (!headers || !(headers = curl_slist_append(headers, "Expect:")))
            die("cannot allocate request headers");
        SET(HTTPHEADER, headers);
        SET(POSTFIELDSIZE, (long)body->len);
        SET(POSTFIELDS, body->buf);
    }
    authenticate(curl, r->url);
    /* A public, read-only want can be repeated on a new connection.
     * Never combine bytes from two responses or retry a push. */
    for (int attempt = 1; ; attempt++) {
        rc = curl_easy_perform(curl);
        if (out || strcmp(service, UPLOAD) || getenv("SRVR_GIT_CREDENTIAL_FILE") ||
            attempt >= 3 || !received ||
            (rc != CURLE_PARTIAL_FILE && rc != CURLE_RECV_ERROR))
            break;
        fprintf(stderr, "Interrupted after %lu bytes, restarting download\n",
                (unsigned long)received);
        discard_incoming();
        start_incoming();
        SET(FRESH_CONNECT, 1L);
    }
#undef SET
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

/* Only offer the previous tip of this exact remote branch. Local heads
 * may contain unpublished work. A shallow or partial repository cannot
 * promise that it has the whole history reachable from a commit. */
static int tracking_tip(struct remote_tip *r, struct object_id *old)
{
    return !is_repository_shallow(the_repository) &&
           !repo_has_promisor_remote(the_repository) &&
           !refs_read_ref_full(get_main_ref_store(the_repository), r->tracking,
                               RESOLVE_REF_READING | RESOLVE_REF_NO_RECURSE, old, NULL) &&
           !is_null_oid(old) &&
           odb_read_object_info(the_repository->objects, old, NULL) == OBJ_COMMIT;
}

static void download(struct remote_tip *r, int incremental)
{
    struct strbuf line = STRBUF_INIT, body = STRBUF_INIT;
    struct object_id old;
    const char *args[] = {"index-pack", "--stdin", "--strict", NULL};
    if (!r->id.algo) discover(r, UPLOAD);
    if (odb_has_object(the_repository->objects, &r->id, 0)) return;
    strbuf_addf(&line, "want %s\n", oid_to_hex(&r->id));
    put_packet(&body, &line);
    strbuf_addstr(&body, "0000");
    if (incremental && tracking_tip(r, &old)) {
        strbuf_reset(&line);
        strbuf_addf(&line, "have %s\n", oid_to_hex(&old));
        put_packet(&body, &line);
        xsnprintf(r->expected_ack, sizeof(r->expected_ack), "0031ACK %s\n", oid_to_hex(&old));
    }
    strbuf_addstr(&body, "0009done\n");
    batch = xmalloc(BATCH_SIZE);
    atexit(discard_incoming);
    start_incoming();
    request(r, UPLOAD, &body, NULL);
    if (!prelude_len || received < prelude_len + 32) die("incomplete Git pack");
    flush_batch();
    free(batch);
    long handle = incoming;
    incoming = -1;
    if (finish_file(handle, 1)) die("cannot finish pack file");
    srvr_pack_size = received - prelude_len;
    fprintf(stderr, "Indexing %lu bytes\n", (unsigned long)srvr_pack_size);
    if (cmd_index_pack(3, args, NULL, the_repository)) die("cannot index HTTPS pack");
    FREE_AND_NULL(srvr_pack_path);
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
        download(&r, 0);
        if (!lookup_commit_reference(the_repository, &r.id)) die("missing pinned commit");
        repo_config_set(the_repository, "remote.origin.url", r.url);
        refs_update_ref(get_main_ref_store(the_repository), "clone", "HEAD", &r.id, NULL,
                        REF_NO_DEREF, UPDATE_REFS_DIE_ON_ERR);
        return no_checkout ? 0 : cmd_reset(4, reset, NULL, the_repository);
    }
    download(&r, 0);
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
    download(r, 1);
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
    /* Here index-pack and merge share a process. Git 2.56.1 reuses
     * index-pack's FLAG_LINK bit as ENQUEUED in commit-reach.c.
     * Drop FLAG_LINK and FLAG_CHECKED before the merge-base walk. */
    clear_object_flags(the_repository, (1u << 20) | (1u << 21));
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
