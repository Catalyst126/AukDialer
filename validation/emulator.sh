set -euo pipefail
tools=$(find "$ANDROID_HOME/cmdline-tools" -name avdmanager -type f | sort -V | tail -1)
export PATH="$(dirname "$tools"):$PATH"
export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$PATH"
export ANDROID_USER_HOME="$HOME/.android"
export ANDROID_AVD_HOME="$ANDROID_USER_HOME/avd"
export ANDROID_EMULATOR_HOME="$ANDROID_USER_HOME"
mkdir -p "$ANDROID_AVD_HOME" shots
image="system-images;android-35;google_apis;x86_64"
sudo chown "$(id -u)" /dev/kvm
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
trap 'tail -20 "$RUNNER_TEMP/emulator.log"; adb emu kill || kill "$pid" || true' EXIT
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
adb shell settings put system screen_off_timeout 1800000
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0
adb shell wm density 320
adb shell wm size 824x1720
sleep 5
adb shell getprop | grep -E '\[ro\.(kernel|boot)\.qemu\]: \[1\]'
test "$(adb shell getprop ro.build.version.sdk | tr -d '\r')" = 35
adb shell cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.gestural || true
adb shell settings put global enable_back_animation 1
sleep 3
test "$(adb shell id -u | tr -d '\r')" = 0
adb install -g "$1"
adb shell cmd role add-role-holder --user 0 android.app.role.DIALER auk.dialer.vroot
adb shell dumpsys role | grep -A5 'android.app.role.DIALER' | tee shots/role.txt
grep -Fq auk.dialer.vroot shots/role.txt
python3 -u validation/shots.py "$2"
