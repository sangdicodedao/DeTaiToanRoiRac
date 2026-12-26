"""Mở link nhiều phiên trắng liên tiếp bằng một trình duyệt, mỗi phiên chạy lap.js."""
import json, re, sys, time, urllib.request
from pathlib import Path
name, driver, wanted, times = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), int(sys.argv[4])
SITE = "https://sangdicodedao.github.io/DeTaiToanRoiRac/"
def call(method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(driver + path, data, {"Content-Type": "application/json; charset=utf-8"}, method=method)
    with urllib.request.urlopen(request, timeout=300) as reply:
        return json.load(reply)["value"]
for _ in range(60):
    try:
        call("GET", "/status"); break
    except OSError:
        time.sleep(1)
root = re.search(r"\d{14}/", urllib.request.urlopen(SITE).read().decode())[0]
lines = []
for _ in range(times):
    session = call("POST", "/session", {"capabilities": {"alwaysMatch": wanted}})
    here = f"/session/{session['sessionId']}"
    call("POST", here + "/timeouts", {"script": 200000, "pageLoad": 120000})
    call("POST", here + "/url", {"url": SITE + root + "style.css"})
    lines.append(call("POST", here + "/execute/async", {"script": Path("ket.js").read_text("utf-8"), "args": []}))
    call("DELETE", here); time.sleep(1)
print(f"::notice title={name}::" + "%0A".join(line.replace("%", "%25") for line in lines), flush=True)
