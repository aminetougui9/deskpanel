"""Starts a built DeskPanel and checks that it really works. Usage: check_app.py path/to/DeskPanel"""
import json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

exe, data = sys.argv[1], Path(tempfile.mkdtemp())
base = "http://127.0.0.1:8770"


def call(path, body=None, **headers):
    req = urllib.request.Request(base + path, json.dumps(body).encode() if body is not None else None,
                                 {k.replace("_", "-"): v for k, v in headers.items()})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def expect(name, ok, detail=""):
    print("ok  " if ok else "FAIL", name, detail)
    if not ok:
        failed.append(name)


failed = []
app = subprocess.Popen([exe, "--no-browser"], env={**os.environ, "DESKPANEL_DATA": str(data), **({"SSL_CERT_FILE": "/none"} if sys.platform == "darwin" else {})})
try:
    for _ in range(60):
        try:
            call("/")
            break
        except OSError:
            time.sleep(1)
    time.sleep(6)
    expect("still running", app.poll() is None)
    page = call("/edit")[1].decode()
    edit = re.search("EDIT = '([^']+)'", page).group(1)
    key = (data / "pairing-key.txt").read_text()
    expect("panel page", b"<title>DeskPanel</title>" in call("/")[1])
    expect("pairing page", b"<svg" in call("/pair")[1])
    expect("refuses a wrong key", call("/api/panel", X_Panel_Key="nope")[0] == 401)
    status, body = call("/api/panel", X_Panel_Key=key)
    expect("panel data", status == 200 and len(json.loads(body)["buttons"]) == 12)
    expect("weather", json.loads(body)["weather"] is not None or sys.platform == "linux")
    print("     weather:", json.loads(body)["weather"], "| sound:", call("/api/sound", X_Panel_Key=key)[1].decode())
    apps = json.loads(call("/api/apps", X_Edit_Key=edit)[1])
    expect("installed apps", len(apps) > 0, f"({len(apps)} found)")
    s = json.loads(call("/api/settings", X_Edit_Key=edit)[1])
    status, _ = call("/api/save", {**s, "template": "deck", "calendar": None}, X_Edit_Key=edit)
    expect("save settings", status == 200 and json.loads((data / "config.json").read_text("utf-8"))["template"] == "deck")
    if sys.platform == "win32":
        status, body = call("/api/try", {"label": "x", "open": "notepad"}, X_Edit_Key=edit)
        time.sleep(3)
        seen = subprocess.run(["tasklist"], capture_output=True, text=True).stdout.lower()
        expect("opens an app", status == 200 and "notepad" in seen, body.decode())
        expect("volume key", call("/api/media", {"action": "mute"}, X_Panel_Key=key)[0] == 200)
    if sys.platform == "darwin":
        expect("speaks Mac", b"PC" not in call("/pair")[1].split(b"</svg>")[-1] and s["mac"] is not None, str(s["mac"]))
        status, body = call("/api/try", {"label": "x", "open": "/System/Applications/Calculator.app"}, X_Edit_Key=edit)
        time.sleep(5)
        seen = subprocess.run(["pgrep", "-x", "Calculator"], capture_output=True).returncode == 0
        expect("opens an app", status == 200 and seen, body.decode())
        expect("refuses a missing app", call("/api/try", {"label": "x", "open": "/nope.app"}, X_Edit_Key=edit)[0] == 500)
        print("     key press:", call("/api/try", {"label": "x", "keys": "cmd+c"}, X_Edit_Key=edit))
        expect("refuses a bad shortcut", call("/api/try", {"label": "x", "keys": "win+q"}, X_Edit_Key=edit)[0] == 400)
        call("/api/sound", X_Panel_Key=key)
        time.sleep(4)
        now = json.loads(call("/api/sound", X_Panel_Key=key)[1])["volume"]
        if now:
            call("/api/volume", {"level": 37}, X_Panel_Key=key)
            time.sleep(3)
            now = json.loads(call("/api/sound", X_Panel_Key=key)[1])["volume"]
            expect("volume slider", abs(now["level"] - 37) <= 3, str(now))
        else:
            print("     no volume control on this machine")
    expect("websites can't open the window", call("/api/show", {"path": "/edit"})[0] == 403)
    if sys.platform != "linux":
        before = json.loads(call("/api/window?after=-1")[1])["count"]
        expect("asks for its window", call("/api/show", {"path": "/edit"}, X_DeskPanel="1")[0] == 200)
        for _ in range(40):
            time.sleep(1)
            state = json.loads(call("/api/settings", X_Edit_Key=edit)[1])
            if state.get("windowLoaded"):
                break
        expect("its own window shows the settings", bool(state.get("windowLoaded")), str(before))
        call("/api/show", {"path": "/pair"}, X_DeskPanel="1")
        time.sleep(4)
        expect("still running with a window", call("/")[0] == 200)
    expect("stop", call("/api/stop", {}, X_Edit_Key=edit)[0] == 200)
    try:
        app.wait(15)
        expect("closed cleanly", True)
    except subprocess.TimeoutExpired:
        expect("closed cleanly", False)
finally:
    if app.poll() is None:
        app.kill()
    log = data / "deskpanel.log"
    text = log.read_text("utf-8") if log.exists() else ""
    print("--- deskpanel.log ---\n" + text)
expect("window component", "Window not available" not in text)
expect("nothing missing from the build", not re.search("ModuleNotFoundError|ImportError|No module", text))
if sys.platform != "linux":
    expect("tray icon", "Tray icon not available" not in text)
sys.exit(1 if failed else 0)
