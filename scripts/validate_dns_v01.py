#!/usr/bin/env python3
"""Static contract checks for Hrules Mihomo DNS (DNS-leak hardened).

Contract summary
----------------
* Both editions resolve through encrypted DoH only.
* ``respect-rules: true`` so DNS queries follow the routing rules and leave
  through the proxy chain instead of a direct domestic resolver (this is the
  DNS-leak fix, verified with bash.ws / bufanche DNS-leak tests).
* Domestic resolvers (223.5.5.5 / 119.29.29.29) are allowed only for
  bootstrap / direct namespaces:
    - default-nameserver
    - proxy-server-nameserver (HTTPS bootstrap list)
    - direct-nameserver (+ follow-policy false)
* nameserver-policy stays out of this contract (DNS v0.1).
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DNS = ROOT / "mihomo" / "dns"
EDITIONS = ROOT / "mihomo" / "editions"
ADAPTER = ROOT / "mihomo" / "adapters" / "clash-verge-rev" / "hrules-global.js"

YAML_COMMON = [
    "enable: true",
    "ipv6: false",
    "enhanced-mode: fake-ip",
    "fake-ip-range: 198.18.0.1/16",
    "fake-ip-filter-mode: blacklist",
    "respect-rules: true",
    "default-nameserver:",
    "proxy-server-nameserver:",
    "direct-nameserver:",
    "direct-nameserver-follow-policy: false",
    "223.5.5.5",
    "119.29.29.29",
    "https://1.1.1.1/dns-query",
    "https://dns.google/dns-query",
]

# DNS-leak guards: nothing in DNS v0.1 may reintroduce a plaintext domestic
# main resolver, a policy table or a platform resolver.
FORBIDDEN_ALL = [
    "geosite:cn",
    "dhcp://",
    "- system",
    "nameserver-policy:",
]

JS_REQUIRED = [
    'config["dns"] =',
    '"respect-rules":true',
    '"nameserver":["https://1.1.1.1/dns-query","https://dns.google/dns-query"]',
    '"direct-nameserver":["223.5.5.5","119.29.29.29"]',
    '"direct-nameserver-follow-policy":false',
    '"proxy-server-nameserver":["https://223.5.5.5/dns-query","https://1.1.1.1/dns-query","https://8.8.8.8/dns-query"]',
    '"fake-ip-filter-mode":"blacklist"',
]

# Main resolver guard: the `nameserver` array (not the *-nameserver bootstrap
# keys) must be encrypted DoH only — no plaintext domestic resolver.
import re as _re

_MAIN_NS = _re.compile(r'"nameserver":\s*\[(.*?)\]')

errors = []

for edition in ("standard", "strict"):
    path = DNS / f"hrules-{edition}.yaml"
    data = path.read_text(encoding="utf-8")
    active = "\n".join(
        line for line in data.splitlines() if not line.lstrip().startswith("#")
    )
    for token in YAML_COMMON:
        if token not in active:
            errors.append(f"{edition}: missing active {token}")
    for token in FORBIDDEN_ALL:
        if token in active:
            errors.append(f"{edition}: forbidden DNS v0.1 token {token}")

for p in (EDITIONS / "hrules-standard.js", EDITIONS / "hrules-strict.js", ADAPTER):
    js = p.read_text(encoding="utf-8")
    for token in JS_REQUIRED:
        if token not in js:
            errors.append(f"{p.name}: missing DNS-leak hardening token {token}")
    for arr in _MAIN_NS.findall(js):
        for entry in (x.strip().strip('"\'') for x in arr.split(",") if x.strip()):
            if not entry.startswith("https://"):
                errors.append(f"{p.name}: plaintext main resolver {entry}")

# Both public editions must carry the same DNS contract.
standard_js = (EDITIONS / "hrules-standard.js").read_text(encoding="utf-8")
strict_js = (EDITIONS / "hrules-strict.js").read_text(encoding="utf-8")
start = standard_js.find('config["dns"] =')
end = standard_js.find("};", start)
std_dns_block = standard_js[start:end]
if std_dns_block and std_dns_block not in strict_js:
    errors.append("strict: edition DNS block drifted from standard")

# 3x-ui Remote Routing hosts carry the same DNS block. 3x-ui only merges the
# `dns` key when the panel's "DNS from remote rules" switch (subClashRemoteDNS)
# is on — see docs/dns.md.
for p in (
    ROOT / "mihomo" / "hosts" / "3x-ui" / "hrules-standard.yaml",
    ROOT / "mihomo" / "hosts" / "3x-ui" / "hrules-strict.yaml",
    ROOT / "mihomo" / "hosts" / "3x-ui.yaml",
):
    text = p.read_text(encoding="utf-8")
    head = text.split("proxy-groups:", 1)[0]
    if "dns:" not in head:
        errors.append(f"{p.name}: 3x-ui host is missing the dns block")
    for token in YAML_COMMON:
        if token not in head:
            errors.append(f"{p.name}: 3x-ui host missing DNS token {token}")
    for token in FORBIDDEN_ALL:
        if token in head:
            errors.append(f"{p.name}: 3x-ui host forbidden DNS token {token}")

if errors:
    print("\n".join(errors), file=sys.stderr)
    raise SystemExit(1)
print("Hrules DNS contract (leak-hardened): PASS")
