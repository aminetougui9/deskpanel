"""DeskPanel: turns a phone on your Wi-Fi into a touch panel for this PC."""
import hmac, io, ipaddress, json, os, secrets, shutil, socket, sys, threading, time
import urllib.parse, urllib.request, webbrowser
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import actions
from sound import Sound

VERSION = 2      # phones reload themselves when this changes

ROOT = Path(__file__).resolve().parent
CONFIG, TOKEN = ROOT / "config.json", ROOT / "pairing-key.txt"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/manifest.json": ("manifest.json", "application/manifest+json"),
}


class Config:
    """Re-reads config.json when it changes, keeping the last good version."""
    def __init__(self):
        if not CONFIG.exists():
            shutil.copy(ROOT / "config.default.json", CONFIG)
        self.lock, self.mtime, self.data = threading.Lock(), None, {}
        self.get()
        if not self.data:
            sys.exit("config.json could not be read. Fix it and start again.")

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


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "DeskPanel"})
    with urllib.request.urlopen(req, timeout=15) as r:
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


def lan_ip(cfg):
    if cfg.get("pc_address"):
        return cfg["pc_address"]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("8.8.8.8", 80))      # picks a route, sends nothing
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def host_ok(header):
    """Only IP addresses and localhost, so other websites can't rebind to us."""
    host = (header or "").rsplit(":", 1)[0]
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return host == "localhost"


def make_handler(cfg, feeds, sound, token, port):
    class Handler(BaseHTTPRequestHandler):
        timeout = 20

        def log_message(self, *a):
            pass

        def reply(self, code, body, kind="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))),
                         ("Cache-Control", "no-store"), ("X-Frame-Options", "DENY"),
                         ("Referrer-Policy", "no-referrer"),
                         ("X-Content-Type-Options", "nosniff")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def authed(self):
            got = self.headers.get("X-Panel-Key", "").encode("utf-8", "replace")
            return hmac.compare_digest(got, token.encode())

        def do_GET(self):
            path = self.path.split("?")[0]
            if not host_ok(self.headers.get("Host")):
                return self.reply(403, {"error": "host"})
            if path in STATIC:
                name, kind = STATIC[path]
                return self.reply(200, (ROOT / "web" / name).read_bytes(), kind)
            if path == "/pair" and self.client_address[0] == "127.0.0.1":
                return self.pair()
            if path not in ("/api/panel", "/api/sound"):
                return self.reply(404, {"error": "not found"})
            if not self.authed():
                return self.reply(401, {"error": "not paired"})
            if path == "/api/sound":
                return self.reply(200, sound.state())
            c = cfg.get()
            self.reply(200, {
                "version": VERSION,
                "buttons": [{"label": b["label"], "icon": b.get("icon", "app"), "id": i}
                            for i, b in enumerate(c["buttons"])],
                "weather": feeds.weather, "events": feeds.events,
                "calendarSet": bool(c.get("calendar_url", "").strip()),
                "calendarError": feeds.cal_error, "clock24h": c.get("clock_24h", True)})

        def do_POST(self):
            if not host_ok(self.headers.get("Host")):
                return self.reply(403, {"error": "host"})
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
                return self.reply(500, {"error": "Your PC couldn't open that"})
            self.reply(200, {"ok": True})

        def pair(self):
            import segno
            base = f"http://{lan_ip(cfg.get())}:{port}/"
            svg = io.BytesIO()
            segno.make(base + "#" + token).save(svg, kind="svg", scale=7, border=3,
                                                 light="white", xmldecl=False)
            html = (ROOT / "web" / "pair.html").read_text("utf-8")
            html = html.replace("{{QR}}", svg.getvalue().decode())
            html = html.replace("{{URL}}", base + "#" + token)
            self.reply(200, html.encode(), "text/html; charset=utf-8")

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"   # on Windows it allows two copies


def main():
    cfg = Config()
    port = int(cfg.data.get("port", 8770))
    token, new = load_token()
    try:
        srv = Server(("0.0.0.0", port), make_handler(cfg, Feeds(cfg), Sound(), token, port))
    except OSError:
        sys.exit(f"Port {port} is busy. DeskPanel may already be running.")
    pair = f"http://127.0.0.1:{port}/pair"
    print(f"\nDeskPanel is running. Keep this window open.\nPair a phone: {pair}\n")
    if new and "--no-browser" not in sys.argv:
        webbrowser.open(pair)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
