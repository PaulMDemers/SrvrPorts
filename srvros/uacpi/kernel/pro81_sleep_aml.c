#include <limine.h>
#include <srvros/acpi.h>
#include <srvros/console.h>
#include <srvros/ec_transport.h>
#include <srvros/pci.h>
#include <srvros/pmm.h>
#include <srvros/pro81_sleep_aml.h>
#include <srvros/sha256.h>
#include <srvros/timer.h>
#include <srvros/vmm.h>
#include <uacpi/namespace.h>
#include <uacpi/opregion.h>
#include <uacpi/uacpi.h>
#include "../../../../kernel/src/arch/x86_64/io.h"
#include "probe_session.h"

extern int memcmp(const void *, const void *, size_t);

#define GNVS_BASE 0x8ad50e18u
#define IGD_BASE 0x8ad35018u
#define RCBA_BASE 0xfed1c000u
#define RCBA_PAGE (RCBA_BASE + 0x3000u)
#define RCBA_WINDOW 0xffffc001f6010000ull
#define RCBA_DISABLE_MASK 0x10000e80u
#define EC_PATH "\\_SB.PCI0.LPCB.EC"
#define LID_PATH "\\_SB.LID0"

enum aml_phase { AML_NONE, AML_LOAD, AML_POLICY, AML_REGISTER, AML_ARM, AML_PREPARE, AML_WAKE, AML_DISARM };
static struct {
    enum aml_phase phase;
    pro81_wake_trace_fn access_trace;
    struct ec_transport transport;
    uacpi_namespace_node *ec;
    const struct pci_device *lpc, *gpu;
    uint32_t *global_lock;
    volatile uint8_t *gnvs, *igd;
    uint16_t osys;
    uint8_t gpio;
    bool mapped, opened, registered, lid_written, sleep_written, gpio_written, post_written;
    bool active_lid, lid_originally_enabled, osys_written;
    unsigned wake_disable_writes;
} sleep_aml;
static bool sleep_aml_poisoned;

static void trace_wake_access(enum pro81_wake_checkpoint checkpoint) {
    if (sleep_aml.access_trace) sleep_aml.access_trace(checkpoint);
}

static uint64_t nvs_read(const volatile uint8_t *base, unsigned width) {
    uint64_t value = 0;
    for (unsigned i = 0; i < width; i++) value |= (uint64_t)base[i] << (8 * i);
    return value;
}

static void nvs_write(volatile uint8_t *base, unsigned width, uint64_t value) {
    for (unsigned i = 0; i < width; i++) base[i] = value >> (8 * i);
}

static bool range_is_nvs(const struct limine_memmap_response *map, uint64_t address, uint64_t size) {
    uint64_t first, last;
    for (uint64_t i = 0; i < map->entry_count; i++) {
        const struct limine_memmap_entry *entry = map->entries[i];
        if (entry->type == LIMINE_MEMMAP_ACPI_NVS && address >= entry->base && size <= entry->length &&
            address - entry->base <= entry->length - size)
            return vmm_virt_to_phys((uintptr_t)pmm_phys_to_virt(address), &first) && first == address &&
                vmm_virt_to_phys((uintptr_t)pmm_phys_to_virt(address + size - 1), &last) &&
                last == address + size - 1;
    }
    return false;
}

static bool firmware_table(const char *signature, size_t size, const uint8_t expected[32]) {
    for (uint64_t i = 0; i < acpi_table_count(); i++) {
        const struct acpi_table_info *table = acpi_table_at(i);
        if (memcmp(table->signature, signature, 4)) continue;
        uint8_t digest[32];
        if (table->length != size) return false;
        sha256_digest(pmm_phys_to_virt(table->physical_address), size, digest);
        return !memcmp(digest, expected, sizeof digest);
    }
    return false;
}

