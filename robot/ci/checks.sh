#!/usr/bin/env bash
# Portable host checks: shell and Python syntax, config files that parse,
# build inputs, workflow lint, and the pytest suites under robot/ci/tests
# and robot/deploy/tests. Runs inside the repository's uv environment
# (pyproject.toml, uv.lock: PyYAML, pytest, shellcheck, actionlint), so no
# apt-installed tools are needed on the host or in CI.
set -euo pipefail

cd "$(dirname "$0")/../.."

# Re-run inside `uv run --locked` unless already there (BEAST_CHECKS_UV).
# --locked fails instead of running stale tool versions when uv.lock no
# longer matches pyproject.toml.
if [[ -z ${BEAST_CHECKS_UV:-} ]]; then
  if ! command -v uv >/dev/null 2>&1; then
    echo 'checks.sh: uv not found on PATH; install uv (https://docs.astral.sh/uv/) or run inside the uv environment' >&2
    exit 1
  fi
  BEAST_CHECKS_UV=1 exec uv run --locked bash robot/ci/checks.sh "$@"
fi

exec python robot/ci/checks.py "$@"
