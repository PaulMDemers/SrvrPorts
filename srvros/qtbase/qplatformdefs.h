#pragma once
#include "qglobal.h"
#include <unistd.h>
#include <dirent.h>
#include <fcntl.h>
#include <pthread.h>
#include <sys/mman.h>
#include <sys/time.h>
#include <sys/wait.h>
#include "../common/posix/qplatformdefs.h"

// The SrvrOS SDK has 64-bit file offsets without a separate open flag.
#undef QT_OPEN_LARGEFILE
#define QT_OPEN_LARGEFILE 0
