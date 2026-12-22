/* Fixed configuration for GNU nano 8.4, SrvrOS byte-oriented terminal. */
#define HAVE_LIMITS_H 1
#define HAVE_SYS_IOCTL_H 1
#define HAVE_TERMIOS_H 1
#define NANO_TINY 1
#define VERSION "8.4"
#define NANO_REG_EXTENDED REG_EXTENDED
#define _GNU_SOURCE 1
/* Neither the guest nor the host PTY fixture is a Linux virtual console.
   The guest TinyCC otherwise enables Linux-specific virtual tty ioctls. */
#undef __linux__
#ifdef __srvros__
/* The tty has neither extended processing nor software flow control. */
#define IEXTEN 0
#define IXON 0
#define P_tmpdir "/tmp"
#endif
#define PACKAGE_STRING "GNU nano 8.4"
