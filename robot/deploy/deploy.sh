#!/usr/bin/env bash
# Build the colcon install tree and, unless --build-only, deploy it to a
# robot as an immutable release under /opt/beast-robot (area 16).
#
#   deploy.sh --build-only [--output ci-results/install.tar]
#   deploy.sh --target HOST [--install-tar FILE] [--output FILE]
#   deploy.sh --target HOST --rollback RELEASE
#
# A build comes from git HEAD (a dirty robot/ tree is refused). Locally it
# runs Docker; with BEAST_BUILDER_SSH_HOST set it runs on that builder host:
# one persistent SSH pipe to `$HOME/bin/beast-builder wake` (prints READY,
# EOF stops it) stays open while the image helper and `docker run` execute
# over separate SSH connections; only the `docker run` one first runs
# `. ~/beast-builder/env.sh`. The builder's details stay on the builder.
# Locally the same committed tar is also the `docker build` context, fed on
# stdin so no host path (working tree, MSYS temp dir) reaches Docker from
# Git Bash. Either way the tar is unpacked in a temporary directory inside
# the container and `bash ci/build.sh` runs there with BEAST_COMMIT and
# BEAST_IMAGE_ID set; its stdout (the install tar) is the build output.
#
# A real deploy or rollback names its robot with --target; there is no
# default target. The install tar and activate.py are streamed over SSH
# into a staging directory under the release root, and activate.py on the
# robot validates the manifest, stages the release complete, and only then
# atomically switches `current`. Nothing outside the release root changes:
# no apt, no services, no users, no data locations.
#
# Environment:
#   BEAST_BUILDER_SSH_HOST   builder host; unset means local Docker
#   BEAST_ROBOT_ROOT         release root on the robot (default /opt/beast-robot)

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
ROBOT_DIR=$(cd -- "$SCRIPT_DIR/.." && pwd)
REPO_ROOT=$(cd -- "$ROBOT_DIR/.." && pwd)
ACTIVATE="$SCRIPT_DIR/activate.py"
DEFAULT_ROOT="/opt/beast-robot"

BUILD_ONLY=0
TARGET=""
ROLLBACK_REF=""
INSTALL_TAR=""
OUTPUT=""
LOCAL_IMAGE_TAG="beast-robot:local"
BUILDER_IMAGE="beast-robot"
BUILD_COMMIT=""
BUILD_IMAGE_ID=""
WORK_DIR=""
TMP_OUTPUT=""
INCOMING_DIR=""
WAKE_OPEN=0
ROLLBACK_SET=0
INSTALL_TAR_SET=0

log() { printf '%s\n' "$*" >&2; }
die() { printf 'deploy.sh: error: %s\n' "$*" >&2; exit 1; }

usage() {
    cat >&2 <<'EOF'
usage:
  deploy.sh --build-only [--output FILE]
  deploy.sh --target HOST [--install-tar FILE] [--output FILE]
  deploy.sh --target HOST --rollback RELEASE
EOF
}

valid_host_token() {
    # First character of user and host must not be '-': an SSH option
    # (e.g. -oProxyCommand=...) would otherwise be parsed as one.
    [[ $1 =~ ^[A-Za-z0-9._][A-Za-z0-9._-]*(@[A-Za-z0-9._][A-Za-z0-9._-]*)?$ ]]
}

