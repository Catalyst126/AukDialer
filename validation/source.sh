#!/usr/bin/env bash
set -euo pipefail
mkdir -p report
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$CANDIDATE"
test "$(git rev-parse "$CANDIDATE^{tree}")" = 5168971809d2605e80e28a852dc77c83f130c88f
git diff --exit-code "$CANDIDATE" HEAD -- . ':(exclude)validation/' ':(exclude).github/workflows/pr18.yml'
git merge-base --is-ancestor "$CONTROL" "$CANDIDATE"
git merge-base --is-ancestor "$BEFORE" "$CANDIDATE"
git worktree add --detach src "$1"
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
