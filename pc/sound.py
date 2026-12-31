"""Song title and volume level, read in the background.

If either part is unavailable the panel simply hides it; the media keys still work.
"""
import queue, sys, threading, time


class Sound:
    def __init__(self):
        self.song, self.volume = None, None      # what the phone sees
        self._jobs, self._warned = queue.Queue(), set()
        if sys.platform == "win32":
            threading.Thread(target=self._run, daemon=True).start()
        elif sys.platform == "darwin":
            self._asked = 0
            threading.Thread(target=self._run_mac_volume, daemon=True).start()
            threading.Thread(target=self._run_mac_song, daemon=True).start()

    def state(self):
        self._asked = time.monotonic()
        return {"song": self.song, "volume": self.volume}

    def set_volume(self, level):
        if isinstance(level, bool) or not isinstance(level, int) or not 0 <= level <= 100:
            raise ValueError("bad volume")
        self._jobs.put(level)

    def refresh(self):
        self._jobs.put(None)

    def _warn(self, what, e):
        if what not in self._warned:
            self._warned.add(what)
            print(f"{what} unavailable: {type(e).__name__}: {e}")

    def _phone_is_looking(self):
        """Reading these on a Mac starts a small program, so rest while no phone is connected."""
        return self._asked and time.monotonic() - self._asked < 15

    def _run_mac_volume(self):
        import mac
        while True:
            level = None
            try:
                level = self._jobs.get(timeout=2)
                while True:
                    newer = self._jobs.get_nowait()
                    level = newer if newer is not None else level
            except queue.Empty:
                pass
            try:
                if level is not None:
                    mac.set_volume(level)
                if level is not None or self._phone_is_looking():
                    self.volume = mac.volume()
            except Exception as e:
                self.volume = None
                self._warn("Volume level", e)

    def _run_mac_song(self):
        import mac
        while True:
            time.sleep(2)
            if not self._phone_is_looking():
                continue
            try:
                self.song = mac.song()
            except Exception as e:
                self.song = None
                self._warn("Song title", e)
                time.sleep(10)

    def _run(self):
        sys.coinit_flags = 0        # both libraries share this multithreaded apartment
        endpoint = manager = None
        try:
            import comtypes
            from pycaw.api.endpointvolume import IAudioEndpointVolume
            from pycaw.utils import AudioUtilities

            def endpoint():         # looked up each time, so headphones just work
                dev = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(0, 1)
                return dev.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL,
                                    None).QueryInterface(IAudioEndpointVolume)
        except Exception as e:
            self._warn("Volume level", e)
        try:
            from winrt.windows.media.control import (
                GlobalSystemMediaTransportControlsSessionManager as Manager)
            manager = self._wait(Manager.request_async())
        except Exception as e:
            self._warn("Song title", e)

        while True:
            level = None
            try:
                level = self._jobs.get(timeout=1)
                while True:         # a dragged slider sends many; keep the newest
                    newer = self._jobs.get_nowait()
                    level = newer if newer is not None else level
            except queue.Empty:
                pass
            if endpoint:
                try:
                    v = endpoint()
                    if level is not None:
                        v.SetMasterVolumeLevelScalar(level / 100, None)
                        if level and v.GetMute():
                            v.SetMute(0, None)
                    self.volume = {"level": round(v.GetMasterVolumeLevelScalar() * 100),
                                   "muted": bool(v.GetMute())}
                    del v
                except Exception as e:      # for example, no speakers connected
                    self.volume = None
                    self._warn("Volume level", e)
            if manager:
                try:
                    self.song = self._read_song(manager)
                except Exception as e:      # the player may have just closed
                    self.song = None
                    self._warn("Song title", e)

    @staticmethod
    def _wait(op):
        end = time.monotonic() + 3
        while int(op.status) == 0:          # 0 = still running
            if time.monotonic() > end:
                raise TimeoutError("no answer from Windows")
            time.sleep(0.01)
        return op.get_results()

    def _read_song(self, manager):
        s = manager.get_current_session()
        if s is None:
            return None
        playing = int(s.get_playback_info().playback_status) == 4
        p = self._wait(s.try_get_media_properties_async())
        if p is None or not p.title:
            return None
        return {"title": p.title, "artist": p.artist or "", "playing": playing}
