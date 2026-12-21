# beast-robot

A ROS 2 Lyrical stack for a Waveshare UGV Beast (Jetson Orin Nano), built up from stock.

## Start here

- [Agent rules](AGENTS.md) — the rules this project works under.
- [Areas](docs/areas/areas.md) — hardware and software decisions, their reasons and open questions.
- [Build spec](docs/build/build.md) — how software with no apt package is to be built, and what each build records.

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
or set `BEAST_BUILDER_SSH_HOST` to use the [remote builder](docs/build/build.md).
The result is `ci-results/install.tar`. No robot is needed.

When the workspace contains packages, `bash robot/deploy/deploy.sh --target HOST`
builds and installs a release. Use `--target HOST --rollback RELEASE` to
switch back. See [deployment prerequisites](docs/areas/16-deploy-and-checks.md).

## Current status

The [apt packages](robot/apt-packages.txt) and [source dependencies](robot/sources.repos) describe the intended stack. A build without ROS packages checks the build tools only. It cannot be activated on the robot.
