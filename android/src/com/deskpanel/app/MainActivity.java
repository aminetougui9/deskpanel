package com.deskpanel.app;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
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

/** Shows the panel served by the PC, full screen, and keeps the display on. */
public class MainActivity extends Activity {
    // Pages bundled in the app are served under this reserved address, never from the network.
    private static final String LOCAL = "https://appassets.androidplatform.net/";
    private static final String LINK = "http://\\d{1,3}(\\.\\d{1,3}){3}:\\d{2,5}/#[A-Za-z0-9_-]{20,64}";

    private WebView web;
    private SharedPreferences prefs;
    private PermissionRequest cameraRequest;
    private ValueCallback<Uri[]> picture;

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
        web.loadUrl(link == null ? LOCAL + "setup.html" : link);
    }

    /** The panel's address on the PC, without the key. */
    private String base() {
        String link = prefs.getString("link", "");
        int hash = link.indexOf('#');
        return hash < 0 ? "" : link.substring(0, hash);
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
                return false;
            }
            String base = base();
            return base.isEmpty() || !url.startsWith(base);     // stay on the panel
        }

        @Override public void onReceivedError(WebView v, int code, String text, String url) {
            if (!url.startsWith(LOCAL)) web.loadUrl(LOCAL + "setup.html?offline=1");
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
        PermissionRequest r = cameraRequest;
        cameraRequest = null;
        if (r == null) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) r.grant(r.getResources());
        else r.deny();
    }

    @Override public void onBackPressed() {
        String u = web.getUrl();
        if (u != null && u.contains("/edit")) { open(); return; }
        new AlertDialog.Builder(this).setTitle("DeskPanel")
            .setItems(new String[] {"Reload the panel", "Pair with a PC", "Close the app"},
                new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int i) {
                    if (i == 0) open();
                    else if (i == 1) web.loadUrl(LOCAL + "setup.html");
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
    @Override protected void onDestroy() { web.destroy(); super.onDestroy(); }
}
