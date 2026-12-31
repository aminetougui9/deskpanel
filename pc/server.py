"""DeskPanel: turns a phone on your Wi-Fi into a touch panel for this computer."""
import hmac, io, ipaddress, json, os, re, secrets, shutil, socket, socketserver, ssl, subprocess, sys, threading, time
import urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent            # the program's own files
FROZEN = getattr(sys, "frozen", False)              # True in the installed version
if os.environ.get("DESKPANEL_DATA"):
    DATA = Path(os.environ["DESKPANEL_DATA"])
elif FROZEN and sys.platform == "win32":
    DATA = Path(os.environ["APPDATA"]) / "DeskPanel"    # kept when DeskPanel is updated
elif FROZEN and sys.platform == "darwin":
    DATA = Path.home() / "Library/Application Support/DeskPanel"
else:
    DATA = ROOT
DATA.mkdir(parents=True, exist_ok=True)
if sys.stdout is None or sys.stderr is None or (FROZEN and sys.platform == "darwin"):      # started without a window: keep notes in a file
    LOG = DATA / "deskpanel.log"
    _big = LOG.exists() and LOG.stat().st_size > 200_000
    sys.stdout = sys.stderr = open(LOG, "w" if _big else "a", encoding="utf-8", buffering=1)
    print(f"\n--- {datetime.now():%Y-%m-%d %H:%M} ---")

import actions, tray, window
from sound import Sound

VERSION = 7      # phones reload themselves when this changes

CONFIG, TOKEN = DATA / "config.json", DATA / "pairing-key.txt"
PHOTO = DATA / "background.jpg"
TEMPLATES = ("classic", "daylight", "deck", "music", "night", "photo")
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/icons.js": ("icons.js", "text/javascript; charset=utf-8"),
    "/icon.png": ("icon.png", "image/png"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/manifest.json": ("manifest.json", "application/manifest+json"),
}


def bring_old_settings():
    """The first time the installed version runs, copies settings from the older folder version."""
    if not (FROZEN and actions.WIN) or CONFIG.exists() or TOKEN.exists():
        return
    home = Path.home()
    for base in (home / "Documents", home / "OneDrive" / "Documents", home / "Desktop", home / "Downloads"):
        for old in (base / "DeskPanel", base / "DeskPanel" / "DeskPanel"):
            if (old / "config.json").is_file() and (old / "pairing-key.txt").is_file():
                for name in ("config.json", "pairing-key.txt", "background.jpg"):
                    if (old / name).is_file():
                        shutil.copy(old / name, DATA / name)
                print(f"Copied your settings from {old}")
                return


class Config:
    """Re-reads config.json when it changes, keeping the last good version."""
    def __init__(self):
        if not CONFIG.exists():
            shutil.copy(ROOT / ("config.mac.json" if actions.MAC else "config.default.json"), CONFIG)
        self.lock, self.mtime, self.data = threading.Lock(), None, {}
        self.get()
        if not self.data:
            sys.exit("config.json could not be read. Fix it and start again.")

    def save(self, changes):
        """Called by the settings page. Keeps every setting it does not mention."""
        data = {**self.get(), **changes}
        for b in data["buttons"]:
            actions.check(b)
        text = json.dumps(data, indent=2, ensure_ascii=False)
        with self.lock:
            if CONFIG.exists():
                shutil.copy(CONFIG, DATA / "config.backup.json")
            tmp = DATA / "config.new.json"
            tmp.write_text(text, "utf-8")
            os.replace(tmp, CONFIG)
            self.mtime = None
        self.get()

    def get(self):
        with self.lock:
            try:
                m = CONFIG.stat().st_mtime
                if m != self.mtime:
                    self.mtime = m
                    data = json.loads(CONFIG.read_text("utf-8-sig"))
                    for b in data["buttons"]:
                        actions.check(b)
                    self.data = data
                    print("Loaded config.json")
            except (OSError, ValueError, KeyError, TypeError) as e:
                print(f"config.json problem, keeping the previous version: {e}")
            return self.data