static bool firmware_matches(void) {
    /* Exact DSDT and ECDT from Mac-94245B3640C91C81. The interpreter also
     * checks the full captured SSDT set before executing module-level AML. */
    static const uint8_t dsdt[] = {
        0x96,0x6c,0x85,0x02,0xe3,0xec,0xd0,0x34,0xb2,0x88,0x08,0x51,0x96,0xaa,0x64,0xe8,
        0x31,0x60,0xa4,0x53,0x6e,0xbb,0x5b,0xbe,0x54,0x50,0x02,0xf6,0x59,0xbb,0x9a,0x30,
    };
    static const uint8_t ecdt[] = {
        0x48,0xd7,0x5d,0xa5,0x54,0xdc,0x61,0x5c,0xe7,0x0f,0xd6,0x0a,0xc6,0xab,0x40,0x21,
        0xb0,0x51,0xea,0x0a,0xfc,0x3a,0xbf,0x9a,0xe8,0x4e,0xd5,0x69,0x4a,0x36,0x00,0x4e,
    };
    if (!firmware_table("DSDT", 0x6f12, dsdt) || !firmware_table("ECDT", 0x53, ecdt)) return false;
    /* Fold independently hashed SSDTs as a set, since firmware table
     * discovery need not use the same order as the Linux capture. */
    static const uint8_t ssdt_set[32] = {
        0x43, 0x9a, 0x57, 0x8d, 0x92, 0xf6, 0x40, 0x70, 0xf6, 0xbc, 0x47, 0x54, 0x71, 0x5b, 0x9f, 0x17,
        0x54, 0x53, 0xa6, 0xce, 0xfa, 0xc2, 0x56, 0xeb, 0x10, 0xe4, 0xac, 0x30, 0x29, 0x64, 0x9e, 0x1e,
    };
    uint8_t combined[32] = {0};
    unsigned count = 0;
    for (uint64_t i = 0; i < acpi_table_count(); i++) {
        const struct acpi_table_info *table = acpi_table_at(i);
        if (memcmp(table->signature, "SSDT", 4)) continue;
        /* This Mac's captured SSDT set includes a header-only table. */
        if (table->length < 36 || table->length > 65536 || ++count > 9) return false;
        uint8_t digest[32];
        sha256_digest(pmm_phys_to_virt(table->physical_address), table->length, digest);
        for (unsigned j = 0; j < sizeof digest; j++) combined[j] ^= digest[j];
    }
    return count == 9 && !memcmp(combined, ssdt_set, sizeof combined);
}

static bool lpc_matches(void) {
    return pci_read_config32(sleep_aml.lpc, 0) == 0x1c498086 &&
        pci_read_config32(sleep_aml.lpc, 0xf0) == (RCBA_BASE | 1) &&
        pci_read_config32(sleep_aml.lpc, 0x48) == 0x501 &&
        (pci_read_config16(sleep_aml.lpc, 0x4c) & 0x10) &&
        (pci_read_config16(sleep_aml.lpc, 0x82) & 0x0800);
}

static bool igd_matches(void) {
    if (pci_read_config32(sleep_aml.gpu, 0) != 0x01268086 ||
        pci_read_config32(sleep_aml.gpu, 0xfc) != IGD_BASE) return false;
    return nvs_read(sleep_aml.gnvs + 0xaa, 4) == IGD_BASE &&
        !memcmp((const void *)sleep_aml.igd, "IntelGraphicsMem", 16) &&
        nvs_read(sleep_aml.igd + 16, 4) == 8;
}

static void *sleep_map(uacpi_phys_addr base, uacpi_size length) {
    if (base == GNVS_BASE && length == 0x173) return (void *)sleep_aml.gnvs;
    if (base == IGD_BASE && length == 0x2000) return (void *)sleep_aml.igd;
    /* uACPI uses the returned address for offset arithmetic. Only the
     * 0x3000 page is mapped and sleep_mmio gates the individual access. */
    if (base == RCBA_BASE && length == 0x4000) return (void *)(RCBA_WINDOW - 0x3000);
    return NULL;
}

