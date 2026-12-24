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
go() { adb shell monkey -p $P -c android.intent.category.LEANBACK_LAUNCHER 1 >/dev/null; }
rec() { adb shell screenrecord --size 1280x720 --bit-rate 12000000 --time-limit $2 /data/local/tmp/$1.mp4 & RP=$!; sleep 2; }
fin() { wait $RP; sleep 1; adb pull /data/local/tmp/$1.mp4 shots/$1.mp4; }
adb logcat -c
# calentar una vez para que la compilacion JIT no cuente
go; sleep 20; adb shell am force-stop $P; sleep 3
rec 1-perfiles 14; go; fin 1-perfiles
adb shell am force-stop $P; sleep 3
rec 2-saltar 10; go; sleep 2.5; k DPAD_CENTER; fin 2-saltar
k DPAD_LEFT DPAD_LEFT DPAD_LEFT DPAD_LEFT DPAD_CENTER; shot 3-dentro 20
k HOME; sleep 3
rec 4-volver 8; go; fin 4-volver
adb shell am force-stop $P; sleep 3
rec 5-directo 18; go; fin 5-directo
adb logcat -d > shots/log.txt
adb emu kill
set +x
for f in shots/*.mp4; do n=$(basename $f); echo "@@INI $n"; base64 -w 4000 $f; echo "@@FIN"; done
for f in shots/*.png; do n=$(basename $f); docker cp -q $f jf:/tmp/s.png; docker exec jf /usr/lib/jellyfin-ffmpeg/ffmpeg -loglevel error -y -i /tmp/s.png -vf scale=1280:-2 /tmp/s.jpg; echo "@@INI $n.jpg"; docker exec jf base64 -w 4000 /tmp/s.jpg; echo "@@FIN"; done
echo "@@LOG"; grep -E "FATAL|AndroidRuntime|ntro|SoundPool|Opening next|StartupActivity|Skipped .* frames" shots/log.txt | head -120
true