def certificates():
    """A Mac app has to bring the list of trusted websites itself. Windows has its own."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return None


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "DeskPanel"})
    with urllib.request.urlopen(req, timeout=15, context=certificates()) as r:
        return r.read()


def get_weather(city):
    q = urllib.parse.urlencode({"name": city, "count": 1})
    found = json.loads(fetch("https://geocoding-api.open-meteo.com/v1/search?" + q))
    p = found["results"][0]
    q = urllib.parse.urlencode({
        "latitude": p["latitude"], "longitude": p["longitude"], "timezone": "auto",
        "forecast_days": 1, "current": "temperature_2m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min"})
    w = json.loads(fetch("https://api.open-meteo.com/v1/forecast?" + q))
    return {"city": p["name"], "temp": round(w["current"]["temperature_2m"]),
            "code": w["current"]["weather_code"],
            "high": round(w["daily"]["temperature_2m_max"][0]),
            "low": round(w["daily"]["temperature_2m_min"][0])}


def parse_events(raw, now=None):
    import icalendar, recurring_ical_events
    now = now or datetime.now(timezone.utc)
    out = []
    cal = icalendar.Calendar.from_ical(raw)
    for ev in recurring_ical_events.of(cal).between(now, now + timedelta(days=2)):
        if str(ev.get("STATUS", "")).upper() == "CANCELLED":
            continue
        s = ev["DTSTART"].dt
        e = ev["DTEND"].dt if "DTEND" in ev else s
        all_day = isinstance(s, date) and not isinstance(s, datetime)
        if not all_day:
            s, e = s.astimezone(), e.astimezone()   # naive times mean local time
        out.append({"title": str(ev.get("SUMMARY", "Busy")), "allDay": all_day,
                    "start": s.isoformat(), "end": e.isoformat(),
                    "ts": 0 if all_day else s.timestamp()})
    out.sort(key=lambda x: (x["start"][:10], x["ts"]))
    return out[:6]


class Feeds:
    """Fetches weather and calendar in the background so the panel never waits."""
    def __init__(self, cfg):
        self.cfg, self.weather, self.events, self.cal_error = cfg, None, [], None
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        due, last = {"w": 0, "c": 0}, None
        while True:
            c = self.cfg.get()
            city, ics = c.get("city", ""), c.get("calendar_url", "").strip()
            if (city, ics) != last:
                last, due = (city, ics), {"w": 0, "c": 0}
                self.weather, self.events, self.cal_error = None, [], None
            if city and time.time() >= due["w"]:
                try:
                    self.weather = get_weather(city)
                    due["w"] = time.time() + 900
                except Exception as e:
                    print(f"Weather unavailable ({type(e).__name__}), retrying in a minute")
                    due["w"] = time.time() + 60
            if ics and time.time() >= due["c"]:
                try:
                    url = ics.replace("webcal://", "https://", 1)
                    if not url.startswith("https://"):
                        raise ValueError("the link must start with https://")
                    self.events, self.cal_error = parse_events(fetch(url)), None
                except Exception as e:      # never print the URL: it is private
                    self.cal_error = "Calendar could not be loaded"
                    print(f"Calendar unavailable ({type(e).__name__})")
                due["c"] = time.time() + 300
            time.sleep(3)


def load_token():
    if TOKEN.exists() and len(TOKEN.read_text().strip()) >= 20:
        return TOKEN.read_text().strip(), False
    t = secrets.token_urlsafe(18)
    TOKEN.write_text(t)
    return t, True


def all_ips(cfg):
    """This PC's addresses, likeliest first: Wi-Fi, then any others."""
    out = [lan_ip(cfg)]
    try:
        out += actions.mac.addresses() if actions.MAC else socket.gethostbyname_ex(socket.gethostname())[2]
    except (OSError, subprocess.SubprocessError):
        pass
    return [ip for ip in dict.fromkeys(out) if not ip.startswith(("127.", "169.254."))] or out[:1]


def clean_settings(msg):
    """Checks what the settings page sent and keeps only what we know."""
    out = {}
    if not isinstance(msg["buttons"], list) or not 1 <= len(msg["buttons"]) <= 40:
        raise ValueError("Keep between 1 and 40 shortcuts")
    out["buttons"] = [clean_button(b) for b in msg["buttons"]]
    if msg["template"] not in TEMPLATES:
        raise ValueError("Unknown template")
    out["template"] = msg["template"]
    out["background_dim"] = max(0, min(80, int(msg["dim"])))
    out["city"] = str(msg["city"]).strip()[:80]
    out["clock_24h"] = bool(msg["clock24h"])
    link = msg.get("calendar")          # None means: leave it as it is
    if link is not None:
        link = str(link).strip()
        if link and not link.startswith(("https://", "webcal://")):
            raise ValueError("The calendar link must start with https://")
        out["calendar_url"] = link
    return out


