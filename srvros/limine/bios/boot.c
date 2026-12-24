/* Direct boot for the SrvrOS BIOS CD. Use Limine's parser and protocol
 * loader with the first configured entry and serial diagnostics. */
#include <lib/config.h>
#include <lib/term.h>
#include <lib/misc.h>
#include <lib/libc.h>
#include <drivers/serial.h>
#include <sys/idt.h>
#include <sys/lapic.h>
#include <protos/limine.h>
#include <config.h>

int term_backend, current_video_mode;

void term_fallback(void) { term_backend = FALLBACK; }
void term_notready(void) { term_backend = _NOT_READY; }

int popcount64(uint64_t n) {
    int count = 0;
    while (n) {
        n &= n-1;
        count++;
    }
    return count;
}

noreturn void stage3_common(void) {
    serial_baudrate = 115200;
    serial = true;
    hash_mismatch_panic = true;
    print("Limine " LIMINE_VERSION " BIOS source build\n");
    init_flush_irqs();
    init_io_apics();
    volume_iterate_parts(boot_volume,
        if (!init_config_disk(_PART)) {
            boot_volume = _PART;
            break;
        }
    );
    if (!menu_tree || !menu_tree->body) panic(false, "Missing boot entry");
    char *config = menu_tree->body;
    char *proto = config_get_value(config, 0, "PROTOCOL");
    if (!proto || strcmp(proto, "limine")) panic(false, "Invalid boot entry");
    char *args = config_get_value(config, 0, "CMDLINE");
    if (!args) panic(false, "No cmdline");
    /* config_get_value reuses one buffer across lookups. */
    args = strdup(args);
    limine_load(config, args);
}
