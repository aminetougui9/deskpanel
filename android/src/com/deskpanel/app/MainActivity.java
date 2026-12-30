package com.deskpanel.app;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothSocket;
import android.content.ActivityNotFoundException;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/** Shows the panel served by the PC, full screen, and keeps the display on. */
public class MainActivity extends Activity {
    // Pages bundled in the app are served under this reserved address, never from the network.
    private static final String LOCAL = "https://appassets.androidplatform.net/";
    private static final String LINK = "http://\\d{1,3}(\\.\\d{1,3}){3}:\\d{2,5}/#[A-Za-z0-9_-]{20,64}";

    private WebView web;
    private SharedPreferences prefs;
    private PermissionRequest cameraRequest;
    private ValueCallback<Uri[]> picture;
    private Bridge bridge;      // only while using Bluetooth

    // Announced by bluetooth.py on the PC, which also uses these channels.
    private static final UUID SERVICE = UUID.fromString("7d0c5a52-3f0e-4b7c-9a63-de5c9a2e1b01");
    private static final int[] CHANNELS = {22, 23, 24};
    private static final String BT_PERMISSION = "android.permission.BLUETOOTH_CONNECT";

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("panel", MODE_PRIVATE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(7, 13, 12));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setTextZoom(100);
        web.setWebViewClient(new Client());
        web.setWebChromeClient(new Chrome());
        setContentView(web);
        open();
    }

    private void open() {
        String link = prefs.getString("link", null);
        web.loadUrl(link == null ? LOCAL + "setup.html" : base() + link.substring(link.indexOf('#')));
    }

    /** Where the panel is: on the PC over Wi-Fi, or behind the Bluetooth bridge. */
    private String base() {
        String pc = prefs.getString("bluetooth", null), link = prefs.getString("link", "");
        if (pc == null) {
            stopBridge();
            int hash = link.indexOf('#');
            return hash < 0 ? "" : link.substring(0, hash);
        }
        if (bridge == null) {
            try { bridge = new Bridge(new Dialer(pc)); }
            catch (IOException e) { return "http://127.0.0.1:9/"; }     // shows "can't reach"
        }
        return "http://127.0.0.1:" + bridge.port() + "/";
    }

    private void stopBridge() {
        if (bridge != null) bridge.close();
        bridge = null;
    }

    private static class Dialer implements Bridge.Dialer {
        private final String address;
        Dialer(String address) { this.address = address; }

        @Override public Bridge.Link dial() throws IOException {
            BluetoothAdapter adapter = BluetoothAdapter.getDefaultAdapter();
            if (adapter == null) throw new IOException("no Bluetooth");
            try {
                BluetoothDevice pc = adapter.getRemoteDevice(address);
                try { return connect(pc.createRfcommSocketToServiceRecord(SERVICE)); }
                catch (IOException notAnnounced) {
                    for (int channel : CHANNELS) {
                        try {
                            return connect((BluetoothSocket) BluetoothDevice.class
                                .getMethod("createRfcommSocket", int.class).invoke(pc, channel));
                        } catch (ReflectiveOperationException e) { throw notAnnounced; }
                        catch (IOException tryNext) { }
                    }
                    throw notAnnounced;
                }
            } catch (SecurityException e) { throw new IOException("not allowed", e); }
        }

        private static Bridge.Link connect(final BluetoothSocket s) throws IOException {
            try { s.connect(); }
            catch (IOException e) { try { s.close(); } catch (IOException ignored) { } throw e; }
            return new Bridge.Link() {
                @Override public InputStream in() throws IOException { return s.getInputStream(); }
                @Override public OutputStream out() throws IOException { return s.getOutputStream(); }
                @Override public void close() throws IOException { s.close(); }
            };
        }
    }

    private void useWifi() {
        prefs.edit().remove("bluetooth").apply();
        open();
    }

    private void useBluetooth() {
        if (Build.VERSION.SDK_INT >= 31 && checkSelfPermission(BT_PERMISSION) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[] {BT_PERMISSION}, 2);
            return;
        }
        BluetoothAdapter adapter = BluetoothAdapter.getDefaultAdapter();
        if (adapter == null || !adapter.isEnabled()) {
            say("Turn on Bluetooth", "Turn on Bluetooth on this phone, then try again.");
            return;
        }
        if (prefs.getString("link", null) == null) {
            say("Scan the code first", "Scan the pairing code on your PC once. It works without Wi-Fi. Then choose Bluetooth.");
            return;
        }
        final List<BluetoothDevice> found = new ArrayList<BluetoothDevice>(adapter.getBondedDevices());
        if (found.isEmpty()) {
            say("Pair the PC first", "In your phone's Bluetooth settings, pair with your PC. Then try again.");
            return;
        }
        String[] names = new String[found.size()];
        for (int i = 0; i < names.length; i++) {
            String name = found.get(i).getName();
            names[i] = name == null ? found.get(i).getAddress() : name;
        }
        new AlertDialog.Builder(this).setTitle("Choose your PC")
            .setItems(names, new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int i) {
                stopBridge();
                prefs.edit().putString("bluetooth", found.get(i).getAddress()).apply();
                open();
            } }).show();
    }

    private void say(String title, String text) {
        new AlertDialog.Builder(this).setTitle(title).setMessage(text).setPositiveButton("OK", null).show();
    }

    private boolean onLocalPage() {
        String u = web.getUrl();
        return u != null && u.startsWith(LOCAL);
    }

    private class Client extends WebViewClient {
        @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            if (!u.toString().startsWith(LOCAL)) return null;
            String p = u.getPath();
            try {
                if ("/setup.html".equals(p))
                    return new WebResourceResponse("text/html", "utf-8", getAssets().open("setup.html"));
                if ("/jsQR.js".equals(p))
                    return new WebResourceResponse("text/javascript", "utf-8", getAssets().open("jsQR.js"));
            } catch (IOException ignored) { }
            return new WebResourceResponse("text/plain", "utf-8", new ByteArrayInputStream(new byte[0]));
        }

        @Override public boolean shouldOverrideUrlLoading(WebView v, String url) {
            if (url.startsWith(LOCAL)) {
                if (!onLocalPage()) return true;        // the PC's page may not drive the app
                Uri u = Uri.parse(url);
                if ("/pair".equals(u.getPath())) {
                    String link = u.getQueryParameter("link");
                    if (link != null && link.matches(LINK)) {
                        prefs.edit().putString("link", link).apply();
                        open();
                    }
                    return true;
                }
                if ("/retry".equals(u.getPath())) { open(); return true; }
                if ("/bluetooth".equals(u.getPath())) { useBluetooth(); return true; }
                if ("/wifi".equals(u.getPath())) { useWifi(); return true; }
                return false;
            }
            String base = base();
            return base.isEmpty() || !url.startsWith(base);     // stay on the panel
        }

        @Override public void onReceivedError(WebView v, int code, String text, String url) {
            if (!url.startsWith(LOCAL)) web.loadUrl(LOCAL + "setup.html?offline="
                + (prefs.contains("bluetooth") ? "bluetooth" : "wifi"));
        }

        @Override public void onPageFinished(WebView v, String url) {
            // Already full screen here, so the page's own button is not needed.
            if (!url.startsWith(LOCAL))
                web.evaluateJavascript("document.body.classList.remove('canfull')", null);
        }
    }

    private class Chrome extends WebChromeClient {
        /** Lets the settings page pick a background picture. */
        @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> done, FileChooserParams params) {
            if (picture != null) picture.onReceiveValue(null);
            picture = done;
            try { startActivityForResult(params.createIntent(), 3); }
            catch (ActivityNotFoundException e) { picture = null; return false; }
            return true;
        }

        @Override public void onPermissionRequest(final PermissionRequest r) {
            runOnUiThread(new Runnable() { @Override public void run() {
                String[] want = r.getResources();
                if (!r.getOrigin().toString().startsWith(LOCAL.substring(0, LOCAL.length() - 1))
                        || want.length != 1 || !PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(want[0])) {
                    r.deny();
                } else if (Build.VERSION.SDK_INT < 23
                        || checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
                    r.grant(want);
                } else {
                    cameraRequest = r;
                    requestPermissions(new String[] {Manifest.permission.CAMERA}, 1);
                }
            } });
        }
    }

    @Override protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (code != 3 || picture == null) return;
        picture.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result, data));
        picture = null;
    }

    @Override public void onRequestPermissionsResult(int code, String[] names, int[] results) {
        if (code == 2) {
            if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) useBluetooth();
            else say("Bluetooth is blocked", "Allow Nearby devices for DeskPanel in your phone's app settings.");
            return;
        }
        PermissionRequest r = cameraRequest;
        cameraRequest = null;
        if (r == null) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) r.grant(r.getResources());
        else r.deny();
    }

    @Override public void onBackPressed() {
        String u = web.getUrl();
        if (u != null && u.contains("/edit")) { open(); return; }
        final boolean bt = prefs.contains("bluetooth");
        new AlertDialog.Builder(this).setTitle("DeskPanel")
            .setItems(new String[] {"Reload the panel", bt ? "Switch to Wi-Fi" : "Switch to Bluetooth", "Pair with a PC", "Close the app"},
                new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int i) {
                    if (i == 0) open();
                    else if (i == 1) { if (bt) useWifi(); else useBluetooth(); }
                    else if (i == 2) web.loadUrl(LOCAL + "setup.html");
                    else finish();
                } }).show();
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused) getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    @Override protected void onPause() { super.onPause(); web.onPause(); }
    @Override protected void onResume() { super.onResume(); web.onResume(); }
    @Override protected void onDestroy() { stopBridge(); web.destroy(); super.onDestroy(); }
}
