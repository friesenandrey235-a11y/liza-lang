#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
sdk="${LAB_SDK:-$PWD/build/41/sdk}"
export PATH="$sdk/jdk/bin:$PATH"
out=$PWD/build
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/classes" "$out"
cp -r Lab/assets "$tmp/assets"
python3 -m Lab.export > "$tmp/assets/lessons.js"
"$sdk/aapt2" compile --dir Lab/res -o "$tmp/res.zip"
"$sdk/aapt2" link -I "$sdk/android.jar" --manifest Lab/AndroidManifest.xml -A "$tmp/assets" "$tmp/res.zip" -o "$tmp/app.apk"
javac --release 8 -cp "$sdk/android.jar" -d "$tmp/classes" Lab/MainActivity.java
java -cp "$sdk/r8.jar" com.android.tools.r8.D8 --lib "$sdk/android.jar" --min-api 26 --output "$tmp" "$tmp"/classes/dev/developinglab/liza/*.class
python3 - "$tmp" <<'PY'
import zipfile,sys
with zipfile.ZipFile(sys.argv[1]+'/app.apk','a',zipfile.ZIP_DEFLATED) as z:
    z.write(sys.argv[1]+'/classes.dex','classes.dex')
PY
umask 077
if [ ! -f "$out/lab-debug.p12" ]; then
    python3 -c 'import secrets;print(secrets.token_hex(24))' >"$out/lab-debug.pass"
    export LAB_PASS=$(cat "$out/lab-debug.pass")
    keytool -genkeypair -keystore "$out/lab-debug.p12" -storetype PKCS12 -alias lab -storepass:env LAB_PASS -dname "CN=Liza Lab Development" -keyalg RSA -keysize 3072 -validity 3650
fi
export LAB_PASS=$(cat "$out/lab-debug.pass")
java -cp "$sdk/apksig.jar" Lab/Sign.java "$out/lab-debug.p12" "$tmp/app.apk" "$out/Liza-Lab-0.1.0.apk"
