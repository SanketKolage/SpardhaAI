#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
[[ -n "$SDK" ]] || { echo 'Android SDK required'; exit 1; }
PLATFORM="$SDK/platforms/android-36/android.jar"
TOOLS="$SDK/build-tools/35.0.0"
[[ -f "$PLATFORM" && -x "$TOOLS/aapt2" ]] || { echo 'Install platforms;android-36 and build-tools;35.0.0'; exit 1; }
rm -rf build
mkdir -p build/res/drawable-nodpi
cp ../../static/mentrix-icon-192.png build/res/drawable-nodpi/mentrix.png
mkdir -p build/classes build/dex build/test
javac -d build/test src/com/spardhaai/study/NavigationPolicy.java test/com/spardhaai/study/NavigationPolicyTest.java
java -cp build/test com.spardhaai.study.NavigationPolicyTest
"$TOOLS/aapt2" compile --dir build/res -o build/resources.zip
"$TOOLS/aapt2" link -A ../shared --manifest AndroidManifest.xml -I "$PLATFORM" --min-sdk-version 26 --target-sdk-version 36 --version-code 150 --version-name 0.14.20 -o build/unsigned.apk build/resources.zip
javac -source 8 -target 8 -encoding UTF-8 -cp "$PLATFORM" -d build/classes $(find src -name '*.java')
"$TOOLS/d8" --lib "$PLATFORM" --min-api 26 --output build/dex $(find build/classes -name '*.class')
(cd build/dex && zip -q -j ../unsigned.apk classes.dex)
"$TOOLS/zipalign" -f -p 4 build/unsigned.apk build/aligned.apk
# Ephemeral CI beta signing ONLY. It is not a production signing identity.
keytool -genkeypair -keystore build/beta.jks -storepass android -keypass android -alias spardha-beta -keyalg RSA -keysize 2048 -validity 90 -dname 'CN=Mentrix Internal Beta' >/dev/null
"$TOOLS/apksigner" sign --ks build/beta.jks --ks-pass pass:android --key-pass pass:android --out build/Mentrix-Android-beta.apk build/aligned.apk
"$TOOLS/apksigner" verify --verbose --print-certs build/Mentrix-Android-beta.apk
"$TOOLS/aapt" dump badging build/Mentrix-Android-beta.apk | grep -E '^(package:|sdkVersion:|targetSdkVersion:|application-label:|launchable-activity:)'
"$TOOLS/aapt2" link --proto-format -A ../shared --manifest AndroidManifest.xml -I "$PLATFORM" --min-sdk-version 26 --target-sdk-version 36 --version-code 150 --version-name 0.14.20 -o build/proto.apk build/resources.zip
mkdir -p build/module/{manifest,dex}
unzip -q build/proto.apk -d build/module
mv build/module/AndroidManifest.xml build/module/manifest/
cp build/dex/classes.dex build/module/dex/
(cd build/module && zip -qr ../base.zip .)
curl -fsSL --retry 3 https://github.com/google/bundletool/releases/download/1.18.2/bundletool-all-1.18.2.jar -o build/bundletool.jar
bundle() { java -jar build/bundletool.jar "$@"; }
aab=build/Mentrix-150-unsigned.aab
bundle build-bundle --modules=build/base.zip --output="$aab"
bundle validate --bundle="$aab"
bundle dump manifest --bundle="$aab"
jarsigner -keystore build/beta.jks -storepass android -signedjar build/test.aab "$aab" spardha-beta
jarsigner -verify build/test.aab | grep 'jar verified'
bundle build-apks --bundle=build/test.aab --output=build/test.apks --mode=universal --ks=build/beta.jks --ks-pass=pass:android --ks-key-alias=spardha-beta --key-pass=pass:android
unzip -p build/test.apks universal.apk > build/universal.apk
"$TOOLS/apksigner" verify build/universal.apk
sha256sum build/Mentrix-Android-beta.apk "$aab" > build/Mentrix-Android-beta.sha256
rm -f build/beta.jks
