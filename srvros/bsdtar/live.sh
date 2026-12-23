set -e
cc=cc
patch -p1 -i "$1/srvros.patch"
cp "$1/config.h" config.h
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t0.o libarchive/archive_acl.c libarchive/archive_check_magic.c libarchive/archive_crc32.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t3.o libarchive/archive_entry.c libarchive/archive_entry_copy_stat.c libarchive/archive_entry_link_resolver.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t6.o libarchive/archive_entry_sparse.c libarchive/archive_entry_strmode.c libarchive/archive_entry_xattr.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t9.o libarchive/archive_match.c libarchive/archive_options.c libarchive/archive_parse_date.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t12.o libarchive/archive_pathmatch.c libarchive/archive_rb.c libarchive/archive_read.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t15.o libarchive/archive_read_add_passphrase.c libarchive/archive_read_data_into_fd.c libarchive/archive_read_disk_entry_from_file.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t18.o libarchive/archive_read_disk_posix.c libarchive/archive_read_disk_set_standard_lookup.c libarchive/archive_read_extract2.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t21.o libarchive/archive_read_open_fd.c libarchive/archive_read_open_filename.c libarchive/archive_read_set_options.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t24.o libarchive/archive_read_support_filter_gzip.c libarchive/archive_read_support_format_empty.c libarchive/archive_read_support_format_raw.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t27.o libarchive/archive_read_support_format_tar.c libarchive/archive_string.c libarchive/archive_string_sprintf.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t30.o libarchive/archive_umask.c libarchive/archive_util.c libarchive/archive_version_details.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t33.o libarchive/archive_virtual.c libarchive/archive_write.c libarchive/archive_write_add_filter_by_name.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t36.o libarchive/archive_write_add_filter_gzip.c libarchive/archive_write_disk_posix.c libarchive/archive_write_disk_set_standard_lookup.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t39.o libarchive/archive_write_open_fd.c libarchive/archive_write_open_filename.c libarchive/archive_write_set_format.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t42.o libarchive/archive_write_set_format_by_name.c libarchive/archive_write_set_format_gnutar.c libarchive/archive_write_set_format_pax.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t45.o libarchive/archive_write_set_format_ustar.c libarchive/archive_write_set_options.c libarchive/archive_write_set_passphrase.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t48.o libarchive_fe/lafe_err.c libarchive_fe/lafe_explicit_bzero.c libarchive_fe/lafe_setmode.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t51.o libarchive_fe/line_reader.c libarchive_fe/passphrase.c tar/bsdtar.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t54.o tar/cmdline.c tar/creation_set.c tar/read.c
$cc -DHAVE_CONFIG_H -I. -Itar -Ilibarchive -Ilibarchive_fe -I../zlib -r -o t57.o tar/util.c tar/write.c
$cc -r -o group0.o t0.o t3.o t6.o t9.o t12.o t15.o t18.o t21.o t24.o t27.o
$cc -r -o group10.o t30.o t33.o t36.o t39.o t42.o t45.o t48.o t51.o t54.o t57.o
$cc -o bsdtar group0.o group10.o ../zlib/libz.a
sh "$1/smoke.sh"
