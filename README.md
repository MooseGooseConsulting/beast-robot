# beast-robot

A ROS 2 Lyrical stack for a Waveshare UGV Beast (Jetson Orin Nano), built up from stock.

## Goal

Run this robot on stock software wherever stock fits: for each area, the newest version — on the day the area was set up — that runs on its Ubuntu 24.04 arm64 platform (JetPack and NVIDIA's Isaac ROS apt repo for Lyrical), the device makers' own drivers, or established single-purpose packages. Anything beyond stock — a source build, a patch, an extra node — needs a recorded reason in the area doc that allows it. See the [build-up plan](docs/areas/areas.md#build-up-plan) for how the stock pick is chosen and the reasons that count.

## How it fits together

- **On the robot:** the JetPack/Ubuntu baseline plus the stock ROS apt packages from [robot/apt-packages.txt](robot/apt-packages.txt), and the built release described below. Nothing is built on the robot.
- **Built off-robot:** only what has no apt package — our own ROS packages and vendor drivers that ship as source ([robot/sources.repos](robot/sources.repos)). Builds run in a native arm64 Ubuntu 24.04 container matching the robot, on a GitHub ARM runner or any arm64 Docker host; the result is an install tar whose manifest records the source commit, builder image and installed apt versions. See the [build spec](docs/build/build.md).
- **Onto the robot:** not decided yet. See [area 16](docs/areas/16-deploy-and-checks.md).
- **Decisions:** one doc per area (01 OS through 16 deploy and checks) in [docs/areas/](docs/areas/areas.md), each recording what it allows, what it removed and why.

## Start here

- [Agent rules](AGENTS.md) — the rules this project works under.
- [Areas](docs/areas/areas.md) — hardware and software decisions, their reasons and open questions.
- [Build spec](docs/build/build.md) — how software with no apt package is to be built and what each build records.
- [Feature audit](docs/lyrical-feature-audit.md) and [track dynamics](docs/track-dynamics.md) — references from the previous stack, `beast-lyrical`, as of 21 December 2026, kept to check the work here against.

## Development setup

From the repository root (Git Bash on Windows, a shell on Linux):

```bash
uv sync --locked
uv run pre-commit install --allow-missing-config
```

The commit hook checks staged files. Run `bash robot/ci/checks.sh` for quick local checks.

## Build

The [ARM build workflow](.github/workflows/arm-build.yml) builds the builder image and runs `robot/ci/build.sh` in it. Its two Docker commands work the same on any arm64 Docker host. The result is `ci-results/install.tar`. No robot is needed.

## Current status

The [apt packages](robot/apt-packages.txt) and [source dependencies](robot/sources.repos) describe the intended stack. A build without ROS packages checks the build tools only.