# Shortcuts a phone may add. Others could be combined to run anything, so they are PC only.
PHONE_KEYS = [["Copy", "ctrl+c"], ["Paste", "ctrl+v"], ["Cut", "ctrl+x"], ["Undo", "ctrl+z"], ["Save", "ctrl+s"],
              ["Select all", "ctrl+a"], ["Switch window", "alt+tab"], ["Close tab", "ctrl+w"], ["New tab", "ctrl+t"],
              ["Next slide", "right"], ["Previous slide", "left"], ["Start slideshow", "f5"], ["Leave slideshow", "esc"],
              ["Show desktop", "win+d"], ["Task view", "win+tab"], ["Screenshot", "win+shift+s"]]
if actions.MAC:
    PHONE_KEYS = [["Copy", "cmd+c"], ["Paste", "cmd+v"], ["Cut", "cmd+x"], ["Undo", "cmd+z"], ["Save", "cmd+s"],
                  ["Select all", "cmd+a"], ["Switch app", "cmd+tab"], ["Close tab", "cmd+w"], ["New tab", "cmd+t"],
                  ["Next slide", "right"], ["Previous slide", "left"], ["Leave slideshow", "esc"],
                  ["Mission Control", "ctrl+up"]]


def for_mac(text):
    """The pages say PC. On a Mac they say Mac."""
    return re.sub(r"\bPC\b", "Mac", text) if actions.MAC else text


def why(e, otherwise):
    return str(e) if isinstance(e, actions.Blocked) else for_mac(otherwise)


def does(b):
    return next((k, b[k]) for k in ("open", "keys", "system") if k in b)


def check_phone_button(b, existing):
    """A phone may keep what the PC already allows, and add only harmless things."""
    kind, value = does(b)
    if (kind, value) in [does(x) for x in existing] or kind == "system":
        return
    if kind == "keys" and value in [k for _, k in PHONE_KEYS]:
        return
    if kind == "open" and (value.startswith(("https://", "http://"))
                           or value in [a["open"] for a in actions.installed_apps()]):
        return
    raise ValueError(f"Set up '{b['label']}' on the PC instead")


def clean_button(b):
    kind = next(k for k in ("open", "keys", "system") if k in b)
    out = {"label": str(b["label"]).strip()[:24], "icon": str(b.get("icon", "app"))[:16],
           kind: str(b[kind]).strip().strip('"')}
    if not out["label"] or not out[kind]:
        raise ValueError("Every shortcut needs a name and something to do")
    actions.check(out)
    return out


def lan_ip(cfg):
    if cfg.get("pc_address"):
        return cfg["pc_address"]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("8.8.8.8", 80))      # picks a route, sends nothing
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def photo_id():
    return str(PHOTO.stat().st_mtime_ns) if PHOTO.exists() else ""


def host_ok(header):
    """Only IP addresses and localhost, so other websites can't rebind to us."""
    host = (header or "").rsplit(":", 1)[0]
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return host == "localhost"


