/* One native stream per loop. No timer or worker request owns a watch. */
#include "uv.h"
#include "unix/internal.h"
#include <srvros/sys.h>
#include <sys/select.h>
#include "watch.h"

struct file_watch {
  struct file_watch* next;
  struct file_watch** prev;
  struct file_watch* bucket_next;
  uv_fs_event_t* handle;
  uint64_t id;
  int failed;
  char path[];
};

int uv_fs_event_init(uv_loop_t* loop, uv_fs_event_t* handle) {
  uv__handle_init(loop, handle, UV_FS_EVENT);
  handle->path = NULL;
  return 0;
}

int uv_fs_event_start(uv_fs_event_t* handle, uv_fs_event_cb cb,
                      const char* path, unsigned int flags) {
  struct event_state* s = state(handle->loop);
  struct file_watch* watch;
  long id;
  size_t len;

  if (!path || !cb || uv__is_active(handle) || uv__is_closing(handle))
    return UV_EINVAL;
  len = strlen(path) + 1;
  watch = uv__malloc(sizeof(*watch) + len);
  if (!watch)
    return UV_ENOMEM;
  id = srv_watch_add(s->queue, path, flags & UV_FS_EVENT_RECURSIVE ?
                     SRV_WATCH_RECURSIVE : 0);
  if (id < 0) {
    uv__free(watch);
    return (int)id;
  }
  watch->id = id;
  watch->handle = handle;
  watch->failed = 0;
  watch->next = s->watches;
  watch->prev = &s->watches;
  if (watch->next)
    watch->next->prev = &watch->next;
  s->watches = watch;
  watch->bucket_next = s->index[id % SRVROS_WATCH_BUCKETS];
  s->index[id % SRVROS_WATCH_BUCKETS] = watch;
  memcpy(watch->path, path, len);
  handle->path = watch->path;
  handle->cb = cb;
  uv__handle_start(handle);
  return 0;
}

int uv_fs_event_stop(uv_fs_event_t* handle) {
  struct event_state* s = state(handle->loop);
  struct file_watch** link;
  struct file_watch* watch;
  if (!uv__is_active(handle))
    return 0;
  watch = container_of(handle->path, struct file_watch, path);
  *watch->prev = watch->next;
  if (watch->next)
    watch->next->prev = watch->prev;
  link = &s->index[watch->id % SRVROS_WATCH_BUCKETS];
  while (*link != watch)
    link = &(*link)->bucket_next;
  *link = watch->bucket_next;
  srv_watch_remove(s->queue, watch->id);
  uv__handle_stop(handle);
  handle->path = NULL;
  uv__free(watch);
  return 0;
}

void uv__fs_event_close(uv_fs_event_t* handle) {
  uv_fs_event_stop(handle);
}

unsigned int uv__srvros_fs_dispatch(uv_loop_t* loop) {
  struct event_state* s = state(loop);
  struct srv_watch_event event;
  struct file_watch* w;
  unsigned int delivered = 0;
  unsigned int i;

  /* Limit work per turn even if callbacks keep generating changes.
   * A callback can remove any watch, including the next one in the list. */
  for (i = 0; i < SRV_EVENT_BATCH; i++) {
    long rc = srv_watch_next(s->queue, &event);
    if (!rc)
      break;
    if (rc < 0 || event.kind == SRV_WATCH_OVERFLOW) {
      for (w = s->watches; w; w = w->next)
        w->failed = 1;
      for (;;) {
        for (w = s->watches; w && !w->failed; w = w->next) {}
        if (!w)
          break;
        w->failed = 0;
        w->handle->cb(w->handle, NULL, 0, rc < 0 ? (int)rc : UV_ENOSPC);
        delivered++;
      }
      break;
    }
    for (w = s->index[event.watch % SRVROS_WATCH_BUCKETS]; w; w = w->bucket_next)
      if (w->id == event.watch) {
        w->handle->cb(w->handle, event.name,
                      event.kind == SRV_WATCH_CHANGE ? UV_CHANGE : UV_RENAME, 0);
        delivered++;
        break;
      }
  }
  return delivered;
}
