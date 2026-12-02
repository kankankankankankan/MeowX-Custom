"""[INPUT] Branded Linux packaging scripts. [OUTPUT] Root-owned core with network capabilities.
[POS] Reduces the privileges required by the packaged TUN core before archive creation.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])

def replace(file, pattern, value):
    p = root / file
    text, count = re.subn(pattern, lambda _: value, p.read_text(), flags=re.M | re.S)
    if count != 1: raise ValueError(f'Changed Linux packaging contract in {p}')
    p.write_text(text)

package = 'linux/packaging/package_linux.sh'
replace(package, '^chmod 4755 ', 'chmod 0755 ')
replace(package, '  chmod 4755 "\\$CORE"', '  setcap cap_net_admin,cap_net_raw=ep "$CORE"')
replace(package, '^Depends: ', 'Depends: libcap2-bin, ')
smoke = 'linux/packaging/smoke_linux.sh'
p = root / smoke
line = next(line for line in p.read_text().splitlines() if 'grep -q "^root:-rws"' in line)
core = line.split()[3]
replace(smoke, re.escape(line), f'test ! -u {core}\ngetcap {core} | grep -Eq "cap_net_admin,cap_net_raw=ep|cap_net_raw,cap_net_admin=ep"')
system = 'lib/common/system.dart'
replace(system, r"if \(Platform.isLinux\) \{\n      final result = await Process.run\('stat'.*?\n    \}", """if (Platform.isLinux) {
      if (!await File('/usr/sbin/getcap').exists()) return false;
      final result = await Process.run('/usr/sbin/getcap', [corePath]);
      final caps = result.stdout.toString().trim().split(' ').last;
      return caps == 'cap_net_admin,cap_net_raw=ep' || caps == 'cap_net_raw,cap_net_admin=ep';
    }""")
replace(system, r"if \(Platform.isLinux\) \{\n      final escapedCorePath.*?\n    \}", """if (Platform.isLinux) {
      globalState.showNotifier(appLocalizations.tunEnableRequireAdmin);
      return AuthorizeCode.error;
    }""")
replace(system, r'/// Linux 上给内核提权.*\Z', '')
p = root / system
if 'Widget' not in p.read_text() and 'Color(' not in p.read_text():
    p.write_text(p.read_text().replace("import 'package:flutter/material.dart';\n", ''))
