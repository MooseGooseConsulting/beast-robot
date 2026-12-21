#!/usr/bin/env bash
# Check every distinct commit being pushed, in a detached temporary
# worktree, so the dirty tree and HEAD cannot affect the result.
# Git feeds one line per ref on stdin:
#   <local ref> <local sha> <remote ref> <remote sha>
# An all-zero local sha is a deletion: nothing to check. With no ref
# lines (a manual run), HEAD is checked.
set -euo pipefail

repo=$(git rev-parse --show-toplevel)
# Git exports its own checkout paths to hooks. Nested Git commands must
# discover the temporary checkout (and any test repositories) instead.
while read -r name; do unset "$name"; done < <(git rev-parse --local-env-vars)
tmp=""

cleanup() {
    if [[ -n $tmp ]]; then
        git -C "$repo" worktree remove --force "$tmp/wt" </dev/null >/dev/null 2>&1 || true
        rm -rf "$tmp"
        tmp=""
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

shas=()
seen=0
if [[ ! -t 0 ]]; then
    while read -r _local sha _rest || [[ -n ${sha:-} ]]; do
        [[ -n ${sha:-} ]] && seen=1
        [[ -n ${sha:-} && ! $sha =~ ^0+$ ]] || continue
        dup=0
        for s in "${shas[@]}"; do
            [[ $s == "$sha" ]] && dup=1
        done
        (( dup )) || shas+=("$sha")
    done
fi
if (( seen == 0 )); then
    shas=("$(git -C "$repo" rev-parse HEAD)")
fi

for sha in "${shas[@]}"; do
    tmp=$(mktemp -d)
    git -C "$repo" worktree add --detach --quiet "$tmp/wt" "$sha" </dev/null
    # Shared hooks also run on branches that predate the build tools.
    # Only the pushed tree decides whether there is a checks.sh to run:
    # the current checkout may already have the tools installed
    # (an enabled checkout) while the pushed commit predates them, and
    # then there is nothing to run in the pushed tree. (Branch deletions
    # never reach here: an all-zero local sha adds no sha above.)
    if [[ ! -e $tmp/wt/robot/ci/checks.sh ]]; then
        cleanup
        continue
    fi
    (cd "$tmp/wt" && bash robot/ci/checks.sh </dev/null)
    cleanup
done
