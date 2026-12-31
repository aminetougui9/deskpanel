"""The DeskPanel icon next to the clock, on Windows and Mac."""
from pathlib import Path


def make(win, stop):
    import pystray
    from PIL import Image
    return pystray.Icon("DeskPanel", Image.open(Path(__file__).parent / "web" / "icon.png"),
                        "DeskPanel is running", pystray.Menu(
        pystray.MenuItem("Settings", lambda: win.show("/edit"), default=True),
        pystray.MenuItem("Pair a phone", lambda: win.show("/pair")),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Stop DeskPanel", lambda: stop())))


def start(win, stop):
    """Shows the icon. Returns a function that removes it."""
    try:
        icon = make(win, stop)
        icon.run_detached()
        return icon.stop
    except Exception as e:      # the panel works without it
        print(f"Tray icon not available: {type(e).__name__}: {e}")
        return lambda: None


def run_on_mac(win, stop, serve):
    """A Mac only allows the icon on the main thread, so there the server gets the other one."""
    import os, threading
    try:
        import AppKit
        from PyObjCTools import AppHelper

        class DeskPanelDelegate(AppKit.NSObject):
            def applicationShouldHandleReopen_hasVisibleWindows_(self, app, visible):
                win.show("/edit")       # DeskPanel opened again from Applications
                return False

        delegate = DeskPanelDelegate.alloc().init()
        icon = make(win, stop)
        AppKit.NSApplication.sharedApplication().setDelegate_(delegate)
    except Exception as e:
        print(f"Tray icon not available: {type(e).__name__}: {e}")
        return serve()

    def work():
        try:
            serve()
        finally:
            AppHelper.callAfter(icon.stop)
            t = threading.Timer(5, os._exit, (0,))      # in case the icon doesn't let go
            t.daemon = True
            t.start()
    threading.Thread(target=work, daemon=True).start()
    icon.run()
