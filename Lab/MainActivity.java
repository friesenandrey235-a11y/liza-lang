package dev.developinglab.liza;

import android.app.Activity;
import android.os.Bundle;
import android.webkit.*;
import android.graphics.Insets;
import android.view.WindowInsets;
import java.io.IOException;
import java.util.Arrays;

public final class MainActivity extends Activity {
    private static final String BASE = "https://appassets.androidplatform.net/";
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        WebView view = new WebView(this);
        if (android.os.Build.VERSION.SDK_INT >= 35) {
            view.setOnApplyWindowInsetsListener((v, wi) -> {
                Insets i = wi.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                v.setPadding(i.left,i.top,i.right,i.bottom);
                return wi;
            });
        }
        WebSettings settings = view.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setBlockNetworkLoads(true);
        view.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req) {
                return true;
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest req) {
                String url = req.getUrl().toString();
                for (String file : Arrays.asList("index.html","style.css","app.js","runtime.js","lessons.js")) {
                    if (url.equals(BASE + file)) {
                        String mime = file.endsWith(".js") ? "application/javascript" :
                            file.endsWith(".css") ? "text/css" : "text/html";
                        try { return new WebResourceResponse(mime,"UTF-8",getAssets().open(file)); }
                        catch (IOException ignored) { break; }
                    }
                }
                return new WebResourceResponse("text/plain","UTF-8",null);
            }
        });
        setContentView(view);
        view.loadUrl(BASE+"index.html");
    }
}