def make_handler(cfg, feeds, sound, token, port, win=None):
    edit_key = secrets.token_urlsafe(18)    # new each start, only ever given to this PC

    class Handler(BaseHTTPRequestHandler):
        timeout = 20

        def log_message(self, *a):
            pass

        def reply(self, code, body, kind="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))),
                         ("Cache-Control", "no-store"), ("X-Frame-Options", "SAMEORIGIN"),
                         ("Referrer-Policy", "no-referrer"),
                         ("X-Content-Type-Options", "nosniff")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def authed(self):
            got = self.headers.get("X-Panel-Key", "").encode("utf-8", "replace")
            return hmac.compare_digest(got, token.encode())

        def on_this_pc(self):
            """The settings page can decide what buttons run, so phones may not use it."""
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            return self.client_address[0] == "127.0.0.1" and host in ("127.0.0.1", "localhost")

        def can_edit(self):
            got = self.headers.get("X-Edit-Key", "").encode("utf-8", "replace")
            return self.on_this_pc() and hmac.compare_digest(got, edit_key.encode())

        def phone_can_edit(self):
            return self.authed() and cfg.get().get("phone_settings", True)

        def do_GET(self):
            path = self.path.split("?")[0]
            if not host_ok(self.headers.get("Host")):
                return self.reply(403, {"error": "host"})
            if path in STATIC:
                name, kind = STATIC[path]
                body = (ROOT / "web" / name).read_bytes()
                if name == "app.js":
                    body = for_mac(body.decode()).encode()
                return self.reply(200, body, kind)
            if path == "/edit":
                return self.edit()
            if path == "/api/window" and self.on_this_pc() and win:
                after = self.path.partition("?after=")[2]
                return self.reply(200, win.wait(int(after) if after.lstrip("-").isdigit() else -1))
            if path == "/pair" and self.on_this_pc():
                return self.pair()
            if path in ("/api/settings", "/api/apps"):
                pc = self.can_edit()
                if not pc and not self.phone_can_edit():
                    return self.reply(403, {"error": "This phone can't change settings. Pair it again, "
                                            "or allow phones in the settings on your PC."})
                if path == "/api/apps":
                    return self.reply(200, actions.installed_apps())
                c = cfg.get()
                return self.reply(200, {
                    "buttons": c["buttons"], "template": c.get("template", "classic"),
                    "dim": c.get("background_dim", 40), "background": photo_id(),
                    "city": c.get("city", ""), "clock24h": c.get("clock_24h", True),
                    "calendarSet": bool(c.get("calendar_url", "").strip()),
                    "phoneSettings": c.get("phone_settings", True), "phoneKeys": PHONE_KEYS, "windowLoaded": bool(win and win.loaded),
                    "mac": {"start": actions.mac.starts_with_mac(), "keys": actions.mac.may_press_keys()}
                    if actions.MAC else None})
            if path not in ("/api/panel", "/api/sound", "/api/background"):
                return self.reply(404, {"error": "not found"})
            if not self.authed():
                return self.reply(401, {"error": "not paired"})
            if path == "/api/sound":
                return self.reply(200, sound.state())
            if path == "/api/background":
                if not PHOTO.exists():
                    return self.reply(404, {"error": "no picture"})
                return self.reply(200, PHOTO.read_bytes(), "image/jpeg")
            c = cfg.get()
            look = c.get("template", "classic")
            self.reply(200, {
                "version": VERSION, "canEdit": c.get("phone_settings", True), "template": look if look in TEMPLATES else "classic",
                "dim": c.get("background_dim", 40), "background": photo_id(),
                "buttons": [{"label": b["label"], "icon": b.get("icon", "app"), "id": i}
                            for i, b in enumerate(c["buttons"])],
                "weather": feeds.weather, "events": feeds.events,
                "calendarSet": bool(c.get("calendar_url", "").strip()),
                "calendarError": feeds.cal_error, "clock24h": c.get("clock_24h", True)})

        def do_POST(self):
            if not host_ok(self.headers.get("Host")):
                return self.reply(403, {"error": "host"})
            if self.path == "/api/show":        # the extra header keeps websites from doing this
                if not (win and self.on_this_pc() and self.headers.get("X-DeskPanel")):
                    return self.reply(403, {"error": "Only on this PC"})
                try:
                    path = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 200)))["path"]
                    if path not in window.PAGES:
                        raise ValueError
                except (ValueError, KeyError, TypeError):
                    return self.reply(400, {"error": "Unknown page"})
                win.show(path)
                return self.reply(200, {"ok": True})
            if self.path in ("/api/save", "/api/try", "/api/picture", "/api/stop", "/api/loaded"):
                return self.change()
            if not self.authed():
                return self.reply(401, {"error": "not paired"})
            # The phone only names an action. What it does lives on this PC.
            try:
                n = int(self.headers.get("Content-Length", 0))
                if not 0 < n < 1000:
                    raise ValueError
                msg = json.loads(self.rfile.read(n))
                if self.path == "/api/media":
                    actions.media(msg["action"])
                    sound.refresh()
                elif self.path == "/api/volume":
                    sound.set_volume(msg["level"])
                elif self.path == "/api/button":
                    b = cfg.get()["buttons"][int(msg["id"])]
                    if b["label"] != msg["label"]:      # config edited meanwhile
                        return self.reply(409, {"error": "Buttons changed, try again"})
                    actions.run(b)
                else:
                    return self.reply(404, {"error": "not found"})
            except (ValueError, KeyError, IndexError, TypeError):
                return self.reply(400, {"error": "Unknown action"})
            except OSError as e:
                print(f"Action failed: {e}")
                return self.reply(500, {"error": why(e, "Your PC couldn't do that")})
            self.reply(200, {"ok": True})

        def change(self):
            """Requests from the settings page, on this PC or on a paired phone."""
            pc = self.can_edit()
            if not pc and (self.path == "/api/stop" or not self.phone_can_edit()):
                return self.reply(403, {"error": "Reload this page and try again"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                if not 0 < n <= 8_000_000:
                    self.close_connection = True
                    raise ValueError("That is too large")
                raw = self.rfile.read(n)
                if self.path == "/api/picture":
                    if raw[:3] != b"\xff\xd8\xff":
                        raise ValueError("That picture could not be used")
                    PHOTO.write_bytes(raw)
                    return self.reply(200, {"background": photo_id()})
                msg = json.loads(raw)
                if self.path == "/api/stop":
                    self.reply(200, {"ok": True})
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                    return
                if self.path == "/api/loaded":
                    if pc and win:
                        win.loaded = True
                    return self.reply(200, {"ok": True})
                if self.path == "/api/try":
                    b = clean_button(msg)
                    if not pc:
                        check_phone_button(b, cfg.get()["buttons"])
                    actions.run(b)
                else:
                    new = clean_settings(msg)
                    if pc:
                        new["phone_settings"] = bool(msg.get("phoneSettings", True))
                        if actions.MAC and "startWithMac" in msg:
                            actions.mac.set_starts_with_mac(bool(msg["startWithMac"]))
                    else:
                        new.pop("calendar_url", None)       # private: only set on the PC
                        for b in new["buttons"]:
                            check_phone_button(b, cfg.get()["buttons"])
                    cfg.save(new)
            except OSError as e:
                print(f"Settings page: {e}")
                return self.reply(500, {"error": why(e, "Your PC couldn't do that. Check the app, address or path.")})
            except (ValueError, KeyError, TypeError, StopIteration) as e:
                return self.reply(400, {"error": str(e) or "Something is missing"})
            self.reply(200, {"ok": True})

        def edit(self):
            html = for_mac((ROOT / "web" / "edit.html").read_text("utf-8"))
            pc = self.on_this_pc()      # a phone gets the same page without the keys
            html = html.replace("{{EDIT}}", edit_key if pc else "").replace("{{KEY}}", token if pc else "")
            self.reply(200, html.encode(), "text/html; charset=utf-8")

        def pair(self):
            import segno
            ips = all_ips(cfg.get())
            want = self.path.partition("?ip=")[2]
            ip = want if want in ips else ips[0]
            base = f"http://{ip}:{port}/"
            others = " ".join(f'<a href="/pair?ip={i}">{i}</a>' for i in ips if i != ip)
            svg = io.BytesIO()
            segno.make(base + "#" + token).save(svg, kind="svg", scale=7, border=3,
                                                 light="white", xmldecl=False)
            html = for_mac((ROOT / "web" / "pair.html").read_text("utf-8"))
            html = html.replace("{{QR}}", svg.getvalue().decode())
            html = html.replace("{{URL}}", base + "#" + token)
            html = html.replace("{{OTHER}}", f"<p>Phone can't connect? Try another address of this PC: {others}</p>" if others else "")
            self.reply(200, html.encode(), "text/html; charset=utf-8")

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"   # on Windows it allows two copies

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)    # skips a name lookup that can take long on a Mac
        self.server_name, self.server_port = "localhost", self.server_address[1]


def already_running(port):
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                f"http://127.0.0.1:{port}/", timeout=4) as r:
            return b"<title>DeskPanel</title>" in r.read(5000)
    except OSError:
        return False


