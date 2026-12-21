# 16 Deploy and checks

How built software and host setup get onto the robot, and how the result is checked.

## Stock

None: no stock package covers this area.

## Allowed

- **Built software deploys as immutable releases under `/opt/beast-robot`** (`robot/deploy/deploy.sh`, `robot/deploy/activate.py`). **Capability:** the robot needs a built colcon install tree it can run and undo. Each release is `releases/<commit>-<image digest prefix>/`, unpacked from the build tar and never overwritten in place; `/opt/beast-robot/current` is a symlink to the live release. Switching replaces the symlink itself by rename, so `current` always points at a complete release. Rollback is the same switch pointed at an earlier release.
- **The robot is named on every deploy.** Deploy and rollback take an explicit `--target`; the repo names no robot host or address and has no default target. Files reach the robot over SSH into a staging directory under `/opt/beast-robot`, and `activate.py` (Python 3 standard library only, run on the robot) validates the release there before any switch: `beast-manifest.json` at the tar root, its `commit` equal to the commit that was built, its `image` an image digest, and `packages` a non-empty list of built package names. An empty `packages` list is a build harness only and is never activated.
- **A build comes from git HEAD.** A dirty `robot/` tree is refused, so the manifest commit describes the tar that was built. `--build-only` builds and writes `ci-results/install.tar` and never connects to a robot. A real deploy builds (or takes `--install-tar`), then stages and switches. Deploy touches nothing outside `/opt/beast-robot`: no apt or host baseline, no services, no users, no data locations. Host setup that provides a writable `/opt/beast-robot` stays with area 01.
- **Building runs in the pinned container**, locally with Docker or on the builder host when `BEAST_BUILDER_SSH_HOST` is set. Locally the build context is the committed `robot/` tar fed to `docker build` on stdin, so no working-tree path reaches Docker (Git Bash-safe). On the builder, one SSH pipe to `wake` keeps it awake: deploy waits for its `READY` (no invented timeout), and on close or error — including on signal — it awaits the wake process and reports a wake failure before anything ships; the image helper then builds the image from a tar of `robot/`, and `docker run --rm -i --network none` unpacks a tar of `robot/` in a temporary directory and runs `bash ci/build.sh` there. The builder's own details stay on the builder.
- **Checks run at stage, push, PR and deploy.** Staged: `.pre-commit-config.yaml` hooks (generic file checks plus ruff, shellcheck and actionlint from the locked uv environment). Push: the native `robot/ci/pre-push.sh` hook runs `robot/ci/checks.sh` at each pushed commit in a detached temporary worktree. PR (and push to `main`): `.github/workflows/checks.yml` runs `robot/ci/checks.sh` on a hosted runner — content and syntax checks, shellcheck, actionlint, and the `robot/ci/tests` and `robot/deploy/tests` suites — and `.github/workflows/arm-build.yml` runs `deploy.sh --build-only` with local Docker on an ARM runner for `robot/**` changes. Deploy: `deploy.sh` validates the built tar's manifest (a non-empty `packages` list) and `activate.py` re-validates the staged release on the robot before switching `current`.
## Removed

- **In-place overwrite of the live release.** A release directory, once complete, is never edited or replaced; a new build is a new directory and only the `current` symlink moves.

## Departures from stock

- **SSH release-symlink deploy** (above). Stock: none (this area has no stock package). Reason: **Capability** — the stack needs a way to put one built result on the robot and undo it without touching the host baseline.

## Open

- [ ] Host setup tool: Ansible ([Ubuntu noble `ansible` 9.2.0](https://packages.ubuntu.com/noble/ansible)) or another. Shared with area 01. It provides the writable `/opt/beast-robot` this deploy assumes.
