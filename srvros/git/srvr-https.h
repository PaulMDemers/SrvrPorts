#ifndef SRVR_HTTPS_H
#define SRVR_HTTPS_H

extern int srvr_pack_fd;
int srvr_pack_revision(char *line, size_t size);
int srvr_submodule(int argc, const char **argv, const char *prefix, struct repository *repo);
extern char *srvr_pack_path;
extern off_t srvr_pack_size;
struct odb_stream;
int srvr_checkout(const char *path, unsigned mode, struct odb_stream *st,
                  const char *data, size_t len);
#endif