static bool sleep_mmio(void *pointer, unsigned width, bool write, uacpi_u64 *value) {
    uintptr_t address = (uintptr_t)pointer;
    uintptr_t offset = address - (uintptr_t)sleep_aml.gnvs;
    enum aml_phase phase = sleep_aml.phase;
    if (address == RCBA_WINDOW + 0x418 && width == 4 && phase == AML_WAKE) {
        volatile uint32_t *reg = pointer;
        trace_wake_access(PRO81_WAK_RCBA_READ);
        uint32_t previous = *reg;
        if (previous == UINT32_MAX) return false;
        if (!write) {
            *value = previous;
            return true;
        }
        if (((previous ^ *value) & ~RCBA_DISABLE_MASK) || ((previous & RCBA_DISABLE_MASK) & ~*value)) return false;
        trace_wake_access(PRO81_WAK_RCBA_WRITE);
        *reg = (uint32_t)*value;
        sleep_aml.wake_disable_writes++;
        trace_wake_access(PRO81_WAK_RCBA_READBACK);
        return *reg == *value;
    }
    /* PNOT reads the firmware's processor count during _WAK. */
    if (offset == 0x29 && width == 1 && !write && phase == AML_WAKE) {
        trace_wake_access(PRO81_WAK_GNVS_TCNT_READ);
        *value = nvs_read(pointer, 1);
        console_printf("pro81-s3-aml: wak tcnt=%u\n", (uint64_t)*value);
        return true;
    }
    if (!write && offset >= 0xaa && offset < 0xae && width <= 0xae - offset &&
        (phase == AML_LOAD || phase == AML_REGISTER || phase == AML_WAKE)) {
        /* ASLB matched GNVS, the graphics PCI register and the NVS header.
         * Return only the validated address while AML defines its regions. */
        trace_wake_access(PRO81_WAK_GNVS_ASLB_READ);
        *value = (uint64_t)IGD_BASE >> (8 * (offset - 0xaa));
        return true;
    }
    bool policy = offset < 2 && width <= 2 - offset && (phase == AML_POLICY || !write);
    bool post = offset >= 0xb && offset < 0xf && width <= 0xf - offset &&
        (phase == AML_PREPARE || phase == AML_WAKE);
    bool lid_power = (offset == 0xf || offset == 0x10) && width == 1 &&
        (phase == AML_REGISTER || phase == AML_WAKE);
    uintptr_t igd_offset = address - (uintptr_t)sleep_aml.igd;
    bool clid = igd_offset >= 0x1ac && igd_offset < 0x1b0 && width <= 0x1b0 - igd_offset &&
        (phase == AML_REGISTER || phase == AML_WAKE);
    if (!(policy || post || lid_power || clid)) return false;
    if (clid) trace_wake_access(PRO81_WAK_GRAPHICS_LID_ACCESS);
    else if (policy) trace_wake_access(PRO81_WAK_GNVS_OSYS_READ); /* Writes require AML_POLICY. */
    else if (post) trace_wake_access(write ? PRO81_WAK_GNVS_P80D_WRITE : PRO81_WAK_GNVS_P80D_READ);
    else if (offset == 0xf) trace_wake_access(write ? PRO81_WAK_GNVS_LIDS_WRITE : PRO81_WAK_GNVS_LIDS_READ);
    else trace_wake_access(write ? PRO81_WAK_GNVS_PWRS_WRITE : PRO81_WAK_GNVS_PWRS_READ);
    if (write) {
        if (policy) sleep_aml.osys_written = true;
        nvs_write(pointer, width, *value);
    } else {
        *value = nvs_read(pointer, width);
    }
    return true;
}

static bool sleep_io_map(uacpi_io_addr base, uacpi_size length) {
    return (base == 0x80 && length == 4) || (base == 0x500 && length == 0x64);
}