cleanup() {
    local status=$?
    trap - EXIT INT TERM
    if [[ $WAKE_OPEN -eq 1 ]] && ! stop_wake; then
        log "deploy.sh: error: builder wake exited with an error"
        [[ $status -ne 0 ]] || status=1
    fi
    # INCOMING_DIR is assigned only after validation (make_incoming).
    if [[ -n $INCOMING_DIR && -n $TARGET ]]; then
        ssh -T "$TARGET" "rm -rf -- '$INCOMING_DIR'" >/dev/null 2>&1 || true
    fi
    if [[ -n $TMP_OUTPUT && -f $TMP_OUTPUT ]]; then
        rm -f -- "$TMP_OUTPUT"
    fi
    if [[ -n $WORK_DIR && -d $WORK_DIR ]]; then
        rm -rf -- "$WORK_DIR"
    fi
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

while [[ $# -gt 0 ]]; do
    case $1 in
        --build-only) BUILD_ONLY=1 ;;
        --target) [[ $# -ge 2 ]] || { usage; exit 2; }; TARGET=$2; shift ;;
        --rollback) [[ $# -ge 2 ]] || { usage; exit 2; }; ROLLBACK_REF=$2; ROLLBACK_SET=1; shift ;;
        --install-tar) [[ $# -ge 2 ]] || { usage; exit 2; }; INSTALL_TAR=$2; INSTALL_TAR_SET=1; shift ;;
        --output) [[ $# -ge 2 ]] || { usage; exit 2; }; OUTPUT=$2; shift ;;
        --local-image-tag) [[ $# -ge 2 ]] || { usage; exit 2; }; LOCAL_IMAGE_TAG=$2; shift ;;
        --builder-image) [[ $# -ge 2 ]] || { usage; exit 2; }; BUILDER_IMAGE=$2; shift ;;
        -h|--help) usage; exit 0 ;;
        *) log "deploy.sh: error: unknown argument: $1"; usage; exit 2 ;;
    esac
    shift
done

[[ $ROLLBACK_SET -eq 0 || -n $ROLLBACK_REF ]] \
    || die "--rollback requires a non-empty release (empty value supplied)"
[[ $INSTALL_TAR_SET -eq 0 || -n $INSTALL_TAR ]] \
    || die "--install-tar requires a non-empty file path (empty value supplied)"

[[ $LOCAL_IMAGE_TAG =~ ^[A-Za-z0-9][A-Za-z0-9_.\-]*(:[A-Za-z0-9_][A-Za-z0-9_.\-]*)?$ ]] \
    || die "invalid --local-image-tag: $LOCAL_IMAGE_TAG"
[[ $BUILDER_IMAGE =~ ^[A-Za-z0-9][A-Za-z0-9_.\-]*$ ]] \
    || die "invalid --builder-image: $BUILDER_IMAGE"

RELEASE_ROOT=${BEAST_ROBOT_ROOT:-$DEFAULT_ROOT}
while [[ ${#RELEASE_ROOT} -gt 1 && $RELEASE_ROOT == */ ]]; do
    RELEASE_ROOT=${RELEASE_ROOT%/}
done
[[ $RELEASE_ROOT =~ ^/[A-Za-z0-9._/-]+$ && $RELEASE_ROOT != *".."* ]] \
    || die "invalid release root: $RELEASE_ROOT"

if [[ $BUILD_ONLY -eq 1 ]]; then
    [[ -z $TARGET ]] || die "--build-only never touches a robot; --target is not allowed with it"
    [[ -z $ROLLBACK_REF ]] || die "--build-only cannot be combined with --rollback"
    [[ -z $INSTALL_TAR ]] || die "--build-only builds; --install-tar is not allowed with it"
fi
if [[ -n $ROLLBACK_REF ]]; then
    [[ $BUILD_ONLY -eq 0 ]] || die "--rollback cannot be combined with --build-only"
    [[ -z $INSTALL_TAR ]] || die "--rollback cannot be combined with --install-tar"
    [[ -z $OUTPUT ]] || die "--rollback cannot be combined with --output"
    [[ $ROLLBACK_REF =~ ^[A-Za-z0-9][A-Za-z0-9_.\-]*$ ]] \
        || die "invalid --rollback release: $ROLLBACK_REF"
fi
if [[ $BUILD_ONLY -eq 0 && -z $TARGET ]]; then
    die "an explicit --target HOST is required (there is no default robot)"
fi
if [[ -n $TARGET ]]; then
    valid_host_token "$TARGET" || die "invalid --target host: $TARGET"
fi
BUILDER_HOST=${BEAST_BUILDER_SSH_HOST:-}
if [[ -n $BUILDER_HOST ]]; then
    valid_host_token "$BUILDER_HOST" || die "invalid BEAST_BUILDER_SSH_HOST: $BUILDER_HOST"
fi
[[ -f $ACTIVATE ]] || die "activate.py not found beside deploy.sh: $ACTIVATE"
command -v python3 >/dev/null || die "python3 is required"

# ---------------------------------------------------------------- build --

head_commit() {
    command -v git >/dev/null || die "git is required to build from HEAD"
    local commit
    commit=$(git -C "$REPO_ROOT" rev-parse HEAD) \
        || die "cannot read git HEAD in $REPO_ROOT"
    [[ $commit =~ ^[0-9a-f]{40}$ ]] || die "git HEAD is not a full sha: $commit"
    if [[ -n $(git -C "$REPO_ROOT" status --porcelain -- robot) ]]; then
        die "robot/ has uncommitted changes; refusing to build: the manifest commit must describe the tar"
    fi
    printf '%s\n' "$commit"
}


INNER_BUILD='set -euo pipefail; d=$(mktemp -d); trap "rm -rf \"$d\"" EXIT; tar -xf - -C "$d"; cd "$d"; bash ci/build.sh'

finish_build() {
    # $1 = temp tar, $2 = commit, $3 = image id. Validates, then publishes
    # the tar at $OUTPUT by rename within the output directory.
    local tmp=$1 commit=$2 image_id=$3 manifest
    manifest=$(python3 "$ACTIVATE" validate --archive "$tmp" \
        --expected-commit "$commit" --expected-image "$image_id" --allow-empty) \
        || die "build output failed manifest validation"
    log "build ok: commit=$commit image=$image_id manifest=$manifest"
    chmod 0644 "$tmp"
    mv -- "$tmp" "$OUTPUT"
    TMP_OUTPUT=""
}

make_robot_tar() {
    local dest=$1 commit=$2 staging="$WORK_DIR/robot-tree"
    mkdir -p "$staging"
    git -C "$REPO_ROOT" archive --format=tar "$commit" robot \
        | tar -x -C "$staging" --strip-components=1 \
        || die "cannot unpack robot/ from captured commit $commit"
    tar -cf "$dest" -C "$staging" . || die "cannot tar robot/ contents"
    [[ -s $dest ]] || die "robot tar from captured commit $commit is empty"
}

build_local() {
    local robot_tar=$1 commit=$2 image_id
    command -v docker >/dev/null || die "docker is required for a local build"
    # Committed-input tar on stdin; the Dockerfile is named inside the tar,
    # never as a host path, so Git Bash/MSYS rewriting cannot corrupt it.
    MSYS_NO_PATHCONV=1 docker build -t "$LOCAL_IMAGE_TAG" -f builder/Dockerfile - \
        < "$robot_tar" || die "local docker build failed"
    image_id=$(docker image inspect --format '{{.Id}}' "$LOCAL_IMAGE_TAG") \
        || die "cannot inspect locally built image $LOCAL_IMAGE_TAG"
    [[ $image_id =~ ^sha256:[0-9a-f]{64}$ ]] || die "local image id is not a sha256 digest: $image_id"
    BUILD_IMAGE_ID=$image_id
    MSYS_NO_PATHCONV=1 docker run --rm -i --network none \
        -e BEAST_COMMIT="$commit" -e BEAST_IMAGE_ID="$image_id" \
        "$image_id" bash -c "$INNER_BUILD" < "$robot_tar" > "$TMP_OUTPUT" \
        || die "local container build failed (see stderr above)"
}

# start_wake/stop_wake live in wake.sh beside this script: they use coproc
# (Bash 4) and {fd} allocation (Bash 4.1), and Bash parses every function
# definition in this file before main runs, so defining them inline would
# make even a --rollback invocation fail to parse under stock macOS
# Bash 3.2. Source wake.sh only when a remote build needs the wake pipe;
# rollback and local builds never load it. The Bash 4.1 check comes first,
# so on 3.2 a remote build refuses here instead of failing to parse
# wake.sh, and nothing has been spawned yet to strand or await.
load_wake_functions() {
    [[ ${BASH_VERSINFO[0]:-0} -gt 4 || ( ${BASH_VERSINFO[0]:-0} -eq 4 && ${BASH_VERSINFO[1]:-0} -ge 1 ) ]] \
        || die "remote builder requires Bash 4.1 or newer (builder wake coproc and dynamic fds)"
    [[ -f $SCRIPT_DIR/wake.sh ]] \
        || die "wake.sh not found beside deploy.sh: $SCRIPT_DIR/wake.sh"
    # shellcheck disable=SC1091
    . "$SCRIPT_DIR/wake.sh"
}

build_remote() {
    local robot_tar=$1 commit=$2 image_id remote_cmd build_status=0 wake_status=0
    load_wake_functions
    start_wake
    image_id=$(ssh -T "$BUILDER_HOST" "\$HOME/bin/beast-builder image $BUILDER_IMAGE" \
        < "$robot_tar") || die "builder image helper failed (see stderr above)"
    [[ $image_id != *$'\n'* && $image_id =~ ^sha256:[0-9a-f]{64}$ ]] \
        || die "builder image helper did not emit one sha256 image id on stdout"
    BUILD_IMAGE_ID=$image_id
    remote_cmd=". \"\$HOME/beast-builder/env.sh\" && exec docker run --rm -i --network none -e BEAST_COMMIT=$commit -e BEAST_IMAGE_ID=$image_id $image_id bash -c '$INNER_BUILD'"
    ssh -T "$BUILDER_HOST" "$remote_cmd" < "$robot_tar" > "$TMP_OUTPUT" \
        || build_status=$?
    # Await wake on success and failure alike; a wake failure must be
    # reported before anything ships (cleanup awaits it on die/signal).
    stop_wake || wake_status=$?
    [[ $build_status -eq 0 ]] \
        || die "remote container build failed (status $build_status, wake status $wake_status; see stderr above)"
    [[ $wake_status -eq 0 ]] \
        || die "builder wake exited with an error (status $wake_status)"
}

run_build() {
    OUTPUT=${OUTPUT:-"$REPO_ROOT/ci-results/install.tar"}
    mkdir -p -- "$(dirname -- "$OUTPUT")" || die "cannot create output directory for $OUTPUT"
    BUILD_COMMIT=$(head_commit)
    WORK_DIR=$(mktemp -d "${TMPDIR:-/tmp}/beast-deploy.XXXXXX") \
        || die "cannot create a temporary directory"
    local robot_tar="$WORK_DIR/robot.tar"
    make_robot_tar "$robot_tar" "$BUILD_COMMIT"
    TMP_OUTPUT=$(mktemp "$(dirname -- "$OUTPUT")/.install.tar.tmp.XXXXXX") \
        || die "cannot create a temporary output file"
    if [[ -n $BUILDER_HOST ]]; then
        build_remote "$robot_tar" "$BUILD_COMMIT"
    else
        build_local "$robot_tar" "$BUILD_COMMIT"
    fi
    finish_build "$TMP_OUTPUT" "$BUILD_COMMIT" "$BUILD_IMAGE_ID"
}

# --------------------------------------------------------------- deploy --

make_incoming() {
    command -v ssh >/dev/null || die "ssh is required to deploy"
    local incoming root_re=${RELEASE_ROOT//./\\.}
    incoming=$(ssh -T "$TARGET" \
        "mkdir -p '$RELEASE_ROOT/.incoming' && mktemp -d '$RELEASE_ROOT/.incoming/deploy.XXXXXX'") \
        || die "cannot create a staging directory on $TARGET under $RELEASE_ROOT (host setup, area 01, provides a writable root)"
    [[ $incoming != *$'\n'* && $incoming =~ ^${root_re}/\.incoming/deploy\.[A-Za-z0-9_.-]+$ ]] \
        || die "unexpected staging directory returned by $TARGET"
    INCOMING_DIR=$incoming
    ssh -T "$TARGET" "cat > '$INCOMING_DIR/activate.py'" < "$ACTIVATE" \
        || die "cannot stream activate.py to $TARGET"
}

cleanup_incoming() {
    if [[ -n $INCOMING_DIR ]]; then
        ssh -T "$TARGET" "rm -rf -- '$INCOMING_DIR'" >/dev/null 2>&1 || true
        INCOMING_DIR=""
    fi
}

deploy_tar() {
    local tar=$1 expected_commit=$2 expected_image=${3:-} rid remote_cmd
    make_incoming
    ssh -T "$TARGET" "cat > '$INCOMING_DIR/install.tar'" < "$tar" \
        || die "cannot stream the install tar to $TARGET"
    remote_cmd="python3 '$INCOMING_DIR/activate.py' install --archive '$INCOMING_DIR/install.tar' --root '$RELEASE_ROOT' --expected-commit '$expected_commit'"
    if [[ -n $expected_image ]]; then
        remote_cmd+=" --expected-image '$expected_image'"
    fi
    rid=$(ssh -T "$TARGET" "$remote_cmd") \
        || die "activation on $TARGET failed; the live release was not switched (see stderr above)"
    cleanup_incoming
    [[ $rid =~ ^[0-9a-f]{40}-[0-9a-f]{12}$ ]] \
        || die "activation on $TARGET did not return a release id"
    log "deployed release $rid to $TARGET ($RELEASE_ROOT/current)"
    printf '%s\n' "$rid"
}

rollback_release() {
    local rid
    make_incoming
    rid=$(ssh -T "$TARGET" \
        "python3 '$INCOMING_DIR/activate.py' rollback --release '$ROLLBACK_REF' --root '$RELEASE_ROOT'") \
        || die "rollback on $TARGET failed; the live release was not switched (see stderr above)"
    cleanup_incoming
    [[ $rid =~ ^[0-9a-f]{40}-[0-9a-f]{12}$ ]] \
        || die "rollback on $TARGET did not return a release id"
    log "rolled back $TARGET to release $rid"
    printf '%s\n' "$rid"
}

# ----------------------------------------------------------------- main --

if [[ -n $ROLLBACK_REF ]]; then
    rollback_release
    exit 0
fi

if [[ -n $INSTALL_TAR ]]; then
    [[ -f $INSTALL_TAR ]] || die "no such install tar: $INSTALL_TAR"
    manifest_json=$(python3 "$ACTIVATE" validate --archive "$INSTALL_TAR") \
        || die "install tar failed manifest validation; refusing to deploy it"
    expected_commit=$(printf '%s' "$manifest_json" | python3 -c \
        'import json,sys; print(json.load(sys.stdin)["commit"])')
    expected_image=$(printf '%s' "$manifest_json" | python3 -c \
        'import json,sys; print(json.load(sys.stdin)["image"])')
    deploy_tar "$INSTALL_TAR" "$expected_commit" "$expected_image"
    exit 0
fi

run_build
if [[ $BUILD_ONLY -eq 1 ]]; then
    log "wrote $OUTPUT (commit $BUILD_COMMIT)"
    exit 0
fi
python3 "$ACTIVATE" validate --archive "$OUTPUT" \
    --expected-commit "$BUILD_COMMIT" --expected-image "$BUILD_IMAGE_ID" >/dev/null \
    || die "build manifest is empty or invalid; refusing to deploy a harness"
deploy_tar "$OUTPUT" "$BUILD_COMMIT" "$BUILD_IMAGE_ID"
