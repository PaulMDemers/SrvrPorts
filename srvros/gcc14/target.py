"""GCC 14.4.0 build profile shared by source selection and native configuration."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = '14.4.0'
SHA512 = ('725ed8bdd43ef1726ffe8b5e8615a13e247fac9575b7626ae013a2975d000ea2'
          '13212dc414b2f2631ac4785c1c8beca85555222faf9904d3b2fa6a3807a83a15')
LANGUAGES = ('backend', 'front', 'cc1', 'cc1plus')
LIBS = ('libiberty', 'libcpp', 'libdecnumber')


def read():
    result = {}
    for raw in (HERE / 'target.conf').read_text().splitlines():
        line = raw.strip()
        if line.startswith('['):
            group = line[1:-1]
            if group in result:
                raise ValueError('duplicate profile section ' + group)
            result[group] = []
        elif line and not line.startswith('#'):
            result[group].append(line)
    return result
