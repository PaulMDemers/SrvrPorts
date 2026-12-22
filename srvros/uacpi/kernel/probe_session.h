#pragma once

#include <stdbool.h>
#include <srvros/pro81_sleep_aml.h>
#include <uacpi/uacpi.h>

struct limine_memmap_response;

struct aml_pci_dword {
    uacpi_pci_address address;
    uacpi_size offset;
    uacpi_u32 value;
};

/* Live access belongs to the caller's isolated platform session. Table
 * mappings and ordinary probe accesses still use private snapshots. */
struct aml_live_ops {
    void *(*map)(uacpi_phys_addr, uacpi_size);
    bool (*mmio)(void *, unsigned, bool, uacpi_u64 *);
    bool (*io)(uacpi_io_addr, unsigned, bool, uacpi_u64 *);
    bool (*io_map)(uacpi_io_addr, uacpi_size);
    const struct aml_pci_dword *pci_snapshot;
};

bool aml_probe_open(void *rsdp, struct limine_memmap_response *map,
    const struct aml_live_ops *live);
bool aml_probe_clean(void);
bool aml_probe_close(void);
bool aml_probe_rearm(void);
uacpi_status aml_probe_execute_early_wake(const char *method, const uacpi_object_array *arguments,
    const char *notify_path, pro81_wake_trace_fn trace);