static bool sleep_io(uacpi_io_addr port, unsigned width, bool write, uacpi_u64 *value) {
    if (port == 0x80 && width == 4 && write &&
        ((sleep_aml.phase == AML_PREPARE && *value == 3) || (sleep_aml.phase == AML_WAKE && !*value))) {
        trace_wake_access(PRO81_WAK_POST_WRITE);
        outl(0x80, (uint32_t)*value);
        sleep_aml.post_written = true;
        return true;
    }
    if (port != 0x50e || width != 1 || sleep_aml.phase != AML_PREPARE) return false;
    uint8_t previous = inb(0x50e);
    if (!write) {
        *value = previous;
        return true;
    }
    if (*value != (previous | 0x40u)) return false;
    outb(0x50e, (uint8_t)*value);
    sleep_aml.gpio_written = true;
    return (inb(0x50e) & 0x40) != 0;
}

static struct aml_pci_dword smbus_bar = {
    .address = {.bus = 0, .device = 31, .function = 3},
    .offset = 0x20,
};

static const struct aml_live_ops sleep_ops = {
    .map = sleep_map, .mmio = sleep_mmio, .io = sleep_io, .io_map = sleep_io_map,
    .pci_snapshot = &smbus_bar,
};

static uint8_t ec_status(void *context) { (void)context;return inb(0x66); }
static uint8_t ec_read(void *context) { (void)context;return inb(0x62); }
static void ec_command(void *context, uint8_t value) { (void)context;outb(0x66, value); }
static void ec_data(void *context, uint8_t value) { (void)context;outb(0x62, value); }

static bool ec_transfer(bool write, uint8_t address, uint8_t *value) {
    struct ec_transport *transport = &sleep_aml.transport;
    if (!ec_transport_begin(transport, write, address, *value, timer_monotonic_us(), 100000)) return false;
    int status;
    while (!(status = ec_transport_poll(transport, timer_monotonic_us()))) {
        if (!timer_delay_us(10)) {
            ec_transport_cancel(transport);
            return false;
        }
    }
    if (status != 1) return false;
    if (!write) *value = transport->result;
    return true;
}

static uacpi_status sleep_ec(uacpi_region_op op, uacpi_handle data) {
    if (op == UACPI_REGION_OP_ATTACH) {
        uacpi_region_attach_data *attach = data;
        if (attach->generic_info.base != 0 || attach->generic_info.length != 0xff) return UACPI_STATUS_DENIED;
        attach->out_region_context = &sleep_aml;
        return UACPI_STATUS_OK;
    }
    if (op == UACPI_REGION_OP_DETACH) return UACPI_STATUS_OK;
    uacpi_region_rw_data *rw = data;
    if ((op != UACPI_REGION_OP_READ && op != UACPI_REGION_OP_WRITE) ||
        rw->region_context != &sleep_aml || rw->byte_width != 1) return UACPI_STATUS_DENIED;
    enum aml_phase phase = sleep_aml.phase;
    bool write = op == UACPI_REGION_OP_WRITE;
    bool lid = (phase == AML_ARM || phase == AML_DISARM) && (rw->offset == 2 || rw->offset == 0x68);
    bool state = rw->offset == 0x10 && (phase == AML_REGISTER || phase == AML_PREPARE || phase == AML_WAKE);
    bool status = !write && (rw->offset == 4 ||
        ((phase == AML_REGISTER || phase == AML_WAKE) && (rw->offset == 1 || rw->offset == 0x60)));
    if (!(lid || state || status) || (state && write && rw->value != (phase == AML_PREPARE ? 3u : 0u)))
        return UACPI_STATUS_DENIED;
    uint8_t value = rw->value;
    if (lid && write) {
        uint8_t previous = 0;
        if (!ec_transfer(false, rw->offset, &previous) ||
            value != ((previous & ~1u) | (phase == AML_ARM))) return UACPI_STATUS_DENIED;
        if (phase == AML_ARM) sleep_aml.lid_originally_enabled = (previous & 1) != 0;
        if (phase == AML_DISARM && sleep_aml.lid_originally_enabled) value |= 1;
    }
    trace_wake_access(write ? PRO81_WAK_EC_STATE_WRITE : PRO81_WAK_EC_READ);
    if (!ec_transfer(write, rw->offset, &value)) return UACPI_STATUS_DENIED;
    if (!write) rw->value = value;
    else {
        uint8_t actual = 0;
        trace_wake_access(PRO81_WAK_EC_STATE_READBACK);
        if (!ec_transfer(false, rw->offset, &actual) || (actual & (lid ? 1u : 0xffu)) != (value & (lid ? 1u : 0xffu)))
            return UACPI_STATUS_DENIED;
        if (lid) sleep_aml.lid_written = true;
        if (state) sleep_aml.sleep_written = true;
    }
    return UACPI_STATUS_OK;
}

