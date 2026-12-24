/* Node has live worker threads. Set up the child through the SDK's
 * ordered spawn actions, never by forking or changing the parent's cwd. */
#include "uv.h"
#include "uv-common.h"
#include <errno.h>
#include <fcntl.h>
#include <spawn.h>
#include <string.h>
#include <unistd.h>

int uv__srvros_spawn(const uv_process_options_t* options, int count,
                     int (*pipes)[2], pid_t* pid) {
  posix_spawn_file_actions_t actions;
  int saved[POSIX_SPAWN_FILE_ACTIONS_MAX];
  int used = 0;
  int err;
  if (options->flags & (UV_PROCESS_DETACHED | UV_PROCESS_SETGID | UV_PROCESS_SETUID))
    return UV_ENOTSUP;
  if (count > POSIX_SPAWN_FILE_ACTIONS_MAX)
    return UV_E2BIG;
  err = posix_spawn_file_actions_init(&actions);
  if (err)
    return UV__ERR(err);
  if (options->cwd)
    err = posix_spawn_file_actions_addchdir(&actions, options->cwd);
  for (int i = 0; !err && i < count; i++) {
    int source = pipes[i][1];
    if (source < 0) {
      if (i < 3)
        err = posix_spawn_file_actions_addopen(&actions, i, "/dev/null",
                                               i ? O_WRONLY : O_RDONLY, 0);
      continue;
    }
    /* A preceding dup2 may overwrite this source, e.g. swapped stdout/stderr. */
    if (source < i) {
      source = fcntl(source, F_DUPFD_CLOEXEC, count);
      if (source < 0) {
        err = errno;
        break;
      }
      saved[used++] = source;
    }
    err = posix_spawn_file_actions_adddup2(&actions, source, i);
  }
  if (!err) {
    const char* file = options->file;
    if (strcmp(file, "/bin/sh") == 0)
      file = "/fat/bin/sh";
    err = posix_spawnp(pid, file, &actions, NULL, options->args, options->env);
  }
  while (used)
    close(saved[--used]);
  posix_spawn_file_actions_destroy(&actions);
  return err ? UV__ERR(err) : 0;
}
