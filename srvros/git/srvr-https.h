#ifndef SRVR_HTTPS_H
#define SRVR_HTTPS_H

extern int srvr_pack_fd;
ssize_t srvr_pack_read(void *data, size_t size);
size_t srvr_pack_remaining(void);
void srvr_pack_limit(unsigned long size);
int srvr_pack_revision(char *line, size_t size);
ssize_t srvr_pack_pread(void *buf, size_t count, off_t offset);
int srvr_submodule(int argc, const char **argv, const char *prefix, struct repository *repo);
void srvr_pack_write(int fd, const void *buf, size_t length);
void srvr_pack_publish(const char *path);
#endif
