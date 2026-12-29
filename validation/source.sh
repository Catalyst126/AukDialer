#!/usr/bin/env bash
set -euo pipefail
mkdir -p report
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "307686496d5396c8d8b74bfbf1585076bac10bd4 $CANDIDATE"
test "$(git show -s --format=%P HEAD^2)" = 8331f483b59265e2fba25ddc8be07f1156aab8eb
test "$(git rev-parse "$CANDIDATE^{tree}")" = fc0f9864aa96c19d605e7efb543daa091dcb46ff
# Only the source column may change in the approved matrix.
git show HEAD^1:validation/matrix.csv | sed "s/8331f483b59265e2fba25ddc8be07f1156aab8eb/$CANDIDATE/" | cmp - validation/matrix.csv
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
