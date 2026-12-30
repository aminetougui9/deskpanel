"""The DeskPanel icon next to the Windows clock."""
import webbrowser
from pathlib import Path


def start(port, stop):
    """Shows the icon. Returns a function that removes it."""
    try:
        import pystray
        from PIL import Image
        page = f"http://127.0.0.1:{port}"
        icon = pystray.Icon("DeskPanel", Image.open(Path(__file__).parent / "web" / "icon.png"),
                            "DeskPanel is running", pystray.Menu(
            pystray.MenuItem("Settings", lambda: webbrowser.open(page + "/edit"), default=True),
            pystray.MenuItem("Pair a phone", lambda: webbrowser.open(page + "/pair")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Stop DeskPanel", lambda: stop())))
        icon.run_detached()
        return icon.stop
    except Exception as e:      # the panel works without it
        print(f"Tray icon not available: {type(e).__name__}: {e}")
        return lambda: None
