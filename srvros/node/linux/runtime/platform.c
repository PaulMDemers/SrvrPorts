/* SrvrOS hooks for the libuv bundled with Node. */
#include "uv.h"
#include "uv-common.h"
#include <arpa/inet.h>
#include <net/if.h>
#include <srvros/sys.h>
#include <srvros/ipv6.h>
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

  /* Keep names in the same allocation as the interface array. */
  struct in6_addr global, link;
  /* A tentative or duplicate Ethernet address does not disable loopback. */
  int have_link = srv_syscall3(SYS_NET_IPV6, SRV_IP6_ADDRESS, SRV_IP6_LINK,
                               (long) &link) == 0;
  int n = !have_link ? 3 :
          srv_syscall3(SYS_NET_IPV6, SRV_IP6_ADDRESS, SRV_IP6_PREFIX_ADDR,
                       (long) &global) == 0 ? 5 : 4;
  struct in6_addr second_link, second_global;
  unsigned char second_mac[16];
  int primary = n;
  if (!srv_syscall3(SYS_NET_IPV6, SRV_IP6_ADDRESS, SRV_IP6_ALT_MAC, (long) second_mac) &&
      !srv_syscall3(SYS_NET_IPV6, SRV_IP6_ADDRESS, SRV_IP6_LINK | SRV_IP6_ALT, (long) &second_link)) {
    n++;
    if (!srv_syscall3(SYS_NET_IPV6, SRV_IP6_ADDRESS, SRV_IP6_ALT_PREFIX, (long) &second_global))
      n++;
  }
  struct srv_alt_ipv4 alt;
  int v4 = n;
  if (!srv_syscall3(SYS_NET_IPV6, SRV_IP6_ADDRESS, SRV_IP4_ALT_INFO, (long) &alt) &&
      !srv_syscall3(SYS_NET_IPV6, SRV_IP6_ADDRESS, SRV_IP6_ALT_MAC, (long) second_mac))
    n++;
  item = uv__calloc(n, sizeof(*item) + IF_NAMESIZE);
  if (!item)
    return UV_ENOMEM;
  for (int slot = 0; slot < n; slot++) {
    int i = slot == v4 ? 7 : slot >= primary ? 5 + slot - primary : !have_link && slot > 0 ? slot + 1 : slot;
    item[slot].name = if_indextoname(i >= 5 ? 3 : i < 2 || i == 4 ? 1 : 2,
                                  (char*) (item + n) + slot * IF_NAMESIZE);
    if (!item[slot].name) {
      uv__free(item);
      return UV_ENODEV;
    }
    item[slot].is_internal = i == 2 || i == 3;
    if (!item[slot].is_internal)
      memcpy(item[slot].phys_addr, i >= 5 ? second_mac : status.local_mac, sizeof(item[slot].phys_addr));
    if (i == 0 || i == 2 || i == 7) {
      item[slot].address.address4.sin_family = AF_INET;
      item[slot].address.address4.sin_addr.s_addr = i == 7 ? alt.address : htonl(i ? INADDR_LOOPBACK : status.local_ip);
      item[slot].netmask.netmask4.sin_family = AF_INET;
      item[slot].netmask.netmask4.sin_addr.s_addr = i == 7 ? alt.mask : htonl(i ? 0xff000000u : 0xffffff00u);
    } else {
      struct sockaddr_in6* addr = &item[slot].address.address6;
      addr->sin6_family = AF_INET6;
      addr->sin6_scope_id = i == 1 ? 1 : i == 5 ? 3 : 0;
      if (i == 5) addr->sin6_addr = second_link;
      else if (i == 6) addr->sin6_addr = second_global;
      else if (i == 4) addr->sin6_addr = global;
      else if (i == 1) addr->sin6_addr = link;
      else if (srv_syscall3(SYS_NET_IPV6, SRV_IP6_ADDRESS,
                            SRV_IP6_LOOP, (long) &addr->sin6_addr) < 0) {
        uv__free(item);
        return UV_EIO;
      }
      item[slot].netmask.netmask6.sin6_family = AF_INET6;
      memset(&item[slot].netmask.netmask6.sin6_addr, 0xff, i == 3 ? 16 : 8);
    }
  }
  *addresses = item;
  *count = n;
  return 0;
}

/* proctitle.c updates argv. The kernel has no separate title setter. */
void uv__set_process_title(const char* title) {
  (void) title;
}
