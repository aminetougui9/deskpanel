package com.deskpanel.app;

import java.io.ByteArrayOutputStream;
import java.io.Closeable;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;

/** A small web address inside the phone that passes each request to the PC over Bluetooth. */
final class Bridge implements Closeable {
    interface Link extends Closeable {
        InputStream in() throws IOException;
        OutputStream out() throws IOException;
    }
    interface Dialer { Link dial() throws IOException; }

    private static final int LIMIT = 8100000;
    private final ServerSocket server;
    private final Dialer dialer;
    private Link link;
    private long failedAt;
    private volatile boolean closed;

    Bridge(Dialer dialer) throws IOException {
        this.dialer = dialer;
        server = new ServerSocket(0, 20, InetAddress.getByName("127.0.0.1"));
        Thread t = new Thread(new Runnable() { @Override public void run() { accept(); } }, "bridge");
        t.setDaemon(true);
        t.start();
    }

    int port() { return server.getLocalPort(); }

    private void accept() {
        while (!closed) {
            try {
                final Socket s = server.accept();
                Thread t = new Thread(new Runnable() { @Override public void run() { handle(s); } });
                t.setDaemon(true);
                t.start();
            } catch (IOException e) { if (closed) return; }
        }
    }

    /** On any failure the browser connection just closes, which the page shows as "can't reach". */
    private void handle(Socket s) {
        try {
            s.setSoTimeout(30000);
            byte[] request = readRequest(s.getInputStream());
            if (request != null) {
                byte[] reply = exchange(request);
                s.getOutputStream().write(reply);
                s.getOutputStream().flush();
            }
        } catch (IOException ignored) {
        } finally { quietly(s); }
    }

    static byte[] readRequest(InputStream in) throws IOException {
        ByteArrayOutputStream all = new ByteArrayOutputStream();
        int c, end = 0;
        while (end < 4) {
            c = in.read();
            if (c < 0) return null;
            all.write(c);
            if (all.size() > 64000) throw new IOException("headers too long");
            end = c == (end % 2 == 0 ? '\r' : '\n') ? end + 1 : c == '\r' ? 1 : 0;
        }
        int length = 0;
        for (String line : all.toString("ISO-8859-1").split("\r\n"))
            if (line.regionMatches(true, 0, "Content-Length:", 0, 15)) {
                try { length = Integer.parseInt(line.substring(15).trim()); }
                catch (NumberFormatException e) { throw new IOException("bad length"); }
            }
        if (length < 0 || all.size() + (long) length > LIMIT) throw new IOException("too large");
        byte[] buf = new byte[16384];
        while (length > 0) {
            int n = in.read(buf, 0, Math.min(buf.length, length));
            if (n < 0) throw new IOException("cut short");
            all.write(buf, 0, n);
            length -= n;
        }
        return all.toByteArray();
    }

    /** One request at a time over the single Bluetooth link. */
    private synchronized byte[] exchange(byte[] request) throws IOException {
        if (closed) throw new IOException("closed");
        if (link == null) {
            if (System.currentTimeMillis() - failedAt < 3000) throw new IOException("not connected");
            try { link = dialer.dial(); }
            catch (IOException e) { failedAt = System.currentTimeMillis(); throw e; }
            if (closed) { drop(); throw new IOException("closed"); }
        }
        try {
            OutputStream out = link.out();
            int n = request.length;
            out.write(new byte[] {(byte) (n >>> 24), (byte) (n >>> 16), (byte) (n >>> 8), (byte) n});
            out.write(request);
            out.flush();
            DataInputStream in = new DataInputStream(link.in());
            int size = in.readInt();
            if (size <= 0 || size > LIMIT + 100000) throw new IOException("bad reply");
            byte[] reply = new byte[size];
            in.readFully(reply);
            return reply;
        } catch (IOException e) { drop(); throw e; }     // never resend: a button could fire twice
    }

    private void drop() { quietly(link); link = null; }

    private static void quietly(Closeable c) {
        if (c != null) try { c.close(); } catch (IOException ignored) { }
    }

    @Override public void close() {
        closed = true;
        quietly(server);
        quietly(link);
    }
}
