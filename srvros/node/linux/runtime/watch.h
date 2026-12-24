#ifndef SRVROS_UV_WATCH_H
#define SRVROS_UV_WATCH_H

#define SRVROS_WATCH_BUCKETS 256
struct file_watch;
struct event_state {
  long queue;
  struct file_watch* watches;
  struct file_watch* index[SRVROS_WATCH_BUCKETS];
  int native[FD_SETSIZE];
  struct srv_event batch[SRV_EVENT_BATCH];
  unsigned int active;
};

static inline struct event_state* state(uv_loop_t* loop) {
  return (struct event_state*)loop->poll_fds;
}

unsigned int uv__srvros_fs_dispatch(uv_loop_t* loop);
#endif
