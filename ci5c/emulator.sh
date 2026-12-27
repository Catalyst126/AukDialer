set -euo pipefail
tools=$(find "$ANDROID_HOME/cmdline-tools" -name avdmanager -type f | sort -V | tail -1)
export PATH="$(dirname "$tools"):$PATH"
export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$PATH"
export ANDROID_USER_HOME="$HOME/.android"
export ANDROID_AVD_HOME="$ANDROID_USER_HOME/avd"
export ANDROID_EMULATOR_HOME="$ANDROID_USER_HOME"
mkdir -p "$ANDROID_AVD_HOME"
image="system-images;android-35;google_apis;x86_64"
sudo chmod 666 /dev/kvm
sdkmanager "emulator" "$image" | tail -c 500
echo no | avdmanager create avd -n trial -k "$image" --device pixel_5 --path "$ANDROID_AVD_HOME/trial.avd"
avdmanager list avd
if ! test -s "$ANDROID_AVD_HOME/trial.ini"; then
  printf 'avd.ini.encoding=UTF-8\npath=%s/trial.avd\ntarget=android-35\n' "$ANDROID_AVD_HOME" > "$ANDROID_AVD_HOME/trial.ini"
fi
test -s "$ANDROID_AVD_HOME/trial.avd/config.ini"
emulator -list-avds | grep trial
emulator @trial -no-window -no-audio -no-snapshot -no-boot-anim -gpu swiftshader -cores 2 -memory 3072 -camera-back none -camera-front none >"$RUNNER_TEMP/emulator.log" 2>&1 &
pid=$!
trap 'adb emu kill || kill "$pid" || true' EXIT
sleep 4
kill -0 "$pid"
timeout 240 bash -c 'adb wait-for-device; until [ "$(adb shell getprop sys.boot_completed | tr -d "\r")" = 1 ]; do sleep 2; done'
adb root
sleep 2
adb wait-for-device
adb shell id
sleep 15
adb shell input keyevent 82
adb shell wm dismiss-keyguard || true

adb shell wm size
adb shell wm density
adb shell settings get system font_scale
adb shell wm user-rotation
adb shell dumpsys role | grep -A5 'android.app.role.DIALER'
adb shell settings put system screen_off_timeout 1800000
adb shell wm size 1080x2400
adb shell wm density 396
adb shell settings put system font_scale 0.85
adb shell cmd uimode night yes
adb shell wm user-rotation lock 0
sleep 8
adb shell wm size
adb shell wm density
adb shell settings get system font_scale
adb install -g "$1"
python3 -u "$(dirname "$0")/run.py" "$2" "$1"
