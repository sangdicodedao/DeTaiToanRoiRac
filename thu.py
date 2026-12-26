"""Mở link công khai bằng một trình duyệt qua WebDriver, chạy viec.js trong trang rồi chụp lại."""

import base64
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SITE = "https://sangdicodedao.github.io/DeTaiToanRoiRac/"
ROUTES = {
    "tim": "#/tim?q=toan%20roi%20rac",
    "boole": "#/tim?q=(%22chi%E1%BA%BFn%20tranh%22%20OR%20qu%C3%A2n)%20AND%20NOT%20m%E1%BB%B9",
    "quan-tri": "#/quan-tri",
    "tai-lieu": "#/tai-lieu",
    "danh-gia": "#/danh-gia/2",
}
name, driver, wanted = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])


def note(text, kind="notice"):
    text = text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    print(f"::{kind} title={name}::{text}", flush=True)


def call(method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(driver + path, data, {"Content-Type": "application/json; charset=utf-8"}, method=method)
    with urllib.request.urlopen(request, timeout=700) as reply:
        return json.load(reply)["value"]


for _ in range(60):
    try:
        call("GET", "/status")
        break
    except OSError:
        time.sleep(1)
try:
    session = call("POST", "/session", {"capabilities": {"alwaysMatch": wanted}})
    here, got = f"/session/{session['sessionId']}", session["capabilities"]
    about = " ".join(str(got[key]) for key in got if "ersion" in key or "ame" in key)
    call("POST", here + "/timeouts", {"script": 600000, "pageLoad": 120000})
    call("POST", here + "/url", {"url": SITE + "khong-co" * (len(sys.argv) > 4)})
    if len(sys.argv) > 4:
        note(about + "\n" + call("POST", here + "/execute/async", {"script": Path(sys.argv[4]).read_text("utf-8"), "args": []}))
        call("DELETE", here)
        sys.exit()
    script = Path("viec.js").read_text("utf-8")
    note(about + "\n" + call("POST", here + "/execute/async", {"script": script, "args": ["đầu"]}))
    call("POST", here + "/refresh", {})
    note(call("POST", here + "/execute/async", {"script": script, "args": ["sau khi tải lại"]}))
    for file, route in ROUTES.items():
        call("POST", here + "/execute/sync", {"script": f"location.hash = {json.dumps(route)}", "args": []})
        time.sleep(4)
        Path(f"{name}-{file}.png").write_bytes(base64.b64decode(call("GET", here + "/screenshot")))
    call("DELETE", here)
except urllib.error.HTTPError as error:
    note(error.read().decode()[:3000], "error")
    sys.exit(1)
