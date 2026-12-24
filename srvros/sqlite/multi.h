/* Node embedding of the SrvrOS VFS. Included by vfs.c only in the
 * threaded profile. Aggregate local handles before changing process-owned
 * POSIX locks. Each database has one main fd and one mapped WAL index fd.
 * No SQLite calls under ownership (including the SQLite allocator). */
#if !SQLITE_THREADSAFE || defined(SQLITE_OMIT_WAL)
#error The multi-connection VFS requires a threaded SQLite build with WAL
#endif
#include <stdlib.h>
#include <sys/mman.h>

/* SQLite's Unix byte layout, including the WAL dead-man switch. */
enum {
    PENDING_BYTE = 0x40000000, RESERVED_BYTE, SHARED_FIRST, SHARED_SIZE = 510,
    SHM_BASE = 120, SHM_DMS = SHM_BASE + SQLITE_SHM_NLOCK
};

static int range_lock(int fd, short type, off_t start, off_t length) {
    struct flock lock = { .l_type = type, .l_whence = SEEK_SET, .l_start = start, .l_len = length };
    if (fcntl(fd, F_SETLK, &lock) == 0) return SQLITE_OK;
    return errno == EAGAIN || errno == EACCES ? SQLITE_BUSY : SQLITE_IOERR_LOCK;
}


/* Once published, a region must never move until the last unmap. */
struct wal_region {
    struct wal_region *next;
    int index;
    int size;
    void *data;
};

struct database {
    struct database *next;
    struct stat identity;
    struct srv_sqlite_file *handles;
    struct wal_region *regions;
    int mappings, shm_fd;
};
static struct database *databases;

static struct database *lookup_db(const struct stat *st) {
    for (struct database *db = databases; db; db = db->next) {
        if (db->identity.st_dev == st->st_dev && db->identity.st_ino == st->st_ino)
            return db;
    }
    return NULL;
}

/* A database named after another database's sidecar could otherwise
 * have its POSIX lock released or be deleted during checkpoint/rollback. */
static int reserved_suffix(const char *path) {
    const char *suffix = strrchr(path, '-');
    if (!suffix) return 0;
    char lower[9];
    size_t n = strlen(suffix);
    if (n >= sizeof(lower)) return 0;
    for (size_t i = 0; i <= n; ++i) {
        char c = suffix[i];
        lower[i] = c >= 'A' && c <= 'Z' ? c + ('a' - 'A') : c;
    }
    return !strcmp(lower, "-journal") || !strcmp(lower, "-wal") || !strcmp(lower, "-shm");
}

/* Return the existing descriptor without opening an alias. Closing even
 * a second fd for the same inode would drop all process-owned record locks. */
static int find_handle(struct srv_sqlite_file *f, const char *path, int flags) {
    int main = (flags & SQLITE_OPEN_MAIN_DB) != 0;
    if (main && reserved_suffix(path)) return SQLITE_CANTOPEN;
    struct stat st;
    if (stat(path, &st) != 0) return errno == ENOENT ? SQLITE_OK : SQLITE_CANTOPEN;
    struct database *db = lookup_db(&st);
    if (!db) return SQLITE_OK;
    if (!main || (flags & SQLITE_OPEN_EXCLUSIVE) || strcmp(path, db->handles->path))
        return SQLITE_CANTOPEN;
    f->db = db;
    f->fd = db->handles->fd;
    return SQLITE_OK;
}

static int attach_main(struct srv_sqlite_file *f) {
    if (!f->db) {
        struct database *db = calloc(1, sizeof(*db));
        if (!db) return SQLITE_NOMEM;
        if (fstat(f->fd, &db->identity) != 0 || !S_ISREG(db->identity.st_mode)) {
            free(db);
            return SQLITE_CANTOPEN;
        }
        /* Exclude a legacy whole-file writer even between transactions. */
        db->shm_fd = -1;
        int rc = range_lock(f->fd, F_RDLCK, 0, 1);
        if (rc != SQLITE_OK) {
            free(db);
            return rc;
        }
        db->next = databases;
        databases = f->db = db;
    }
    f->next = f->db->handles;
    f->db->handles = f;
    return SQLITE_OK;
}

