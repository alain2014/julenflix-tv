set -x
mkdir -p shots
export ANDROID_AVD_HOME=$HOME/.android/avd; mkdir -p $ANDROID_AVD_HOME
bash .github/tmp/servidor.sh > shots/servidor.txt 2>&1 & SRV=$!
export PATH=$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$PATH
IMG="system-images;android-34;android-tv;x86"
yes | sdkmanager --licenses >/dev/null
sdkmanager "$IMG" emulator platform-tools >/dev/null
echo no | avdmanager create avd -n tv -k "$IMG" -d tv_1080p --force
mkdir -p ~/.android; [ -f ~/.android/adbkey ] || adb keygen ~/.android/adbkey
adb start-server
emulator -avd tv -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect -memory 3072 > shots/emulador.txt 2>&1 &
timeout 90 adb wait-for-device || { tail -30 shots/emulador.txt; exit 1; }
timeout 300 sh -c 'until [ "$(adb shell getprop sys.boot_completed | tr -d "\r")" = 1 ]; do sleep 3; done'
sleep 30
wait $SRV || { cat shots/servidor.txt; exit 1; }
P=com.julenflix.tv.debug
adb install -r apks/B.apk
SID=$(curl -s http://localhost:8096/System/Info/Public | jq -r .Id | sed -E 's/(.{8})(.{4})(.{4})(.{4})(.{12})/\1-\2-\3-\4-\5/')
uu() { sed -E "s/(.{8})(.{4})(.{4})(.{4})(.{12})/\1-\2-\3-\4-\5/"; }
AID=$(jq -r .User.Id /tmp/alain.json | uu); ATK=$(jq -r .AccessToken /tmp/alain.json); ATAG=$(jq -r .User.PrimaryImageTag /tmp/alain.json)
V=$(curl -s http://localhost:8096/System/Info/Public | jq -r .Version)
echo "{\"version\":2,\"servers\":{\"$SID\":{\"name\":\"Julenflix & Nahia\",\"address\":\"http://10.0.2.2:8096\",\"version\":\"$V\",\"last_refreshed\":0,\"users\":{\"$AID\":{\"name\":\"Alain\",\"last_used\":1,\"image_tag\":\"$ATAG\",\"access_token\":\"$ATK\"}}}}}" > store.json
adb push store.json /data/local/tmp/store.json; adb shell chmod 644 /data/local/tmp/store.json
adb shell run-as $P mkdir -p files
adb shell run-as $P cp /data/local/tmp/store.json files/authentication_store.json
shot() { sleep ${2:-2}; adb exec-out screencap -p > shots/$1.png; }
k() { for x in "$@"; do adb shell input keyevent KEYCODE_$x; sleep 0.7; done; }
adb shell cmd locale set-app-locales $P --locales es-ES
adb logcat -c
abrir() { adb shell am force-stop $P; adb shell monkey -p $P -c android.intent.category.LEANBACK_LAUNCHER 1; sleep 25; }
abrir; shot 1-perfiles
k DPAD_LEFT DPAD_LEFT DPAD_LEFT DPAD_LEFT DPAD_CENTER; shot 2-inicio 25
k DPAD_DOWN DPAD_DOWN; shot 3-filas 3
k DPAD_UP DPAD_UP DPAD_UP DPAD_UP; shot 4-barra 3
k DPAD_LEFT; shot 5-perfil-enfocado 2
k DPAD_RIGHT DPAD_RIGHT; shot 6-buscar-enfocado 2
k DPAD_CENTER; shot 7-buscar 8
. /tmp/fn.sh; visto $(id Sintel); visto $(id "Big Buck Bunny") DELETE
abrir; shot 8-fondo-claro 10
adb logcat -d | grep -iE "AndroidRuntime|jellyfin" | tail -500 > shots/log.txt
adb emu kill
set +x
cat shots/servidor.txt | tail -25
for f in shots/*.png; do
  n=$(basename $f .png); docker cp -q $f jf:/tmp/s.png
  docker exec jf /usr/lib/jellyfin-ffmpeg/ffmpeg -loglevel error -y -i /tmp/s.png -vf scale=1280:-2 -q:v 4 /tmp/s.jpg
  echo "@@INI $n"; docker exec jf base64 -w 4000 /tmp/s.jpg; echo "@@FIN"
done
echo "@@LOG"; grep -E "FATAL|AndroidRuntime" shots/log.txt | head -40
true
