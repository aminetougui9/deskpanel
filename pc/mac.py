"""What shortcuts, media buttons and the volume slider do on a Mac."""
import ctypes, os, plistlib, re, subprocess, sys
from pathlib import Path

KEYS = {"tab": 48, "enter": 36, "esc": 53, "space": 49, "left": 123, "right": 124, "down": 125, "up": 126,
        "delete": 117, "home": 115, "end": 119, "pageup": 116, "pagedown": 121,
        "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100, "f9": 101,
        "f10": 109, "f11": 103, "f12": 111,
        "1": 18, "2": 19, "3": 20, "4": 21, "5": 23, "6": 22, "7": 26, "8": 28, "9": 25, "0": 29}
MODIFIERS = {"cmd": "command", "ctrl": "control", "alt": "option", "shift": "shift"}
PLAYERS = {"Spotify": "com.spotify.client", "Music": "com.apple.Music"}
PRIVACY = "Open System Settings > Privacy & Security > "
AGENT = Path.home() / "Library/LaunchAgents/io.github.aminetougui9.deskpanel.plist"


class Blocked(OSError):
    """macOS wants the person's permission first. The message says where to give it."""


def script(text, timeout=10):
    """Runs a line of AppleScript and returns its answer."""
    try:
        r = subprocess.run(["/usr/bin/osascript", "-e", text], capture_output=True, text=True, encoding="utf-8",
                           stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Blocked("Your Mac may be asking for permission. Look at its screen, then try again.") from None
    if r.returncode:
        if "-1743" in r.stderr:
            raise Blocked(PRIVACY + "Automation, and allow DeskPanel.")
        if "1002" in r.stderr or "-1719" in r.stderr or "-25211" in r.stderr:
            raise Blocked(PRIVACY + "Accessibility, and allow DeskPanel.")
        raise OSError(r.stderr.strip()[:200])
    return r.stdout.rstrip("\n")


def addresses():
    """This Mac's network addresses. Asking by computer name can hang for a minute."""
    out = subprocess.run(["/sbin/ifconfig"], capture_output=True, text=True, timeout=5).stdout
    return re.findall(r"^\s+inet (\d+\.\d+\.\d+\.\d+)", out, re.M)


def may_press_keys():
    ax = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
    ax.AXIsProcessTrusted.restype = ctypes.c_bool
    return ax.AXIsProcessTrusted()


def ask_for_keys():
    if may_press_keys():
        return
    import Quartz
    Quartz.CGRequestPostEventAccess()       # shows the macOS question the first time
    raise Blocked(PRIVACY + "Accessibility, and allow DeskPanel. Then try again.")


def parse_keys(combo):
    parts = [k.strip().lower() for k in combo.split("+")]
    mods, rest = [k for k in parts if k in MODIFIERS], [k for k in parts if k not in MODIFIERS]
    if len(rest) != 1 or not (rest[0] in KEYS or (len(rest[0]) == 1 and "a" <= rest[0] <= "z")):
        raise ValueError(f"'{combo}' is not a shortcut this Mac can press")
    return mods, rest[0]


def press(combo):
    mods, key = parse_keys(combo)
    ask_for_keys()
    # Letters go by name, not position, so cmd+a stays cmd+a on AZERTY keyboards.
    what = f"key code {KEYS[key]}" if key in KEYS else f'keystroke "{key}"'
    using = " using {" + ", ".join(MODIFIERS[m] + " down" for m in mods) + "}" if mods else ""
    script(f'tell application "System Events" to {what}{using}', 30)


def open_it(value):
    if value.startswith("-"):
        raise ValueError("That can't be opened")
    path = os.path.expanduser(value)
    named = "/" not in value and ":" not in value       # just an app name, such as Notes
    r = subprocess.run(["/usr/bin/open"] + (["-a"] if named else []) + [path], capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=30)
    if r.returncode:
        raise OSError(r.stderr.strip()[:200])


def system(name):
    if name == "screen_off":
        subprocess.run(["/usr/bin/pmset", "displaysleepnow"], check=False, timeout=10)
        return
    try:
        login = ctypes.CDLL("/System/Library/PrivateFrameworks/login.framework/Versions/Current/login")
        login.SACLockScreenImmediate()
    except (OSError, AttributeError):
        press("ctrl+cmd+q")


def apps():
    found = {}
    for base in ("/Applications", "/System/Applications", str(Path.home() / "Applications")):
        for pattern in ("*.app", "*/*.app"):
            for p in Path(base).glob(pattern):
                if ".app/" not in str(p):
                    found.setdefault(p.stem, str(p))
    found["Finder"] = "/System/Library/CoreServices/Finder.app"
    return [{"name": n, "open": found[n]} for n in sorted(found, key=str.lower)]


def players():
    r = subprocess.run(["/usr/bin/pgrep", "-lx", "Spotify|Music"], capture_output=True, text=True, timeout=5)
    names = {line.split(" ", 1)[1] for line in r.stdout.splitlines() if " " in line}
    return [PLAYERS[n] for n in PLAYERS if n in names]


def song():
    """What Spotify or Music is playing. macOS doesn't let apps see other players."""
    best = None
    for app in players():
        out = script(f'tell application id "{app}"\nif player state is stopped then return ""\n'
                     'return (name of current track) & linefeed & (artist of current track) & linefeed'
                     ' & (player state as text)\nend tell', 60).split("\n")
        if len(out) == 3 and out[0]:
            now = {"title": out[0], "artist": out[1], "playing": out[2] == "playing"}
            if now["playing"]:
                return now
            best = best or now
    return best


def volume():
    level, muted = script('set v to get volume settings\nreturn ((output volume of v) as text) & ","'
                          ' & ((output muted of v) as text)').split(",")
    if not level.isdigit():     # a screen or speaker that sets its own volume
        return None
    return {"level": int(level), "muted": muted == "true"}


def set_volume(level):
    script(f"set volume output volume {int(level)}" + (" without output muted" if level else ""))


def media(name):
    if name in ("mute", "up", "down"):
        now = volume()
        if now is None:
            raise OSError("this sound output sets its own volume")
        if name == "mute":
            script(f"set volume output muted {'false' if now['muted'] else 'true'}")
        else:
            set_volume(max(0, min(100, now["level"] + (6 if name == "up" else -6))))
        return
    active = players()
    if active:
        verb = {"play": "playpause", "next": "next track", "prev": "previous track"}[name]
        script(f'tell application id "{active[0]}" to {verb}', 30)
        return
    ask_for_keys()              # any other player: press the keyboard's media key
    import AppKit, Quartz
    code = {"play": 16, "next": 17, "prev": 18}[name]
    for state in (0xA, 0xB):    # down, up
        e = AppKit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
            14, (0, 0), state << 8, 0, 0, None, 8, (code << 16) | (state << 8), -1)
        Quartz.CGEventPost(0, e.CGEvent())


def starts_with_mac():
    return AGENT.exists()


def set_starts_with_mac(on):
    if on == AGENT.exists():
        return
    if not on:
        AGENT.unlink()
        return
    app = str(Path(sys.executable).resolve().parents[2])
    if not app.endswith(".app") or "/AppTranslocation/" in app or app.startswith("/Volumes/"):
        raise Blocked("First move DeskPanel to your Applications folder and open it from there.")
    AGENT.parent.mkdir(parents=True, exist_ok=True)
    AGENT.write_bytes(plistlib.dumps({"Label": AGENT.stem, "RunAtLoad": True,
                                      "ProgramArguments": ["/usr/bin/open", "-a", app, "--args", "--background"]}))