static int peer_lock(struct srv_sqlite_file *f) {
    int level = SQLITE_LOCK_NONE;
    if (f->db) {
        for (struct srv_sqlite_file *p = f->db->handles; p; p = p->next)
            if (p != f && p->lock_level > level) level = p->lock_level;
    }
    return level;
}

static int srv_sqlite_lock(sqlite3_file *file, int lock) {
    struct srv_sqlite_file *f = (struct srv_sqlite_file *)file;
    int rc = SQLITE_OK;
    pthread_mutex_lock(&ownership);
    if (lock <= f->lock_level) goto done;
    int peer = peer_lock(f);
    if (!f->db) {
        f->lock_level = lock;
    } else if (peer >= (lock == SQLITE_LOCK_SHARED ? SQLITE_LOCK_PENDING : SQLITE_LOCK_RESERVED)) {
        rc = SQLITE_BUSY;
    } else if (lock == SQLITE_LOCK_SHARED) {
        rc = range_lock(f->fd, F_RDLCK, PENDING_BYTE, 1);
        if (rc == SQLITE_OK) {
            if (peer < SQLITE_LOCK_SHARED)
                rc = range_lock(f->fd, F_RDLCK, SHARED_FIRST, SHARED_SIZE);
            if (range_lock(f->fd, F_UNLCK, PENDING_BYTE, 1)) rc = SQLITE_IOERR_UNLOCK;
        }
    } else if (lock == SQLITE_LOCK_RESERVED) {
        rc = range_lock(f->fd, F_WRLCK, RESERVED_BYTE, 1);
    } else {
        if (f->lock_level < SQLITE_LOCK_PENDING) {
            rc = range_lock(f->fd, F_WRLCK, PENDING_BYTE, 1);
            if (rc != SQLITE_OK) goto done;
            f->lock_level = SQLITE_LOCK_PENDING;
        }
        /* Retain PENDING on contention so existing readers can drain. */
        if (lock == SQLITE_LOCK_EXCLUSIVE)
            rc = peer >= SQLITE_LOCK_SHARED ? SQLITE_BUSY :
                range_lock(f->fd, F_WRLCK, SHARED_FIRST, SHARED_SIZE);
    }
    if (rc == SQLITE_OK) f->lock_level = lock;
done:
    pthread_mutex_unlock(&ownership);
    return rc;
}

static int downgrade(struct srv_sqlite_file *f, int lock) {
    if (lock == SQLITE_LOCK_NONE && release_view(f)) return SQLITE_IOERR_MMAP;
    if (f->lock_level <= lock) return SQLITE_OK;
    if (f->db) {
        if (f->lock_level == SQLITE_LOCK_EXCLUSIVE && lock == SQLITE_LOCK_SHARED &&
            range_lock(f->fd, F_RDLCK, SHARED_FIRST, SHARED_SIZE)) return SQLITE_IOERR_RDLOCK;
        if (f->lock_level >= SQLITE_LOCK_RESERVED &&
            range_lock(f->fd, F_UNLCK, PENDING_BYTE, 2)) return SQLITE_IOERR_UNLOCK;
        if (lock == SQLITE_LOCK_NONE && peer_lock(f) < SQLITE_LOCK_SHARED &&
            range_lock(f->fd, F_UNLCK, SHARED_FIRST, SHARED_SIZE)) return SQLITE_IOERR_UNLOCK;
    }
    f->lock_level = lock;
    return SQLITE_OK;
}

static int srv_sqlite_unlock(sqlite3_file *file, int lock) {
    pthread_mutex_lock(&ownership);
    int rc = downgrade((struct srv_sqlite_file *)file, lock);
    pthread_mutex_unlock(&ownership);
    return rc;
}

