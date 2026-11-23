#!/usr/bin/env python3
"""Apply the SrvrOS profile to a scratch copy of the pinned release."""
from hashlib import sha256
from pathlib import Path
import shutil
import sys
import tarfile


ARCHIVE_SHA256 = "b8e72182b2ec96a3574e2998c47b7aaa64cc20ce000d8e9ac313cc07cecf28c7"


def replace(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"{path}: unexpected source near {old!r}")
    path.write_text(text.replace(old, new, 1))


def prepare(archive, destination, port):
    if sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise SystemExit(f"{archive}: unexpected GNU sed release digest")
    destination.mkdir(parents=True, exist_ok=False)
    with tarfile.open(archive, "r:xz") as release:
        release.extractall(destination, filter="data")
    source = destination / "sed-4.10"
    sed = source / "sed"
    shutil.copyfile(port / "profile.c", sed / "sed.c")
    shutil.copyfile(port / "profile.h", sed / "profile.h")
    shutil.copyfile(port / "profile.h", source / "lib" / "profile.h")

    compile_file = sed / "compile.c"
    replace(compile_file, '#include "sed.h"', '#include "sed.h"\n#include "profile.h"')
    replace(
        compile_file,
        "      cur_cmd->cmd = ch;\n      switch (ch)",
        """      if (ch != 'p' && ch != 'd' && ch != 's' && ch != '#')
        bad_prog ("command outside the SrvrOS profile");
      if (ch != '#' && vector->v_length >= GSED_COMMAND_LIMIT)
        bad_prog ("script exceeds 16 commands");
      cur_cmd->cmd = ch;
      switch (ch)""",
    )
    replace(
        compile_file,
        "  for (;;)\n    switch ( (ch = in_nonblank ()) )",
        """  for (;;)
    {
      ch = in_nonblank ();
      if (ch != 'g' && ch != 'p' && ch != '#' && ch != CLOSE_BRACE
          && ch != EOF && ch != '\\n' && ch != ';' && ch != '\\r')
        bad_prog ("substitution flag outside the SrvrOS profile");
      switch (ch)""",
    )
    replace(
        compile_file,
        "        unreachable ();\n      }\n}\n\n/* read in a label",
        "        unreachable ();\n      }\n    }\n}\n\n/* read in a label",
    )

    execute = sed / "execute.c"
    replace(execute, '#include "sed.h"', '#include "sed.h"\n#include "profile.h"')
    replace(
        execute,
        "  if (to->alloc - to->length < length)",
        """  gsed_checkpoint ();
  if (length > GSED_PATTERN_LIMIT - to->length)
    panic ("pattern space exceeds 262144 bytes");
  if (to->alloc - to->length < length)""",
    )
    replace(
        execute,
        "  if (debug)\n    {\n      if (regs.num_regs",
        "  gsed_checkpoint ();\n\n  if (debug)\n    {\n      if (regs.num_regs",
    )
    replace(execute, "      idx_t offset = regs.start[0];",
            "      gsed_checkpoint ();\n      idx_t offset = regs.start[0];")
    replace(execute, "          append_replacement (&s_accum, sub->replacement, &regs);",
            "          append_replacement (&s_accum, sub->replacement, &regs);\n"
            "          gsed_substitution_progress ();")

    utils = sed / "utils.c"
    replace(utils, '#include "fwriting.h"', '#include "profile.h"')
    replace(utils, "  if (!fwriting (stream))\n    return;\n", "")
    replace(
        utils,
        "  clearerr (stream);\n  if (size && fwrite",
        """  if (stream == stdout)
    {
      if (size && nmemb > SIZE_MAX / (size_t) size)
        panic ("invalid output size");
      gsed_write_stdout (ptr, (size_t) size * (size_t) nmemb);
      return;
    }
  clearerr (stream);
  if (size && fwrite""",
    )

    regexp = sed / "regexp.c"
    replace(regexp, "  return (ret > -1);",
            '  if (ret == -2)\n    panic ("regular expression execution failed");\n'
            "  return (ret > -1);")

    # The SDK exposes a fixed UTF-8 maximum width. This profile always uses
    # the C locale, where GNU sed's character and regex paths are single-byte.
    replace(sed / "mbcs.c", 'codeset_name = locale_charset ();',
            'codeset_name = "ASCII";')
    replace(sed / "mbcs.c", "mb_cur_max = MB_CUR_MAX;", "mb_cur_max = 1;")
    localeinfo = source / "lib" / "localeinfo.c"
    replace(localeinfo, "localeinfo->multibyte = MB_CUR_MAX > 1;",
            "localeinfo->multibyte = false;")
    replace(localeinfo, "localeinfo->using_utf8 = is_using_utf8 ();",
            "localeinfo->using_utf8 = localeinfo->multibyte && is_using_utf8 ();")
    replace(source / "lib" / "regcomp.c", "codeset_name = nl_langinfo (CODESET);",
            'codeset_name = "ASCII";')

    # Dispatch in GNU's normal evaluator control flow. Test-only pauses live
    # in runtime.c and are absent from the production link.
    edits = {
        "dfa.c": (
            ("while (dfa->parse.tok == OR)",
             "while ((gsed_checkpoint (), dfa->parse.tok == OR))"),
            ("while ((t = trans[s]) != NULL)",
             "while ((gsed_checkpoint (), (t = trans[s]) != NULL))"),
            ("while (t[*p] == s)", "while ((gsed_checkpoint (), t[*p] == s))"),
            ("while (t[*p] == s1)", "while ((gsed_checkpoint (), t[*p] == s1))"),
        ),
        "regcomp.c": (
            ("while (token->type == OP_ALT)",
             "while ((gsed_checkpoint (), token->type == OP_ALT))"),
            ("for (node = 0; node < dfa->nodes_len; ++node)\n    switch",
             "for (node = 0; (gsed_checkpoint (), node < dfa->nodes_len); ++node)\n    switch"),
        ),
        "regexec.c": (
            ("for (;; match_first += incr)",
             "for (; (gsed_checkpoint (), 1); match_first += incr)"),
            ("while (!re_string_eoi (&mctx->input))",
             "while ((gsed_checkpoint (), !re_string_eoi (&mctx->input)))"),
            ("for (idx = pmatch[0].rm_so; idx <= pmatch[0].rm_eo ;)",
             "for (idx = pmatch[0].rm_so; (gsed_checkpoint (), idx <= pmatch[0].rm_eo);)"),
        ),
    }
    # regex.c includes both regular-expression implementation files.
    replace(source / "lib" / "dfa.c", "#include <config.h>",
            '#include <config.h>\n#include "profile.h"')
    replace(source / "lib" / "regex.c", "# include <libc-config.h>",
            '# include <libc-config.h>\n# include "profile.h"')
    replace(source / "lib" / "regex.c", '#include "regex_internal.h"',
            '#include "regex_internal.h"\n#undef MB_CUR_MAX\n#define MB_CUR_MAX 1')
    getprogname = source / "lib" / "getprogname.c"
    replace(getprogname, '#include "basename-lgpl.h"',
            '#include "basename-lgpl.h"\n#include "progname.h"')
    replace(getprogname, '#  error "getprogname module not ported to this OS"',
            '  return program_name ? program_name : "gsed";')
    for name, changes in edits.items():
        for original, modified in changes:
            replace(source / "lib" / name, original, modified)


if __name__ == "__main__":
    prepare(*(Path(arg).resolve() for arg in sys.argv[1:]), Path(__file__).resolve().parent)
