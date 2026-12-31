"""Shows the settings and pairing pages in DeskPanel's own window instead of the browser.

The window is a second DeskPanel process, started with --window. If it can't open, for example
because a component is missing, the page opens in the browser.
"""
import json, os, subprocess, sys, threading, urllib.request, webbrowser

PAGES = ("/edit", "/pair")
_local = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Window:
    """Used by the main process to open the window or bring it to the front."""
    def __init__(self, port):
        self.base, self.process = f"http://127.0.0.1:{port}", None
        self.changed, self.count, self.path, self.loaded = threading.Condition(), 0, "/edit", False
        self.closing = False

    def show(self, path="/edit"):
        with self.changed:
            self.count, self.path = self.count + 1, path
            if self.process and self.process.poll() is None:
                self.changed.notify_all()       # the open window hears this in wait()
                return
            me = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, sys.argv[0]]
            try:
                self.process = subprocess.Popen(me + ["--window", path, self.base], stdin=subprocess.DEVNULL,
                                                env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
            except OSError as e:
                print(f"Window not available: {e}")
                webbrowser.open(self.base + path)
                return
            threading.Thread(target=self._or_browser, args=(self.process, path), daemon=True).start()

    def _or_browser(self, process, path):
        if process.wait() != 0 and not self.closing:
            webbrowser.open(self.base + path)

    def wait(self, after):
        """Answers the window when there is something new, or after a while."""
        with self.changed:
            self.changed.wait_for(lambda: self.count != after, 20)
            return {"count": self.count, "path": self.path}

    def close(self):
        self.closing = True
        if self.process and self.process.poll() is None:
            self.process.terminate()


def ask_running(port, path="/edit"):
    """Opened a second time: ask the DeskPanel that is already running to show its window."""
    url = f"http://127.0.0.1:{port}"
    try:
        _local.open(urllib.request.Request(url + "/api/show", json.dumps({"path": path}).encode(),
                                           {"X-DeskPanel": "1"}), timeout=5).read()
    except OSError:
        webbrowser.open(url + path)


def run(path, base):
    """The window process itself."""
    if path not in PAGES or not base.startswith("http://127.0.0.1:"):
        return 2
    try:
        import webview
        w = webview.create_window("DeskPanel", base + path, width=1240, height=860, min_size=(420, 560),
                                  background_color="#f3f2ec")
    except Exception as e:
        print(f"Window not available: {type(e).__name__}: {e}")
        return 1

    def follow():
        count, now = -1, path
        while True:
            try:
                with _local.open(f"{base}/api/window?after={count}", timeout=40) as r:
                    new = json.load(r)
            except (OSError, ValueError):       # DeskPanel stopped, so close too
                os._exit(0)
            if count != -1 and new["count"] != count:
                if new["path"] != now:
                    now = new["path"]
                    w.load_url(base + now)
                w.restore()
                w.show()
                w.on_top = True
                w.on_top = False
            count = new["count"]

    try:
        webview.start(follow)
    except Exception as e:
        print(f"Window not available: {type(e).__name__}: {e}")
        os._exit(1)
    os._exit(0)
