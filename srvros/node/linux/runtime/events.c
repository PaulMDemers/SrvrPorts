/* Copyright libuv project contributors. All rights reserved.
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to
 * deal in the Software without restriction, including without limitation the
 * rights to use, copy, modify, merge, publish, distribute, sublicense, and/or
 * sell copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in
 * all copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
 * FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS
 * IN THE SOFTWARE.
 */

/* SrvrOS backend for bundled libuv. Keep the POSIX loop layout so Node,
 * addons and the target library agree. Only this backend uses poll_fds. */
#include "uv.h"
#include "unix/internal.h"
#include <errno.h>
#include <srvros/sys.h>
#include <sys/select.h>

int __posix_socket_poll_fd(int fd);
short __posix_socket_poll_update(int fd, short requested, short revents);
int __posix_signal_dispatch_pending(void);

#include "watch.h"

int uv__platform_loop_init(uv_loop_t* loop) {
  struct event_state* s = uv__calloc(1, sizeof(*s));
  if (!s)
    return UV_ENOMEM;
  s->queue = srv_event_create();
  if (s->queue < 0) {
    int err = s->queue;
    uv__free(s);
    return err;
  }
  /* Subscribe before the first spawn, including a child that exits before
   * uv_spawn returns. The queue stores a coalesced hint, never a status. */
  if (srv_event_set(s->queue, -1, POLLIN, 0) < 0) {
    srv_event_close(s->queue);
    uv__free(s);
    return UV_ENOSYS;
  }
  loop->poll_fds = (struct pollfd*)s;
  return 0;
}

void uv__platform_loop_delete(uv_loop_t* loop) {
  struct event_state* s = state(loop);
  if (s) {
    srv_event_close(s->queue);
    uv__free(s);
    loop->poll_fds = NULL;
  }
}

int uv__io_fork(uv_loop_t* loop) {
  if (state(loop)->watches)
    return UV_ENOTSUP;
  uv__platform_loop_delete(loop);
  return uv__platform_loop_init(loop);
}

void uv__platform_invalidate_fd(uv_loop_t* loop, int fd) {
  struct event_state* s = state(loop);
  unsigned int i;
  if (!s || (unsigned)fd >= FD_SETSIZE || !s->native[fd])
    return;
  srv_event_set(s->queue, s->native[fd] - 1, 0, 0);
  s->native[fd] = 0;
  /* A callback may close and immediately reuse a later entry in this batch. */
  for (i = 0; i < s->active; i++)
    if (s->batch[i].fd >= 0 && s->batch[i].token == (unsigned)fd)
      s->batch[i].fd = -2;
}

int uv__io_check_fd(uv_loop_t* loop, int fd) {
  struct pollfd p = {fd, POLLIN, 0};
  if ((unsigned)fd >= FD_SETSIZE)
    return UV_EINVAL;
  if (poll(&p, 1, 0) < 0)
    return UV__ERR(errno);
  return p.revents & POLLNVAL ? UV_EINVAL : 0;
}

void uv__io_poll(uv_loop_t* loop, int timeout) {
  struct event_state* s = state(loop);
  uv__loop_internal_fields_t* fields = uv__get_internal_fields(loop);
  unsigned int ready = 0;
  int signals = 0;
  int children = 0;
  sigset_t set;
  sigset_t* mask = NULL;
  int measure = !!(fields->flags & UV_METRICS_IDLE_TIME);
  int delay = measure ? 0 : timeout;
  uint64_t start = loop->time;
  long n;
  int i;

  if (!loop->nfds && !s->watches)
    return;
  while (!uv__queue_empty(&loop->watcher_queue)) {
    struct uv__queue* q = uv__queue_head(&loop->watcher_queue);
    uv__io_t* w = uv__queue_data(q, uv__io_t, watcher_queue);
    int fd = w->fd;
    int native = __posix_socket_poll_fd(fd);
    unsigned int events = w->pevents & (POLLIN | POLLOUT);
    uv__queue_remove(q);
    uv__queue_init(q);
    if ((unsigned)fd >= FD_SETSIZE || native < 0 || !events ||
        srv_event_set(s->queue, native, events, fd) < 0) {
      uv__io_cb(loop, w, POLLERR);
      return;
    }
    s->native[fd] = native + 1;
    w->events = w->pevents;
  }
  if (loop->flags & UV_LOOP_BLOCK_SIGPROF) {
    mask = &set;
    sigemptyset(mask);
    sigaddset(mask, SIGPROF);
  }

  for (;;) {
    uv__io_poll_prepare(loop, mask, delay);
    n = srv_event_wait(s->queue, s->batch, SRV_EVENT_BATCH, delay);
    uv__io_poll_check(loop, mask);
    if (n == SRV_ERR_INTR) {
      __posix_signal_dispatch_pending();
      return;
    }
    if (n < 0)
      abort();
    if (n || !measure || !timeout)
      break;
    measure = 0;
    delay = timeout;
    if (timeout > 0) {
      uint64_t elapsed = loop->time - start;
      if (elapsed >= (unsigned)timeout)
        return;
      delay -= elapsed;
    }
  }

  s->active = n;
  for (i = 0; i < n; i++) {
    struct srv_event* e = &s->batch[i];
    unsigned int fd = e->token;
    uv__io_t* w;
    unsigned int events;
    if (e->fd == SRV_WATCH_READY_FD) {
      uv__metrics_update_idle_time(loop);
      ready += uv__srvros_fs_dispatch(loop);
      continue;
    }
    if (e->fd == -1) {
      children = 1;
      continue;
    }
    if (e->fd < 0 || fd >= loop->nwatchers || !loop->watchers[fd])
      continue;
    w = loop->watchers[fd];
    events = (e->events & POLLNVAL) ? POLLERR :
        __posix_socket_poll_update(fd, w->pevents, e->events);
    events &= w->pevents | POLLERR | POLLHUP;
    if (!events)
      continue;
    if (w == &loop->signal_io_watcher)
      signals = 1;
    else {
      uv__metrics_update_idle_time(loop);
      uv__io_cb(loop, w, events);
    }
    ready++;
  }
  s->active = 0;
  uv__metrics_inc_events(loop, ready);
  if (measure)
    uv__metrics_inc_events_waiting(loop, ready);
  if (children && !uv__queue_empty(&loop->process_handles)) {
    uv__metrics_update_idle_time(loop);
    uv__wait_children(loop);
  }
  if (signals) {
    uv__metrics_update_idle_time(loop);
    uv__signal_event(loop, &loop->signal_io_watcher, POLLIN);
  }
}
