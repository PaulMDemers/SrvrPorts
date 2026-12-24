/* Main database views are read-only. SQLite checks the WAL first and
 * keeps each returned pointer until the matching xUnfetch. Never move
 * a view under an outstanding pointer, even if the database grows. */
#include <sys/mman.h>

static int release_view(struct srv_sqlite_file *f) {
    if (!f->view_size) return SQLITE_OK;
    if (f->pins || munmap(f->view, f->view_size)) return SQLITE_IOERR_MMAP;
    f->view = NULL;
    f->view_size = 0;
    return SQLITE_OK;
}

static int fetch_page(sqlite3_file *file, sqlite3_int64 offset, int size, void **out) {
    struct srv_sqlite_file *f = (struct srv_sqlite_file *)file;
    *out = NULL;
    if (!f->db || offset < 0 || size <= 0 || offset > f->limit - size) return SQLITE_OK;
    if (offset + size > f->view_size) {
        struct stat st;
        if (f->pins) return SQLITE_OK;
        if (fstat(f->fd, &st)) return SQLITE_IOERR_FSTAT;
        if (offset + size > st.st_size) return SQLITE_OK;
        if (release_view(f)) return SQLITE_IOERR_MMAP;
        size_t length = st.st_size < f->limit ? st.st_size : f->limit;
        void *view = mmap(NULL, length, PROT_READ, MAP_SHARED, f->fd, 0);
        if (view == MAP_FAILED) return SQLITE_OK; /* SQLite falls back to xRead. */
        f->view = view;
        f->view_size = length;
        if (f->peak_view < f->view_size) f->peak_view = f->view_size;
    }
    *out = f->view + offset;
    f->pins++;
    f->fetches++;
    return SQLITE_OK;
}

static int unfetch_page(sqlite3_file *file, sqlite3_int64 offset, void *ptr) {
    struct srv_sqlite_file *f = (struct srv_sqlite_file *)file;
    if (!ptr) return release_view(f);
    if (!f->pins || offset < 0 || offset >= f->view_size || f->view + offset != ptr)
        return SQLITE_IOERR_MMAP;
    --f->pins;
    if (!f->pins && f->limit < f->view_size) return release_view(f);
    return SQLITE_OK;
}
