#ifndef SRVROS_GSED_PROFILE_H
#define SRVROS_GSED_PROFILE_H

#include <stddef.h>

#define GSED_COMMAND_LIMIT 16
#define GSED_PATTERN_LIMIT (256 * 1024)

void gsed_runtime_init(void);
void gsed_checkpoint(void);
void gsed_poll(void);
void gsed_substitution_progress(void);
void gsed_heap_report(void);
void gsed_write_stdout(const void *buffer, size_t length);

#endif
