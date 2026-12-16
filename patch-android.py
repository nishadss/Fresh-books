import glob, os, re, time
from datetime import datetime

# 1. Patch AndroidManifest.xml: add CAMERA permission + ACTION_SEND intent-filters for PDF & Images
mf_path = 'android/app/src/main/AndroidManifest.xml'
with open(mf_path, 'r', encoding='utf-8') as f:
    mf = f.read()

cam_perms = (
    '    <uses-permission android:name="android.permission.CAMERA" />\n'
    '    <uses-feature android:name="android.hardware.camera" android:required="false" />'
)
if 'android.permission.CAMERA' not in mf:
    mf = mf.replace(
        '<uses-permission android:name="android.permission.INTERNET" />',
        '<uses-permission android:name="android.permission.INTERNET" />\n' + cam_perms,
        1
    )

share_intents = (
    '            <intent-filter>\n'
    '                <action android:name="android.intent.action.SEND" />\n'
    '                <category android:name="android.intent.category.DEFAULT" />\n'
    '                <data android:mimeType="application/pdf" />\n'
    '            </intent-filter>\n'
    '            <intent-filter>\n'
    '                <action android:name="android.intent.action.SEND" />\n'
    '                <category android:name="android.intent.category.DEFAULT" />\n'
    '                <data android:mimeType="image/*" />\n'
    '            </intent-filter>'
)
if 'android.intent.action.SEND' not in mf:
    mf = mf.replace('</intent-filter>', '</intent-filter>\n' + share_intents, 1)

with open(mf_path, 'w', encoding='utf-8') as f:
    f.write(mf)

# 2. Patch MainActivity.java: request runtime CAMERA permission + forward shared PDF/Image to JS
ma_files = glob.glob('android/app/src/main/java/**/MainActivity.java', recursive=True)
assert ma_files, 'MainActivity.java not found'
ma_path = ma_files[0]
with open(ma_path, 'r', encoding='utf-8') as f:
    orig_ma = f.read()
pkg_line = [l.strip() for l in orig_ma.splitlines() if l.strip().startswith('package ')][0]

java_body = """
import android.Manifest;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.OpenableColumns;
import android.util.Base64;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;
import com.getcapacitor.BridgeActivity;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;

public class MainActivity extends BridgeActivity {
    private static final int REQ_CAMERA = 1001;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(this, new String[]{ Manifest.permission.CAMERA }, REQ_CAMERA);
        }
        handleShareIntent(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleShareIntent(intent);
    }

    private void handleShareIntent(Intent intent) {
        if (intent == null) return;
        if (!Intent.ACTION_SEND.equals(intent.getAction())) return;
        Uri uri = intent.getParcelableExtra(Intent.EXTRA_STREAM);
        String sharedText = intent.getStringExtra(Intent.EXTRA_TEXT);
        if (uri == null && (sharedText == null || sharedText.isEmpty())) return;

        new Thread(() -> {
            try {
                JSONObject payload = new JSONObject();
                if (sharedText != null) payload.put("text", sharedText);
                if (uri != null) {
                    String mime = getContentResolver().getType(uri);
                    if (mime == null || mime.isEmpty()) mime = intent.getType();
                    if (mime == null || mime.isEmpty()) mime = "application/pdf";
                    String fileName = getDisplayName(uri);
                    if (fileName == null || fileName.isEmpty()) {
                        fileName = mime.contains("pdf") ? "shared_bill.pdf" : "shared_bill.jpg";
                    }
                    InputStream is = getContentResolver().openInputStream(uri);
                    if (is != null) {
                        ByteArrayOutputStream bos = new ByteArrayOutputStream();
                        byte[] buf = new byte[16384];
                        int n;
                        while ((n = is.read(buf)) > 0) bos.write(buf, 0, n);
                        is.close();
                        String b64 = Base64.encodeToString(bos.toByteArray(), Base64.NO_WRAP);
                        payload.put("name", fileName);
                        payload.put("type", mime);
                        payload.put("base64", b64);
                    }
                }
                deliverToWebView(payload.toString(), 0);
            } catch (Exception ignored) {}
        }).start();
    }

    private void deliverToWebView(String jsonStr, int attempt) {
        if (attempt > 20) return;
        new Handler(Looper.getMainLooper()).postDelayed(() -> {
            try {
                if (getBridge() != null && getBridge().getWebView() != null) {
                    String js = "(function(){var p=" + jsonStr + ";window.__pendingNativeSharedBill=p;if(typeof window.__receiveNativeSharedBill==='function'){return window.__receiveNativeSharedBill(p)?'OK':'WAIT';}return 'WAIT';})();";
                    getBridge().getWebView().evaluateJavascript(js, val -> {
                        if (val == null || !val.contains("OK")) {
                            deliverToWebView(jsonStr, attempt + 1);
                        }
                    });
                } else {
                    deliverToWebView(jsonStr, attempt + 1);
                }
            } catch (Exception e) {
                deliverToWebView(jsonStr, attempt + 1);
            }
        }, attempt == 0 ? 700 : 800);
    }

    private String getDisplayName(Uri uri) {
        String res = null;
        try (Cursor c = getContentResolver().query(uri, null, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                int idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (idx >= 0) res = c.getString(idx);
            }
        } catch (Exception ignored) {}
        return res;
    }
}
"""

with open(ma_path, 'w', encoding='utf-8') as f:
    f.write(pkg_line + '\n' + java_body)

# 3. Patch android/app/build.gradle: auto-increment versionCode + permanent signing keystore (zero-uninstall updates!)
gradle_path = 'android/app/build.gradle'
if os.path.exists(gradle_path):
    with open(gradle_path, 'r', encoding='utf-8') as f:
        gr = f.read()
    v_code = int(time.time() // 60)
    v_name = datetime.utcnow().strftime('%Y.%m.%d')
    gr = re.sub(r'versionCode\s+\d+', f'versionCode {v_code}', gr, count=1)
    gr = re.sub(r'versionName\s+"[^"]*"', f'versionName "{v_name}"', gr, count=1)

    ks_candidates = [
        os.path.abspath('../freshbooks-signing.keystore'),
        os.path.abspath('freshbooks-signing.keystore')
    ]
    ks_found = next((p for p in ks_candidates if os.path.exists(p)), None)
    if ks_found and 'signingConfigs' not in gr:
        ks_esc = ks_found.replace('\\', '/')
        signing_block = f"""    signingConfigs {{
        debug {{
            storeFile file("{ks_esc}")
            storePassword "freshbooks2026"
            keyAlias "freshbooks"
            keyPassword "freshbooks2026"
        }}
    }}
    buildTypes {{"""
        gr = gr.replace('    buildTypes {', signing_block, 1)
        print('Configured permanent signing keystore:', ks_esc)
    with open(gradle_path, 'w', encoding='utf-8') as f:
        f.write(gr)
    print(f'Patched build.gradle (versionCode={v_code}, versionName={v_name})')

print('Patched AndroidManifest.xml and', ma_path)
