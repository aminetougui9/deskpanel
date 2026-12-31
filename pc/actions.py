"""Everything the panel can do to this computer. mac.py has the Mac side. On Linux it only prints."""
import json, os, subprocess, sys, time

WIN, MAC = sys.platform == "win32", sys.platform == "darwin"
KEYS = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "tab": 0x09, "enter": 0x0D,
        "esc": 0x1B, "space": 0x20, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
        "delete": 0x2E, "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
        "printscreen": 0x2C}
KEYS.update({c: ord(c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"})
KEYS.update({f"f{n}": 0x6F + n for n in range(1, 13)})
EXTENDED = {0x5B, 0x25, 0x26, 0x27, 0x28, 0x2E, 0x24, 0x23, 0x21, 0x22, 0x2C}
MEDIA = {"mute": 0xAD, "down": 0xAE, "up": 0xAF, "next": 0xB0, "prev": 0xB1, "play": 0xB3}

if WIN:
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
    user32.keybd_event.restype = None
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]


if MAC:
    import mac
    Blocked = mac.Blocked
else:
    class Blocked(OSError):
        """Only used on a Mac."""


def parse_keys(combo):
    if MAC:
        return mac.parse_keys(combo)
    try:
        return [KEYS[k.strip().lower()] for k in combo.split("+")]
    except KeyError as e:
        raise ValueError(f"unknown key {e} in '{combo}'") from None


def check(b):
    """Raises ValueError if a button in config.json is not usable."""
    if not isinstance(b.get("label"), str):
        raise ValueError("every button needs a label")
    kinds = [k for k in ("open", "keys", "system") if k in b]
    if len(kinds) != 1:
        raise ValueError(f"button '{b['label']}' needs exactly one of open, keys or system")
    if "keys" in b:
        parse_keys(b["keys"])
    if "system" in b and b["system"] not in ("lock", "screen_off"):
        raise ValueError(f"button '{b['label']}': system must be lock or screen_off")


_apps = (0, [])


def installed_apps():
    """The app list, kept for five minutes because Windows needs a moment to make it."""
    global _apps
    if not _apps[1] or time.time() - _apps[0] > 300:
        _apps = (time.time(), find_apps())
    return _apps[1]


def find_apps():
    """Name and address of every installed app, for the settings page."""
    if MAC:
        return mac.apps()
    if not WIN:
        return [{"name": "Example App", "open": "shell:AppsFolder\\Example.App"}]
    script = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
              "ConvertTo-Json -Compress @(Get-StartApps | Select-Object Name,AppID)")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", script], timeout=25,
                             capture_output=True, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        found = json.loads(out.stdout.decode("utf-8-sig"))
        return sorted(({"name": a["Name"], "open": "shell:AppsFolder\\" + a["AppID"]} for a in found),
                      key=lambda a: a["name"].lower())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
        print(f"Could not list your apps: {type(e).__name__}")
        return []


def press(codes):
    if not WIN:
        print("keys", [hex(c) for c in codes])
        return
    ext = lambda c: 1 if c in EXTENDED or c in MEDIA.values() else 0
    for c in codes:
        user32.keybd_event(c, 0, ext(c), 0)
    for c in reversed(codes):
        user32.keybd_event(c, 0, ext(c) | 2, 0)


def media(name):
    if MAC and name in MEDIA:
        return mac.media(name)
    press([MEDIA[name]])


def run(b):
    if MAC:
        kind = next(k for k in ("open", "keys", "system") if k in b)
        {"open": mac.open_it, "keys": mac.press, "system": mac.system}[kind](b[kind])
    elif "keys" in b:
        press(parse_keys(b["keys"]))
    elif "open" in b:
        if WIN:
            os.startfile(os.path.expandvars(b["open"]))
        else:
            print("open", b["open"])
    elif not WIN:
        print("system", b["system"])
    elif b["system"] == "lock":
        user32.LockWorkStation()
    else:   # broadcast WM_SYSCOMMAND / SC_MONITORPOWER / off
        user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)