static int srv_sqlite_check_reserved_lock(sqlite3_file *file, int *reserved) {
    struct srv_sqlite_file *f = (struct srv_sqlite_file *)file;
    int rc = SQLITE_OK;
    pthread_mutex_lock(&ownership);
    *reserved = f->lock_level >= SQLITE_LOCK_RESERVED || peer_lock(f) >= SQLITE_LOCK_RESERVED;
    if (!*reserved && f->db) {
        struct flock probe = { .l_type = F_WRLCK, .l_whence = SEEK_SET,
                               .l_start = RESERVED_BYTE, .l_len = 1 };
        if (fcntl(f->fd, F_GETLK, &probe)) rc = SQLITE_IOERR_CHECKRESERVEDLOCK;
        else *reserved = probe.l_type != F_UNLCK;
    }
    pthread_mutex_unlock(&ownership);
    return rc;
}

static int attach_index(struct srv_sqlite_file *f) {
    struct database *db = f->db;
    if (f->mapped) return SQLITE_OK;
    if (!db->mappings) {
        char path[SQLITEDEMO_PATH_MAX + 4];
        snprintf(path, sizeof(path), "%s-shm", f->path);
        int fd = open(path, O_RDWR | O_CREAT | O_CLOEXEC, 0600);
        if (fd < 0) return SQLITE_IOERR_SHMOPEN;
        /* The first process after a crash must rebuild from the WAL. A
         * shared DMS lock protects the index for every live participant. */
        int rc = range_lock(fd, F_WRLCK, SHM_DMS, 1);
        if (rc == SQLITE_OK && ftruncate(fd, 0)) rc = SQLITE_IOERR_SHMSIZE;
        if (rc == SQLITE_OK || rc == SQLITE_BUSY)
            rc = range_lock(fd, F_RDLCK, SHM_DMS, 1);
        if (rc != SQLITE_OK) {
            close(fd);
            return rc;
        }
        db->shm_fd = fd;
    }
    f->mapped = 1;
    ++db->mappings;
    return SQLITE_OK;
}

static int shm_map(sqlite3_file *file, int index, int size, int extend, void volatile **out) {
    struct srv_sqlite_file *f = (struct srv_sqlite_file *)file;
    struct database *db = f->db;
    *out = NULL;
    if (!db || index < 0 || size <= 0 || index >= INT64_MAX / size) return SQLITE_IOERR_SHMMAP;
    pthread_mutex_lock(&ownership);
    int rc = attach_index(f);
    if (rc != SQLITE_OK) goto done;
    struct wal_region *r = db->regions;
    while (r && r->index != index) r = r->next;
    if (r) {
        if (r->size != size) rc = SQLITE_IOERR_SHMSIZE;
        else *out = r->data;
        goto done;
    }
    struct stat st;
    if (fstat(db->shm_fd, &st)) { rc = SQLITE_IOERR_FSTAT; goto done; }
    /* SQLite holds the WAL recovery or writer lock while extending.
     * Earlier regions stay mapped in this process and all peers. */
    off_t offset = (off_t)index * size;
    if (st.st_size < offset + size) {
        if (!extend) goto done;
        if (ftruncate(db->shm_fd, offset + size)) { rc = SQLITE_IOERR_SHMSIZE; goto done; }
    }
    r = calloc(1, sizeof(*r));
    if (!r) { rc = SQLITE_IOERR_NOMEM; goto done; }
    r->data = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, db->shm_fd, offset);
    if (r->data == MAP_FAILED) {
        free(r);
        rc = SQLITE_IOERR_SHMMAP;
        goto done;
    }
    r->index = index;
    r->size = size;
    r->next = db->regions;
    db->regions = r;
    *out = r->data;
done:
    pthread_mutex_unlock(&ownership);
    return rc;
}

