#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
[[ -n "$SDK" ]] || { echo 'Android SDK required'; exit 1; }
PLATFORM="$SDK/platforms/android-35/android.jar"
TOOLS="$SDK/build-tools/35.0.0"
[[ -f "$PLATFORM" && -x "$TOOLS/aapt2" ]] || { echo 'Install platforms;android-35 and build-tools;35.0.0'; exit 1; }
mkdir -p build/classes build/dex build/test
javac -d build/test src/com/spardhaai/study/NavigationPolicy.java test/com/spardhaai/study/NavigationPolicyTest.java
java -cp build/test com.spardhaai.study.NavigationPolicyTest
"$TOOLS/aapt2" compile --dir res -o build/resources.zip
"$TOOLS/aapt2" link --manifest AndroidManifest.xml -I "$PLATFORM" --min-sdk-version 26 --target-sdk-version 35 --version-code 147 --version-name 0.14.13-beta -o build/unsigned.apk build/resources.zip
javac -source 8 -target 8 -encoding UTF-8 -cp "$PLATFORM" -d build/classes $(find src -name '*.java')
"$TOOLS/d8" --lib "$PLATFORM" --min-api 26 --output build/dex $(find build/classes -name '*.class')
(cd build/dex && zip -q -j ../unsigned.apk classes.dex)
"$TOOLS/zipalign" -f -p 4 build/unsigned.apk build/aligned.apk
# Ephemeral CI beta signing ONLY. It is not a production signing identity.
keytool -genkeypair -keystore build/beta.jks -storepass android -keypass android -alias spardha-beta -keyalg RSA -keysize 2048 -validity 90 -dname 'CN=SpardhaAI Internal Beta' >/dev/null
"$TOOLS/apksigner" sign --ks build/beta.jks --ks-pass pass:android --key-pass pass:android --out build/SpardhaAI-Android-beta.apk build/aligned.apk
"$TOOLS/apksigner" verify --verbose --print-certs build/SpardhaAI-Android-beta.apk
"$TOOLS/aapt" dump badging build/SpardhaAI-Android-beta.apk | grep -E '^(package:|sdkVersion:|targetSdkVersion:|application-label:|launchable-activity:)'
sha256sum build/SpardhaAI-Android-beta.apk > build/SpardhaAI-Android-beta.sha256
rm -f build/beta.jks
