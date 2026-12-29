#!/usr/bin/env bash
set -euo pipefail
variant=$1
test "$(git -C src rev-parse HEAD)" = "$2"
git -C src diff --exit-code HEAD -- .
buildtools=$(find "$ANDROID_HOME/build-tools" -name apksigner | sort -V | tail -1)
test -x "$buildtools"
dir="packages/$variant"
mkdir -p "$dir"
cp src/app/build/outputs/apk/"$variant"/*.apk "$dir/$variant.apk"
cd "$dir"
id=auk.dialer.vroot
if [[ $variant == trial ]]; then id+=.test; fi
"$buildtools" verify --verbose --print-certs "$variant.apk" | tee signature.txt
"$(dirname "$buildtools")/aapt" dump badging "$variant.apk" > badging.txt
grep -F "package: name='$id'" badging.txt
echo "$2" > revision
# Where AGP embeds revision metadata, reject any disagreement.
if unzip -Z1 "$variant.apk" | grep -Fx 'META-INF/version-control-info.textproto' >/dev/null; then
  unzip -p "$variant.apk" META-INF/version-control-info.textproto | tee embedded.txt
  grep -F "$2" embedded.txt
fi
sha256sum "$variant.apk" | tee SHA256SUMS
