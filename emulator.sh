set -euo pipefail
tools=$(find "$ANDROID_HOME/cmdline-tools" -name avdmanager -type f | sort -V | tail -1)
export PATH="$(dirname "$tools"):$PATH"
export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$PATH"
mkdir -p shots
image="system-images;android-35;google_apis;x86_64"
sudo chmod 666 /dev/kvm
sdkmanager "emulator" "$image" | tail -c 500
echo no | avdmanager create avd -n trial -k "$image" --device pixel_5
emulator @trial -no-window -no-audio -no-snapshot -no-boot-anim -gpu swiftshader -cores 2 -memory 3072 -camera-back none -camera-front none >"$RUNNER_TEMP/emulator.log" 2>&1 &
pid=$!
trap 'tail -20 "$RUNNER_TEMP/emulator.log"; adb emu kill || kill "$pid" || true' EXIT
timeout 240 bash -c 'adb wait-for-device; until [ "$(adb shell getprop sys.boot_completed | tr -d "\r")" = 1 ]; do sleep 2; done'
adb root
sleep 2
adb wait-for-device
adb shell id
adb shell input keyevent 82
adb shell wm dismiss-keyguard
adb shell settings put system screen_off_timeout 1800000
adb shell wm density 320
adb install -g "$1"
adb shell cmd role add-role-holder android.app.role.DIALER auk.dialer.vroot.test
adb shell dumpsys role | grep -A5 'android.app.role.DIALER' | tee shots/role.txt || true
python3 -u ci/shots.py
