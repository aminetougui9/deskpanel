"""Lets the Android app reach DeskPanel over Bluetooth, with no Wi-Fi.

The app sends each request as 4 bytes of length followed by the request, and gets the
reply back the same way. Requests are answered by the same code as Wi-Fi ones, and still
need the pairing key.
"""
import io, socket, struct, sys, threading, time, uuid

SERVICE = uuid.UUID("7d0c5a52-3f0e-4b7c-9a63-de5c9a2e1b01")     # also in MainActivity.java
CHANNELS = (22, 23, 24)
LIMIT = 8_100_000
status = "Not available"


class MemorySocket:
    """Just enough of a socket for the web handler to read one request and reply."""
    def __init__(self, data):
        self.data, self.reply = data, bytearray()

    def makefile(self, *a, **k):
        return io.BytesIO(self.data)

    def sendall(self, b):
        self.reply += b

    def settimeout(self, t):
        pass


def read_exactly(conn, n):
    out = bytearray()
    while len(out) < n:
        part = conn.recv(min(65536, n - len(out)))
        if not part:
            raise ConnectionError("closed")
        out += part
    return bytes(out)


def serve(conn, handler, server):
    with conn:
        try:
            while True:
                n = struct.unpack(">I", read_exactly(conn, 4))[0]
                if not 0 < n <= LIMIT:
                    return
                sock = MemorySocket(read_exactly(conn, n))
                # Not "127.0.0.1": a Bluetooth phone must never count as this PC.
                handler(sock, ("bluetooth", 0), server)
                conn.sendall(struct.pack(">I", len(sock.reply)) + sock.reply)
        except (OSError, ValueError) as e:
            if not isinstance(e, ConnectionError):
                print(f"Bluetooth connection ended: {type(e).__name__}")


def advertise(sock):
    """Announces the service, so the phone can find which channel to use."""
    import ctypes as c
    from ctypes import wintypes as w

    class GUID(c.Structure):
        _fields_ = [("b", c.c_ubyte * 16)]

    class SockaddrBth(c.Structure):
        _pack_ = 1
        _layout_ = "ms"
        _fields_ = [("family", c.c_ushort), ("addr", c.c_ulonglong), ("service", GUID), ("port", c.c_uint32)]

    class SocketAddress(c.Structure):
        _fields_ = [("ptr", c.c_void_p), ("size", c.c_int)]

    class CsaddrInfo(c.Structure):
        _fields_ = [("local", SocketAddress), ("remote", SocketAddress), ("type", c.c_int), ("proto", c.c_int)]

    class QuerySet(c.Structure):
        _fields_ = [("size", w.DWORD), ("name", w.LPWSTR), ("service", c.POINTER(GUID)), ("version", c.c_void_p),
                    ("comment", w.LPWSTR), ("namespace", w.DWORD), ("provider", c.c_void_p), ("context", w.LPWSTR),
                    ("nprotocols", w.DWORD), ("protocols", c.c_void_p), ("query", w.LPWSTR), ("naddrs", w.DWORD),
                    ("addrs", c.POINTER(CsaddrInfo)), ("flags", w.DWORD), ("blob", c.c_void_p)]

    mac, channel = sock.getsockname()[:2]
    guid = GUID((c.c_ubyte * 16)(*SERVICE.bytes_le))
    addr = SockaddrBth(32, int(mac.replace(":", ""), 16), GUID(), channel)
    info = CsaddrInfo(SocketAddress(c.addressof(addr), c.sizeof(addr)), SocketAddress(None, 0), 1, 3)
    q = QuerySet(size=c.sizeof(QuerySet), name="DeskPanel", service=c.pointer(guid), namespace=16,
                 naddrs=1, addrs=c.pointer(info))
    ws2 = c.WinDLL("ws2_32", use_last_error=True)
    ws2.WSASetServiceW.argtypes = [c.POINTER(QuerySet), c.c_int, w.DWORD]
    if ws2.WSASetServiceW(c.byref(q), 0, 0) != 0:
        raise OSError(f"WSASetService error {c.get_last_error()}")


def listen():
    last = None
    for ch in CHANNELS:
        s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        try:
            s.bind(("00:00:00:00:00:00", ch))
            s.listen(2)
            return s, ch
        except OSError as e:
            last = e
            s.close()
    raise last


def run(handler, server):
    global status
    noted = ""
    while True:
        try:
            s, ch = listen()
            try:
                advertise(s)
                status = "Ready"
            except Exception as e:      # the app can still try the known channels
                status = "Ready, but not announced"
                print(f"Bluetooth announcement failed: {e}")
            print(f"Bluetooth ready on channel {ch}")
            with s:
                while True:
                    conn, _ = s.accept()
                    print("A phone connected over Bluetooth")
                    threading.Thread(target=serve, args=(conn, handler, server), daemon=True).start()
        except OSError as e:            # Bluetooth is off or missing: look again later
            status = "Off or not available on this PC"
            if str(e) != noted:
                noted = str(e)
                print(f"Bluetooth not available: {e}")
        time.sleep(20)


def start(handler, server):
    if sys.platform == "win32" and hasattr(socket, "AF_BLUETOOTH"):
        threading.Thread(target=run, args=(handler, server), daemon=True).start()