def main():
    if "--window" in sys.argv[:-2]:
        sys.exit(window.run(*sys.argv[-2:]))
    bring_old_settings()
    cfg = Config()
    port = int(cfg.data.get("port", 8770))
    token, new = load_token()
    try:
        win = window.Window(port)
        handler = make_handler(cfg, Feeds(cfg), Sound(), token, port, win)
        srv = Server(("0.0.0.0", port), handler)
    except OSError:
        if already_running(port):       # opening it twice shows the settings
            print("DeskPanel is already running, opening its settings")
            if "--background" not in sys.argv:
                window.ask_running(port)
            return
        sys.exit(f"Another program is using port {port}. Change \"port\" in config.json.")
    pair = f"http://127.0.0.1:{port}/pair"
    print(f"\nDeskPanel is running.\nChange shortcuts and templates: http://127.0.0.1:{port}/edit\nPair a phone: {pair}\n")
    if "--no-browser" not in sys.argv and (new or "--background" not in sys.argv):
        # Automatic start is quiet. Opened by hand, DeskPanel shows its window.
        threading.Timer(0.5, win.show, ("/pair" if new else "/edit",)).start()
    stop = lambda: threading.Thread(target=srv.shutdown, daemon=True).start()
    if actions.MAC:
        try:
            return tray.run_on_mac(win, stop, srv.serve_forever)
        finally:
            win.close()
    hide_icon = tray.start(win, stop)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    hide_icon()
    win.close()


if __name__ == "__main__":
    main()
