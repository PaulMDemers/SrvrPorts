#pragma once

#include <stdbool.h>
#include <uacpi/types.h>

struct limine_memmap_response;

/* Live access belongs to the caller's isolated platform session. Table
 * mappings and ordinary probe accesses still use private snapshots. */
struct aml_live_ops {
    void *(*map)(uacpi_phys_addr, uacpi_size);
    bool (*mmio)(void *, unsigned, bool, uacpi_u64 *);
    bool (*io)(uacpi_io_addr, unsigned, bool, uacpi_u64 *);
    bool (*io_map)(uacpi_io_addr, uacpi_size);
};

bool aml_probe_open(void *rsdp, struct limine_memmap_response *map,
    const struct aml_live_ops *live);
bool aml_probe_clean(void);
bool aml_probe_close(void);
