#!/usr/bin/env bash
# Beast robot build, run inside the builder image (robot/builder/Dockerfile).
#
# Contract (docs/build/build.md):
#   cwd           extracted robot tree (contains ci/, src/, apt-packages.txt)
#   BEAST_COMMIT  full source commit sha this build is made from
#   BEAST_IMAGE_ID  builder image ID, sha256:...
#   stdout        uncompressed tar of the install tree, with
#                 beast-manifest.json as a root member; nothing else
#   stderr        all logs
# A failed build writes no tar at all.
#
# This script fetches nothing. Run the container with --network=none so the
# colcon build and tests below have no network. Dependencies must already
# be in the image (apt-packages.txt); there is no rosdep step.
#
# Optional tuning: BEAST_COLCON_WORKERS (colcon --parallel-workers) and
# CMAKE_BUILD_PARALLEL_LEVEL (exported for CMake build tools) are independent
# integer knobs; unset means each tool's own default.
set -euo pipefail

log() { printf 'build.sh: %s\n' "$*" >&2; }
die() { printf 'build.sh: error: %s\n' "$*" >&2; exit 1; }

# stdout is reserved for the install tar on fd 3; send everything else to
# stderr so no command output can corrupt the tar.
exec 3>&1 1>&2

# --- environment contract -------------------------------------------------
: "${BEAST_COMMIT:?BEAST_COMMIT is required (full source commit sha)}"
: "${BEAST_IMAGE_ID:?BEAST_IMAGE_ID is required (builder image ID, sha256:...)}"
[[ $BEAST_COMMIT =~ ^[0-9a-f]{40}$ ]] \
    || die "BEAST_COMMIT '$BEAST_COMMIT' is not a full 40-hex commit sha"
[[ $BEAST_IMAGE_ID =~ ^sha256:[0-9a-f]{64}$ ]] \
    || die "BEAST_IMAGE_ID '$BEAST_IMAGE_ID' is not a sha256: image ID"

[ "$(dpkg --print-architecture)" = arm64 ] \
    || die "builder image is not arm64 (dpkg architecture: $(dpkg --print-architecture))"

workers="${BEAST_COLCON_WORKERS:-}"
if [ -n "$workers" ]; then
    [[ $workers =~ ^[0-9]+$ ]] && [ "$workers" -gt 0 ] \
        || die "BEAST_COLCON_WORKERS '$workers' is not a positive integer"
fi
cmake_parallel="${CMAKE_BUILD_PARALLEL_LEVEL:-}"
if [ -n "$cmake_parallel" ]; then
    [[ $cmake_parallel =~ ^[0-9]+$ ]] && [ "$cmake_parallel" -gt 0 ] \
        || die "CMAKE_BUILD_PARALLEL_LEVEL '$cmake_parallel' is not a positive integer"
    export CMAKE_BUILD_PARALLEL_LEVEL="$cmake_parallel"
fi

# --- workspace ------------------------------------------------------------
[ -f ci/manifest.py ] || die "ci/manifest.py not found; cwd must be the extracted robot tree"
[ -f apt-packages.txt ] || die "apt-packages.txt not found; cwd must be the extracted robot tree"
mkdir -p src

[ -f /opt/ros/lyrical/setup.bash ] \
    || die "/opt/ros/lyrical/setup.bash missing; image has no ros-lyrical-ros-base"
set +u
# shellcheck disable=SC1091
. /opt/ros/lyrical/setup.bash
set -u

tmpdir=$(mktemp -d)
trap 'rm -rf "$tmpdir"' EXIT
packages_file="$tmpdir/packages.txt"
: >"$packages_file"

# Fresh build/install/log trees: a rerun in a reused checkout must not mask
# failures with stale results.
rm -rf build install log
mkdir -p install

# --- discover packages ----------------------------------------------------
# colcon defaults are used deliberately: the default (isolated) install
# layout and no --symlink-install, so the install tree stays relocatable as
# a whole when the tar is extracted elsewhere.
packages=()
if [[ -n $(find src -name package.xml -print -quit) ]]; then
    colcon list --base-paths src --names-only >"$packages_file" \
        || die "colcon list failed"
    [ -s "$packages_file" ] \
        || die "package.xml files exist under src/ but colcon found no packages (COLCON_IGNORE?)"
    mapfile -t packages <"$packages_file"
fi

# --- build and test -------------------------------------------------------
if [ "${#packages[@]}" -eq 0 ]; then
    # Harness only: an empty src/ is a valid tree to prove the pipeline,
    # and the manifest records packages as [] to say so.
    log "no packages under src/; harness build, skipping colcon build and test"
else
    workers_args=()
    if [ -n "$workers" ]; then
        workers_args=(--parallel-workers "$workers")
    fi
    log "building ${#packages[@]} package(s): ${packages[*]}"
    colcon build --base-paths src "${workers_args[@]}" || die "colcon build failed"
    log "running tests"
    colcon test --base-paths src --return-code-on-test-failure "${workers_args[@]}" || die "colcon tests failed"
    colcon test-result --verbose || die "colcon tests failed"
fi

# --- manifest and tar -----------------------------------------------------
python3 ci/manifest.py \
    --commit "$BEAST_COMMIT" \
    --image "$BEAST_IMAGE_ID" \
    --packages-file "$packages_file" \
    --apt-packages apt-packages.txt \
    --robot-root . \
    --output install/beast-manifest.json \
    || die "writing beast-manifest.json failed"

log "writing install tar to stdout"
(cd install \
    && { printf 'beast-manifest.json\0'; find . -mindepth 1 -not -path './beast-manifest.json' -printf '%P\0' | sort -z; } \
    | tar --null --no-recursion -cf - -T - >&3) \
    || die "writing install tar failed"
