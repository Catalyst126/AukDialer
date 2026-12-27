set -euo pipefail
tools=$(find "$ANDROID_HOME/cmdline-tools" -name avdmanager -type f | sort -V | tail -1)
export PATH="$(dirname "$tools"):$PATH"
export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$PATH"
export ANDROID_USER_HOME="$HOME/.android"
export ANDROID_AVD_HOME="$ANDROID_USER_HOME/avd"
export ANDROID_EMULATOR_HOME="$ANDROID_USER_HOME"
mkdir -p "$ANDROID_AVD_HOME"
image="system-images;android-$1;google_apis;x86_64"
sudo chmod 666 /dev/kvm
sdkmanager "emulator" "$image" | tail -c 500
echo no | avdmanager create avd -n trial -k "$image" --device pixel_5 --path "$ANDROID_AVD_HOME/trial.avd"
avdmanager list avd
if ! test -s "$ANDROID_AVD_HOME/trial.ini"; then
  printf 'avd.ini.encoding=UTF-8\npath=%s/trial.avd\ntarget=android-%s\n' "$ANDROID_AVD_HOME" "$1" > "$ANDROID_AVD_HOME/trial.ini"
fi
test -s "$ANDROID_AVD_HOME/trial.avd/config.ini"
emulator -list-avds | grep trial
emulator @trial -no-window -no-audio -no-snapshot -no-boot-anim -gpu swiftshader -cores 2 -memory 3072 -camera-back none -camera-front none >"$RUNNER_TEMP/emulator.log" 2>&1 &
pid=$!
trap 'adb emu kill || kill "$pid" || true' EXIT
sleep 4
kill -0 "$pid"
timeout 240 bash -c 'adb wait-for-device; until [ "$(adb shell getprop sys.boot_completed | tr -d "\r")" = 1 ]; do sleep 2; done'
adb shell wm dismiss-keyguard
test "$(adb shell getprop ro.build.version.sdk | tr -d '\r')" = "$1"
adb shell cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.threebutton
sleep 3
adb shell settings get secure navigation_mode
app=(app/build/outputs/apk/debug/*.apk)
tests=(app/build/outputs/apk/androidTest/debug/*.apk)
sha256sum "${app[@]}" "${tests[@]}"
adb install -t "${app[0]}"
adb install -t "${tests[0]}"
old=$(adb shell settings get system font_scale | tr -d '\r')
failed=0
for scale in 1.5 2.0; do
  adb shell settings put system font_scale "$scale"
  sleep 3
  echo "API $1 font $scale"
  adb shell am instrument -w -e api "$1" -e scale "$scale" auk.dialer.vroot.test/androidx.test.runner.AndroidJUnitRunner | tee "$RUNNER_TEMP/$scale.log" || failed=1
  grep -Fq 'OK (2 tests)' "$RUNNER_TEMP/$scale.log" || failed=1
done
if [[ $old = null ]]; then adb shell settings delete system font_scale; else adb shell settings put system font_scale "$old"; fi
exit "$failed"
