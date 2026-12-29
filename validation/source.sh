#!/usr/bin/env bash
set -euo pipefail
mkdir -p report
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "a80423a770f69dd6bd3f88155869620116417352 $CANDIDATE"
test "$(git show -s --format=%P HEAD^2)" = e1920f914c444a652d48c202018a6e63ed484a7d
test "$(git rev-parse "$CANDIDATE^{tree}")" = 7d8fbb2154e1283d38e92dfb520802c3211d3b0f
# Only the source column may change in the approved matrix.
git show HEAD^1:validation/matrix.csv | sed "s/e1920f914c444a652d48c202018a6e63ed484a7d/$CANDIDATE/" | cmp - validation/matrix.csv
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
