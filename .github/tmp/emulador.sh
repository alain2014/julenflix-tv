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
adb install -r $(find app/build/outputs/apk/debug -name '*.apk' | head -1)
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
adb shell monkey -p $P -c android.intent.category.LEANBACK_LAUNCHER 1
sleep 25
k DPAD_LEFT DPAD_LEFT DPAD_LEFT DPAD_LEFT; shot 01-perfiles
k DPAD_CENTER; shot 02-inicio 25
k DPAD_RIGHT; shot 03-info
k DPAD_RIGHT DPAD_RIGHT DPAD_LEFT DPAD_LEFT; shot 04-vuelta-play
k DPAD_DOWN; shot 05-fila1 3
k DPAD_DOWN DPAD_RIGHT; shot 06-fila2 3
k DPAD_DOWN; shot 07-fila3 3
k DPAD_DOWN DPAD_DOWN DPAD_DOWN; shot 08-ultima 3
k DPAD_UP DPAD_UP DPAD_UP DPAD_UP DPAD_UP DPAD_UP DPAD_UP; shot 09-barra 3
k DPAD_DOWN; shot 10-hero-otra-vez 3
k DPAD_RIGHT DPAD_CENTER; shot 11-detalle 10
k BACK; shot 12-atras 10
k DPAD_CENTER; shot 13-reproducir 15
k BACK; shot 14-tras-reproducir 10
. /tmp/fn.sh; COS=$(cat /tmp/cosmos)
otra() { adb shell am force-stop $P; adb shell monkey -p $P -c android.intent.category.LEANBACK_LAUNCHER 1; sleep 15; k DPAD_LEFT DPAD_LEFT DPAD_LEFT DPAD_LEFT DPAD_CENTER; sleep 20; }
visto $(id Sintel); visto $COS DELETE
curl -sS -X POST -H "Authorization: $A" -H 'Content-Type: application/json' "$B/UserItems/$COS/UserData?userId=$ME" -d '{"PlaybackPositionTicks":2400000000}' -o /dev/null
otra; shot 15-continuar
k DPAD_CENTER; sleep 12; k DPAD_UP; shot 16-continuar-play 1
visto $COS
S=$(id "Pioneer One" Series); visto $S DELETE
visto $(curl -sS -H "Authorization: $A" "$B/Shows/$S/Episodes?userId=$ME" | jq -r '.Items[0].Id')
otra; shot 17-serie
k DPAD_CENTER; sleep 12; k DPAD_UP; shot 18-serie-play 1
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