static bool lock_acpi(void) {
    uint32_t old;
    for (unsigned attempt = 0; attempt < 1000; attempt++) {
        old = __atomic_load_n(sleep_aml.global_lock, __ATOMIC_ACQUIRE);
        if (!(old & 2) && __atomic_compare_exchange_n(sleep_aml.global_lock, &old, (old & ~1u) | 2,
            false, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) return true;
        /* Only wait for firmware ownership. This boot has no Global Lock
         * SCI handler to receive a notification for a pending request. */
        if (!timer_delay_us(50)) break;
    }
    console_printf("pro81-s3-aml: global lock unavailable value=%x\n",(uint64_t)old);
    return false;
}

static void unlock_acpi(void) {
    uint32_t old = __atomic_fetch_and(sleep_aml.global_lock, ~3u, __ATOMIC_RELEASE);
    if (old & 1) outw(0x404, (inw(0x404) & ~0x2000u) | 4);
}

static bool evaluate_sleep_method(enum aml_phase phase, const char *method, int argument,
    pro81_wake_trace_fn trace) {
    if (trace) trace(PRO81_WAK_LOCK_WAIT);
    if (!lock_acpi()) {
        console_printf("pro81-s3-aml: method=%s refused before execution\n",method);
        return false;
    }
    sleep_aml.phase = phase;
    uacpi_object *object = argument >= 0 ? uacpi_object_create_integer(argument) : NULL;
    uacpi_object_array arguments = {&object, 1};
    uacpi_status result = UACPI_STATUS_OUT_OF_MEMORY;
    if (argument < 0 || object) {
        if (trace) trace(PRO81_WAK_AML_ENTERED);
        sleep_aml.access_trace = trace;
        result = phase == AML_WAKE
            ? aml_probe_execute_early_wake(method, &arguments, "\\_PR.CPU0", trace)
            : uacpi_execute(NULL, method, object ? &arguments : NULL);
        sleep_aml.access_trace = NULL;
        if (trace) trace(PRO81_WAK_AML_RETURNED);
    }
    if (object) uacpi_object_unref(object);
    sleep_aml.phase = AML_NONE;
    unlock_acpi();
    if (trace) trace(PRO81_WAK_LOCK_RELEASED);
    console_printf("pro81-s3-aml: method=%s status=%s\n", method, uacpi_status_to_string(result));
    return result == UACPI_STATUS_OK && aml_probe_clean();
}

bool pro81_sleep_aml_open(void *rsdp, const struct limine_memmap_response *map, uint64_t facs) {
    if (sleep_aml_poisoned || sleep_aml.mapped || sleep_aml.opened) {
        console_write("pro81-s3-aml: refused uncleared prior session\n");
        return false;
    }
    if (!rsdp || !map || !facs || !firmware_matches()) {
        console_write("pro81-s3-aml: refused firmware table profile\n");
        return false;
    }
    const struct pci_device *smbus = NULL;
    for (uint64_t i = 0; i < pci_device_count(); i++) {
        const struct pci_device *device = pci_device_at(i);
        if (device->bus || device->vendor_id != 0x8086) continue;
        if (!device->function && device->device == 31 && device->device_id == 0x1c49) sleep_aml.lpc = device;
        if (!device->function && device->device == 2 && device->device_id == 0x0126) sleep_aml.gpu = device;
        if (device->function == 3 && device->device == 31 && device->device_id == 0x1c22 &&
            device->class_code == 0x0c && device->subclass == 5) smbus = device;
    }
    if (!smbus) {
        console_write("pro81-s3-aml: refused SMBus PCI identity\n");
        return false;
    }
    /* Apple reads SMB_BASE in module-level AML. Its SMBus I/O region
     * remains inaccessible throughout this trial. */
    smbus_bar.value = pci_read_config32(smbus, smbus_bar.offset);
    if ((smbus_bar.value & 0xffff0001u) != 1 || !(smbus_bar.value & 0xffe0u)) {
        console_printf("pro81-s3-aml: refused SMBus BAR value=%x\n", (uint64_t)smbus_bar.value);
        return false;
    }
    if (!sleep_aml.lpc || !sleep_aml.gpu || !range_is_nvs(map, GNVS_BASE, 0x173) ||
        !range_is_nvs(map, IGD_BASE, 0x2000)) {
        console_write("pro81-s3-aml: refused GNVS/IGD mapping\n");
        return false;
    }
    sleep_aml.gnvs = pmm_phys_to_virt(GNVS_BASE);
    sleep_aml.igd = pmm_phys_to_virt(IGD_BASE);
    sleep_aml.global_lock = pmm_phys_to_virt(facs + 16);
    if (!lpc_matches() || !igd_matches() || (inb(0x66) & 3) ||
        !vmm_map_page(RCBA_WINDOW, RCBA_PAGE, VMM_PAGE_WRITABLE | VMM_PAGE_CACHE_DISABLE | VMM_PAGE_NO_EXECUTE)) {
        console_printf("pro81-s3-aml: refused hardware regions lpc=%u igd=%u ec_status=%x\n",
            (uint64_t)lpc_matches(), (uint64_t)igd_matches(), (uint64_t)inb(0x66));
        return false;
    }
    sleep_aml.mapped = true;
    sleep_aml.osys = nvs_read(sleep_aml.gnvs, 2);
    sleep_aml.gpio = inb(0x50e);
    ec_transport_init(&sleep_aml.transport, (struct ec_io){NULL, ec_status, ec_read, ec_command, ec_data});
    sleep_aml.phase = AML_LOAD;
    sleep_aml.opened = aml_probe_open(rsdp, (struct limine_memmap_response *)map, &sleep_ops);
    sleep_aml.phase = AML_NONE;
    if (!sleep_aml.opened) {
        console_write("pro81-s3-aml: namespace admission failed\n");
        return false;
    }
    if (!evaluate_sleep_method(AML_POLICY, "\\PINI", -1, NULL)) return false;
    if (nvs_read(sleep_aml.gnvs, 2) != 0x2710 ||
        uacpi_namespace_node_find(NULL, EC_PATH, &sleep_aml.ec) || !lock_acpi()) return false;
    sleep_aml.phase = AML_REGISTER;
    uacpi_status result = uacpi_install_address_space_handler(sleep_aml.ec,
        UACPI_ADDRESS_SPACE_EMBEDDED_CONTROLLER, sleep_ec, &sleep_aml);
    sleep_aml.phase = AML_NONE;
    unlock_acpi();
    sleep_aml.registered = result == UACPI_STATUS_OK;
    console_printf("pro81-s3-aml: ec_reg=%s ec_state_written=%u\n",
        uacpi_status_to_string(result), (uint64_t)sleep_aml.sleep_written);
    return sleep_aml.registered && sleep_aml.sleep_written && aml_probe_clean();
}

bool pro81_sleep_aml_lid(bool enable) {
    sleep_aml.lid_written = false;
    if (!sleep_aml.registered || !lpc_matches()) return false;
    if (enable) sleep_aml.active_lid = true;
    bool result = evaluate_sleep_method(enable ? AML_ARM : AML_DISARM, LID_PATH "._PSW", enable, NULL) &&
        sleep_aml.lid_written;
    if (!enable && result) sleep_aml.active_lid = false;
    return result;
}

bool pro81_sleep_aml_prepare(void) {
    sleep_aml.sleep_written = sleep_aml.post_written = false;
    bool ran = evaluate_sleep_method(AML_PREPARE, "\\_PTS", 3, NULL);
    console_printf("pro81-s3-aml: pts ec=%u gpio=%u post=%u\n",
        (uint64_t)sleep_aml.sleep_written, (uint64_t)sleep_aml.gpio_written, (uint64_t)sleep_aml.post_written);
    return ran && sleep_aml.sleep_written && sleep_aml.gpio_written && sleep_aml.post_written;
}

bool pro81_sleep_aml_wake(pro81_wake_trace_fn trace) {
    sleep_aml.sleep_written = sleep_aml.post_written = false;
    if (trace) trace(PRO81_WAK_HARDWARE_CHECK);
    if (!lpc_matches()) {
        if (trace) trace(PRO81_WAK_HARDWARE_REFUSED);
        console_write("pro81-s3-aml: wake LPC check refused\n");
        return false;
    }
    if (!igd_matches()) {
        if (trace) trace(PRO81_WAK_HARDWARE_REFUSED);
        console_write("pro81-s3-aml: wake graphics check refused\n");
        return false;
    }
    bool ran = evaluate_sleep_method(AML_WAKE, "\\_WAK", 3, trace);
    console_printf("pro81-s3-aml: wak ec=%u chipset_writes=%u post=%u\n",
        (uint64_t)sleep_aml.sleep_written, (uint64_t)sleep_aml.wake_disable_writes, (uint64_t)sleep_aml.post_written);
    return ran && sleep_aml.sleep_written && sleep_aml.wake_disable_writes == 5 && sleep_aml.post_written;
}

bool pro81_sleep_aml_close(void) {
    bool restored = !sleep_aml.active_lid || pro81_sleep_aml_lid(false);
    /* A refused _WAK can stop before reaching ECSS. Reclaim only the
     * sleep-state byte this session would have changed. */
    if (sleep_aml.registered) {
        bool state_restored = false;
        if (lpc_matches() && lock_acpi()) {
            uint8_t state = 0;
            state_restored = ec_transfer(false, 0x10, &state);
            if (state_restored && state == 3) {
                state = 0;
                state_restored = ec_transfer(true, 0x10, &state) && ec_transfer(false, 0x10, &state);
            }
            state_restored = state_restored && state == 0;
            unlock_acpi();
        }
        restored = restored && state_restored;
    }
    if (sleep_aml.registered) {
        bool locked = lock_acpi();
        uacpi_status status = locked ? uacpi_uninstall_address_space_handler(sleep_aml.ec,
            UACPI_ADDRESS_SPACE_EMBEDDED_CONTROLLER, sleep_ec) : UACPI_STATUS_DENIED;
        if (locked) unlock_acpi();
        restored = restored && status == UACPI_STATUS_OK;
    }
    if (sleep_aml.opened) restored = aml_probe_close() && restored;
    if (!sleep_aml.mapped) return restored;
    if (sleep_aml.gpio_written) {
        uint8_t previous = inb(0x50e);
        outb(0x50e, (previous & ~0x40u) | (sleep_aml.gpio & 0x40u));
        restored = ((inb(0x50e) ^ sleep_aml.gpio) & 0x40) == 0 && restored;
    }
    if (sleep_aml.osys_written) {
        bool locked = lock_acpi();
        if (locked) {
            nvs_write(sleep_aml.gnvs, 2, sleep_aml.osys);
            restored = nvs_read(sleep_aml.gnvs, 2) == sleep_aml.osys && restored;
            unlock_acpi();
        } else {
            restored = false;
        }
    }
    uint64_t address = 0;
    bool unmapped = vmm_unmap_page(RCBA_WINDOW, &address) && address == RCBA_PAGE;
    bool clean = restored && unmapped;
    if (sleep_aml.opened) {
        clean = clean && aml_probe_rearm();
        console_printf("pro81-s3-aml: session_rearmed=%u\n", (uint64_t)clean);
    }
    sleep_aml_poisoned = !clean;
    if (clean) sleep_aml = (typeof(sleep_aml)){0};
    return clean;
}
