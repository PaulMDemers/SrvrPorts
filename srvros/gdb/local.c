/* File-only x86-64 profile for GNU GDB. GPL-3.0-or-later. */
#include "defs.h"
#include "remote.h"
#include <string.h>
#include <unistd.h>

const char version[] = "7.6.2";
const char host_name[] = "x86_64-srvros";
const char target_name[] = "x86_64-elf";
const char *const xml_builtin[][2] = {{0, 0}};

/* Paired with GDB's bundled minimal termcap implementation. */
#ifdef __linux__
char PC, *BC, *UP;
#endif

int
gdb_pipe (int pair[2])
{
  return pipe (pair);
}

/* Only local files are available. Reject remote: filenames explicitly. */
bfd *
remote_bfd_open (const char *file, const char *target)
{
  error ("Remote files are unavailable on SrvrOS.");
}

int
remote_register_number_and_offset (struct gdbarch *arch, int regnum,
                                   int *number, int *offset)
{
  *number = *offset = -1;
  return 0;
}

/* No remote target to register XML with. */
void
register_remote_support_xml (const char *name)
{
}
