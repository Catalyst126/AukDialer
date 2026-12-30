#!/usr/bin/env bash
set -euo pipefail
mkdir -p report
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "b2d8505e52fa1978fb2c9a9346539e0bd579b66c $CANDIDATE"
test "$(git show -s --format=%P HEAD^2)" = cfbf96a2f2d8c7f5f960200670403072bfc89323
test "$(git show -s --format=%P HEAD^2^)" = "ae1bc1ee4bdbaf65599e03b7c36e683cfce57472 $CONTROL"
test "$CONTROL" = f8951323007bcd08dc875a437dd1262d4d260249
test "$(git diff --name-only HEAD^2^ HEAD^2)" = "app/src/main/res/values-b+zh+Hant/strings.xml
app/src/main/res/values-zh-rCN/strings.xml"
test "$(git rev-parse "$CANDIDATE^{tree}")" = 236982e2d5216297351ce48abe3773eeb31c970f
# Only the source column may change in the approved matrix.
{ git show HEAD^1:validation/matrix.csv | sed "s/ae1bc1ee4bdbaf65599e03b7c36e683cfce57472/$CANDIDATE/"
  cat <<'CHINESE'
Z01,c7a81b29c880a61b91ce950583223b2ed536845b,floating,split,0,1,light,zh-CN,360,130,5,synthetic-long,1,Chinese preview
Z02,c7a81b29c880a61b91ce950583223b2ed536845b,minimal,split,1,1,dark,zh-Hant,360,130,5,synthetic-long,1,Chinese preview
CHINESE
} | cmp - validation/matrix.csv
git diff --exit-code "$CANDIDATE" HEAD -- . ':(exclude)validation/' ':(exclude).github/workflows/pr18.yml'
git merge-base --is-ancestor "$CONTROL" "$CANDIDATE"
git merge-base --is-ancestor "$BEFORE" "$CANDIDATE"
# Give AGP a real .git directory while reusing the checkout's local objects.
git clone --local --no-checkout . src
git -C src remote set-url origin "$(git remote get-url origin)"
git -C src checkout --detach "$1"
test -d src/.git
test "$(git -C src rev-parse HEAD)" = "$1"
test -z "$(git -C src status --porcelain)"
git -C src show -s --format='%H %T' | tee report/source.txt
if [[ $ROLE == before ]]; then
  tests=app/src/test/java/auk/dialer/vroot
  git diff --full-index "$BEFORE" 1beb9918537e8bf9dc51f261658f9c197a498235 -- "$tests/view/screen/NavigationBarsTest.kt" "$tests/controller/util/NavigationStyleTest.kt" > "$RUNNER_TEMP/regression.patch"
  echo "a18c98e9bbc8093cf0a30d8de0891fb5992292c1e53817603f81c8a5eb763b65  $RUNNER_TEMP/regression.patch" | sha256sum -c -
  git -C src apply --check "$RUNNER_TEMP/regression.patch"
  git -C src apply --index "$RUNNER_TEMP/regression.patch"
  git -C src diff HEAD --name-only | tee report/changed-tests.txt
  git -C src diff --exit-code HEAD -- . ':(exclude)app/src/test/'
fi
