# beast-robot

A ROS 2 Lyrical stack for a Waveshare UGV Beast (Jetson Orin Nano), built up from stock.

## Goal

Run this robot on stock software wherever stock fits: for each area, the newest version — on the day the area was set up — that runs on its Ubuntu 24.04 arm64 platform (JetPack and NVIDIA's Isaac ROS apt repo for Lyrical), the device makers' own drivers, or established single-purpose packages. Anything beyond stock — a source build, a patch, an extra node — needs a recorded reason in the area doc that allows it. See [Areas](docs/areas/areas.md) ("Setting up an area") for how the stock pick is chosen, and the [agent rules](AGENTS.md) for the reasons that count.

## How it fits together

- **On the robot:** the JetPack/Ubuntu baseline plus the stock ROS apt packages from [robot/apt-packages.txt](robot/apt-packages.txt), and the built release described below. Nothing is built on the robot.
- **Built off-robot:** only what has no apt package — our own ROS packages and vendor drivers that ship as source ([robot/sources.repos](robot/sources.repos)). Builds run in a native arm64 Ubuntu 24.04 container matching the robot, locally, on a GitHub ARM runner, or on a remote builder host over SSH; the result is an install tar whose manifest records the source commit, builder image and installed apt versions. See the [build spec](docs/build/build.md).
- **Onto the robot:** a deploy stages that tar as a new immutable release under `/opt/beast-robot` and only then switches the `current` symlink, so rollback is switching back. Checks run at stage, push, PR and deploy. See [area 16](docs/areas/16-deploy-and-checks.md).
- **Decisions:** one doc per area (01 OS through 16 deploy and checks) in [docs/areas/](docs/areas/areas.md), each recording what it allows, what it removed and why.

## Start here

- [Agent rules](AGENTS.md) — the rules this project works under.
- [Areas](docs/areas/areas.md) — hardware and software decisions, their reasons and open questions.
- [Build spec](docs/build/build.md) — how software with no apt package is to be built, what each build records, and the [remote builder contract](docs/build/build.md#remote-builder-contract) a builder host must meet.

## Development setup

From the repository root (Git Bash on Windows, a shell on Linux):

```bash
uv sync --locked
uv run pre-commit install --allow-missing-config
```

The commit hook checks staged files. Install the push hook separately so
Git passes it **all** pushed refs, including branches other than `HEAD`.
The hooks directory is shared by worktrees. Keep any existing hook:

```bash
hook=$(git rev-parse --git-path hooks/pre-push)
if [ ! -e "$hook" ]; then
    install -m 755 robot/ci/pre-push.sh "$hook"
fi
```

Run `bash robot/ci/checks.sh` for quick local checks. On push the hook
runs them in a temporary worktree for each distinct pushed commit.

## Build and deploy

Run `bash robot/deploy/deploy.sh --build-only` with native ARM64 Docker,
or set `BEAST_BUILDER_SSH_HOST` to use the [remote builder](docs/build/build.md#remote-builder-contract).
The result is `ci-results/install.tar`. No robot is needed.

When the workspace contains packages, `bash robot/deploy/deploy.sh --target HOST`
builds and installs a release. Use `--target HOST --rollback RELEASE` to
switch back. See [deployment prerequisites](docs/areas/16-deploy-and-checks.md).

## Current status

The [apt packages](robot/apt-packages.txt) and [source dependencies](robot/sources.repos) describe the intended stack. A build without ROS packages checks the build tools only. It cannot be activated on the robot.
