"""In mã của một iPhone giả lập, đời iOS cũ nhất hoặc mới nhất có trên máy này."""

import json
import re
import subprocess
import sys

listed = json.loads(subprocess.check_output(["xcrun", "simctl", "list", "devices", "available", "-j"]))["devices"]
phones = {}
for runtime, devices in listed.items():
    version = re.search(r"iOS-([\d-]+)$", runtime)
    iphones = [device for device in devices if device["name"].startswith("iPhone")]
    if version and iphones:
        phones[tuple(map(int, version[1].split("-")))] = iphones[0]
chosen = (min if sys.argv[1] == "cu" else max)(phones)
print(f"iOS {'.'.join(map(str, chosen))}, {phones[chosen]['name']}; có: {sorted(phones)}", file=sys.stderr)
print(phones[chosen]["udid"])
