# shellcheck shell=bash
# Builder wake pipe for deploy.sh: start_wake/stop_wake.
#
# Sourced by deploy.sh only when a remote build needs the wake pipe, and
# only on Bash 4.1+ (deploy.sh checks BASH_VERSINFO first). coproc (Bash 4)
# and dynamic-fd allocation (Bash 4.1) are grammar, not plain commands: keeping
# them in this separate file means deploy.sh itself still parses under
# stock macOS Bash 3.2, where the rollback and local-build paths need
# neither. Sourcing defines the functions in deploy.sh's shell; they use
# its BUILDER_HOST, WAKE_OPEN guard, die and log. This file owns
# WAKE_PID/WAKE_READ_FD/WAKE_WRITE_FD, initialized here on source.
WAKE_PID=""
WAKE_READ_FD=""
WAKE_WRITE_FD=""

start_wake() {
    command -v ssh >/dev/null || die "ssh is required for a remote build"
    coproc BEAST_WAKE {
        ssh -T "$BUILDER_HOST" '$HOME/bin/beast-builder wake'
    }
    WAKE_PID=$BEAST_WAKE_PID
    # {fd} targets must be plain names (SC1083 on the array form):
    # save the coproc descriptors in scalars for read and close.
    WAKE_READ_FD=${BEAST_WAKE[0]}
    WAKE_WRITE_FD=${BEAST_WAKE[1]}
    WAKE_OPEN=1
    local line=""
    if ! IFS= read -r -u "$WAKE_READ_FD" line; then
        die "builder wake did not print READY"
    fi
    line=${line%$'\r'}
    [[ $line == "READY" ]] || die "builder wake did not print READY (got: $line)"
    log "builder awake: $BUILDER_HOST"
}

stop_wake() {
    [[ $WAKE_OPEN -eq 1 ]] || return 0
    local status=0
    exec {WAKE_WRITE_FD}>&-
    WAKE_OPEN=0
    wait "$WAKE_PID" || status=$?
    WAKE_PID=""
    WAKE_WRITE_FD=""
    WAKE_READ_FD=""
    return "$status"
}