static int release_index_locks(struct srv_sqlite_file *f, unsigned mask) {
    unsigned release = mask & (f->shared | f->exclusive);
    for (struct srv_sqlite_file *p = f->db->handles; p; p = p->next)
        if (p != f) release &= ~p->shared;
    for (unsigned i = 0; i < SQLITE_SHM_NLOCK; ++i) {
        if ((release & (1u << i)) && range_lock(f->db->shm_fd, F_UNLCK, SHM_BASE + i, 1))
            return SQLITE_IOERR_SHMLOCK;
    }
    f->exclusive &= ~mask;
    f->shared &= ~mask;
    return SQLITE_OK;
}

static int shm_lock(sqlite3_file *file, int offset, int count, int flags) {
    struct srv_sqlite_file *f = (struct srv_sqlite_file *)file;
    if (!f->db || offset < 0 || count < 1 || count > SQLITE_SHM_NLOCK ||
        offset > SQLITE_SHM_NLOCK - count) return SQLITE_IOERR_SHMLOCK;
    unsigned mask = ((1u << count) - 1u) << offset;
    int exclusive = flags & SQLITE_SHM_EXCLUSIVE;
    pthread_mutex_lock(&ownership);
    int rc = attach_index(f);
    if (rc != SQLITE_OK) goto done;
    if (flags & SQLITE_SHM_UNLOCK) {
        rc = release_index_locks(f, mask);
    } else {
        for (struct srv_sqlite_file *p = f->db->handles; p; p = p->next) {
            if (p != f && (mask & (p->exclusive | (exclusive ? p->shared : 0)))) {
                rc = SQLITE_BUSY;
                goto done;
            }
        }
        rc = range_lock(f->db->shm_fd, exclusive ? F_WRLCK : F_RDLCK, SHM_BASE + offset, count);
        if (rc == SQLITE_OK) {
            if (exclusive) f->exclusive |= mask;
            else f->shared |= mask;
        }
    }
done:
    pthread_mutex_unlock(&ownership);
    return rc;
}

static void shm_barrier(sqlite3_file *file) {
    (void)file;
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
}

static int unmap_locked(struct srv_sqlite_file *f, int remove_file) {
    if (!f->mapped) return SQLITE_OK;
    int rc = release_index_locks(f, ~0u);
    f->mapped = 0;
    struct database *db = f->db;
    if (--db->mappings) return rc;
    while (db->regions) {
        struct wal_region *region = db->regions;
        db->regions = region->next;
        if (munmap(region->data, region->size)) rc = SQLITE_IOERR_SHMMAP;
        free(region);
    }
    if (remove_file && f->lock_level == SQLITE_LOCK_EXCLUSIVE &&
        range_lock(db->shm_fd, F_WRLCK, SHM_DMS, 1) == SQLITE_OK) {
        char path[SQLITEDEMO_PATH_MAX + 4];
        snprintf(path, sizeof(path), "%s-shm", f->path);
        if (unlink(path) && errno != ENOENT) rc = SQLITE_IOERR_DELETE;
    }
    if (close(db->shm_fd)) rc = SQLITE_IOERR_CLOSE;
    db->shm_fd = -1;
    return rc;
}

static int shm_unmap(sqlite3_file *file, int remove_file) {
    pthread_mutex_lock(&ownership);
    int rc = unmap_locked((struct srv_sqlite_file *)file, remove_file);
    pthread_mutex_unlock(&ownership);
    return rc;
}

static void detach_main(struct srv_sqlite_file *f) {
    struct database *db = f->db;
    unmap_locked(f, 0);
    downgrade(f, SQLITE_LOCK_NONE);
    struct srv_sqlite_file **link = &db->handles;
    while (*link != f) link = &(*link)->next;
    *link = f->next;
    f->db = NULL;
    if (db->handles) {
        f->fd = -1; /* Someone else still needs the shared descriptor. */
        return;
    }
    struct database **slot = &databases;
    while (*slot != db) slot = &(*slot)->next;
    *slot = db->next;
    free(db);
}
