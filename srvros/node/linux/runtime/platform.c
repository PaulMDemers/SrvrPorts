/* SrvrOS hooks for the libuv bundled with Node. */
#include "uv.h"
#include "uv-common.h"
#include <arpa/inet.h>
#include <net/if.h>
#include <srvros/sys.h>
#include <srvros/path_limits.h>
#include <string.h>
#include <stdlib.h>
#include <limits.h>

int uv_exepath(char* buffer, size_t* size) {
  char path[SRV_PATH_MAX];
  if (buffer == NULL || size == NULL || *size == 0)
    return UV_EINVAL;
  long length = srv_exepath(path, sizeof(path));
  if (length < 0)
    return UV_EIO;
  *size = (size_t) length < *size ? (size_t) length : *size - 1;
  memcpy(buffer, path, *size);
  buffer[*size] = '\0';
  return 0;
}

int uv_uptime(double* uptime) {
  *uptime = uv_hrtime() / 1e9;
  return 0;
}

int uv_resident_set_memory(size_t* rss) {
  struct srv_process_info info;
  if (srv_proc_list(SRV_PROC_LIST_BY_PID | srv_getpid(), &info) <= 0)
    return UV_EIO;
  /* SrvrOS reports private mapped pages and has no swap. */
  *rss = info.user_mapped_bytes;
  return 0;
}

uint64_t uv_get_constrained_memory(void) {
  return 0; /* No cgroup limit. */
}

uint64_t uv_get_available_memory(void) {
  return uv_get_free_memory();
}

void uv_loadavg(double avg[3]) {
  if (getloadavg(avg, 3) != 3)
    avg[0] = avg[1] = avg[2] = 0;
}

int uv_cpu_info(uv_cpu_info_t** cpus, int* count) {
  struct srv_cpu_stats stats;
  uv_cpu_info_t* items;
  unsigned int online;
  unsigned int i;
  long rc;

  *cpus = NULL;
  *count = 0;
  rc = srv_cpu_stats(0, &stats);
  if (rc < 0)
    return UV__ERR(-rc);
  online = stats.online;
  if (!online || online > INT_MAX)
    return UV_EIO;
  items = uv__calloc(online, sizeof(*items));
  if (!items)
    return UV_ENOMEM;
  for (i = 0; i < online; i++) {
    if (i && (rc = srv_cpu_stats(i, &stats)) < 0) {
      uv_free_cpu_info(items, i);
      return UV__ERR(-rc);
    }
    items[i].model = uv__strdup(stats.model);
    if (!items[i].model) {
      uv_free_cpu_info(items, i);
      return UV_ENOMEM;
    }
    items[i].speed = stats.base_mhz;
    items[i].cpu_times.user = stats.user_us / 1000;
    items[i].cpu_times.nice = stats.nice_us / 1000;
    items[i].cpu_times.sys = stats.system_us / 1000;
    items[i].cpu_times.idle = stats.idle_us / 1000;
  }
  *cpus = items;
  *count = online;
  return 0;
}

int uv_interface_addresses(uv_interface_address_t** addresses, int* count) {
  struct srv_net_status_info status;
  uv_interface_address_t* item;
  *addresses = NULL;
  *count = 0;
  if (srv_net_status_info(&status) < 0)
    return UV_EIO;
  if (!status.initialized || !status.local_ip)
    return 0;

  /* The SDK exposes one IPv4 link. uv_free_interface_addresses frees
   * the result in one call, so store the name after the record. */
  item = uv__calloc(1, sizeof(*item) + IF_NAMESIZE);
  if (!item)
    return UV_ENOMEM;
  item->name = if_indextoname(1, (char*) (item + 1));
  if (!item->name) {
    uv__free(item);
    return UV_ENODEV;
  }
  memcpy(item->phys_addr, status.local_mac, sizeof(item->phys_addr));
  item->address.address4.sin_family = AF_INET;
  item->address.address4.sin_addr.s_addr = htonl(status.local_ip);
  item->netmask.netmask4.sin_family = AF_INET;
  /* Match the fixed ipv4_link_mask in kernel/src/net.c. */
  item->netmask.netmask4.sin_addr.s_addr = htonl(0xffffff00u);
  *addresses = item;
  *count = 1;
  return 0;
}

/* proctitle.c updates argv. The kernel has no separate title setter. */
void uv__set_process_title(const char* title) {
  (void) title;
}
