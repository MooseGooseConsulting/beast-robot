# Build

Building turns source code into the programs and files the robot runs. Most of the robot's software arrives already built, as apt packages. We build only what has no package: our own ROS packages, and vendor drivers that ship only as source.

## Rules

1. **Nothing is built on the robot.** Builds run in a native arm64 Ubuntu 24.04 container on an ARM host: either a GitHub ARM runner (`ubuntu-24.04-arm`, local Docker via `robot/deploy/deploy.sh --build-only`) or local Docker on a deploy host (a workstation, or a builder host over SSH when `BEAST_BUILDER_SSH_HOST` is set). The robot receives the built result and has no compilers. Why: the robot builds an estimated 10 to 20 times slower (not measured: 6 cores at about 1.5–1.7 GHz against the host's faster and more numerous cores), and its 8 GB of memory is shared with the GPU and the running stack.
2. **The container matches the robot.** It uses the same Ubuntu release and the same NVIDIA Isaac ROS apt repo as the robot for Lyrical packages, so what we build links against the libraries the robot has. The one exception is tooling (area 02): the builder image also carries the signed ROS upstream apt source, preferred for the matching python3/colcon tools named there and denied for every `ros-lyrical-*` package. The container image is pinned by digest.
3. **If it has an apt package, it comes from apt.** Anything NVIDIA's repo packages for Lyrical is installed, not built, and never from ROS upstream: every upstream `ros-lyrical-*` is forbidden by apt pin (area 02). Building a packaged item from source (for example, to get a newer version than NVIDIA ships) is a change from stock, and its area doc gives the reason.
4. **Source dependencies are listed, not copied.** Each third-party source repo is one entry in `robot/sources.repos` (the `vcs import` format), pinned to a release tag or commit. No third-party source is committed to this repository.
5. **A patch is a file with a reason.** A change to third-party source is a `.patch` file in `robot/patches/<repo>/`, which the build applies. Its header names the problem it fixes: an upstream issue or a problem recorded on this robot. A patch with no reason is removed.
6. **Pins change by decision.** Each pin is the version its area doc's Allowed section names. Pinning makes every build use the same versions, so the builder and the robot agree on what is installed, and a version moves only when we decide, not when upstream publishes. Moving a pin is a decision with a reason: a fix or feature this robot uses, named from the release notes. A newer upstream version is not a reason on its own.
7. **Every build records what went in.** The install tar carries `beast-manifest.json` at its root: the source commit, builder image ID, built package names, installed versions of the listed apt packages, and any fetched vendor sources and patches.
8. **The build runs the tests.** `colcon test` for our packages runs in the same container after the build. A failing test fails the build.

## Builder image

`robot/builder/Dockerfile`, built with the `robot/` directory as its context (`apt-packages.txt` at the context root) on a native arm64 host (no `--platform` flag; the image refuses a non-arm64 architecture):

- The [Dockerfile](../../robot/builder/Dockerfile) pins the Ubuntu base image by digest. [Area 02](../areas/02-ros-install.md) explains the tool-only upstream apt source.
- Package names in `robot/apt-packages.txt` are installed without recommends. The version comments are not apt pins: a rebuild can pick up newer packages.
- The Python tooling installed alongside them in the Dockerfile — `python3-pytest`, `ros-lyrical-ament-cmake-pytest` and `python3-colcon-common-extensions`, with its `python3-colcon-*`, `python3-catkin-pkg*`, `python3-rospkg*` and `python3-rosdistro*` dependencies — is likewise installed without version pins. The tooling patterns are preferred from ROS upstream at priority 700 (area 02), so a rebuild can pick up newer tooling than the previous image had. The manifest records the dpkg versions of the `apt-packages.txt` names and the builder image ID, but not each tooling package's version individually; the image ID is what identifies the tooling actually used. Only the Ubuntu base image is pinned by digest — the apt contents are not.
- The image contains build tools and dependencies, not the robot source.

## Build script

`robot/ci/build.sh` runs inside the image, as `bash ci/build.sh`, with the extracted robot tree as the working directory:

- Environment: `BEAST_COMMIT` (full 40-hex source commit) and `BEAST_IMAGE_ID` (`sha256:...`). Both are required and validated; the manifest will not record a missing or malformed value.
- ROS environment: the image's default command and `ci/build.sh` both source `/opt/ros/lyrical/setup.bash` before colcon runs.
- Output: stdout is exactly one uncompressed tar of the colcon install tree, with `beast-manifest.json` as a root member. All logs go to stderr. A failed build, test or manifest step writes no tar.
- No network: the script fetches nothing. Run the container with `--network=none` so the colcon build and tests have no network at all.
- Colcon defaults are kept (default install layout, no `--symlink-install`), so the install tree stays relocatable as a whole. Do not cherry-pick files out of it.
- Empty `robot/src/` is a valid harness build: it skips colcon, and the manifest records `packages: []`. That proves the pipeline only; it says nothing about any package. Once `src/` has packages, colcon builds them, `colcon test` runs, and any failure fails the build.

## Remote builder contract

Setting `BEAST_BUILDER_SSH_HOST` makes `robot/deploy/deploy.sh` build on that host over SSH instead of in local Docker; unset or empty means local Docker. The deploy host running `deploy.sh` needs Bash 4.1 or newer for a remote build — the wake pipe (`robot/deploy/wake.sh`, sourced only for remote builds) uses `coproc` and dynamic file descriptors — while local builds and rollbacks impose no such floor. The helper and environment below live on the builder host, not in this repo, so a builder host must provide them before a remote build can run. Their contents stay on the builder; this repo only depends on the interface:

- **`$HOME/bin/beast-builder wake`** — deploy opens one persistent SSH connection to it before anything else and waits for it to print a single line, `READY`. Deploy has no timeout for this: it blocks until `READY`, EOF or a different line. The connection stays open while the image helper and the container build run over separate SSH connections, so the helper can keep the builder awake for the whole build. When the build finishes or fails — including on interrupt — deploy closes the connection (EOF to `wake`), waits for the helper to exit, and reports a wake failure before anything ships.
- **`$HOME/bin/beast-builder image <name>`** — run over a separate SSH connection with a tar of the committed `robot/` tree on stdin (`<name>` is `beast-robot` unless `--builder-image` says otherwise). It builds that tree's builder image on the builder host and prints exactly one line on stdout: the image ID, `sha256:<64 hex>`. Deploy rejects anything else. All other output goes to stderr.
- **`$HOME/beast-builder/env.sh`** — sourced at the start of the separate SSH command that runs the container, so whatever that shell needs for `docker` to work on the builder (for example a `PATH` or a container-runtime context) is set up there.

The container run itself is the same remote or local: `docker run --rm -i --network none` with `BEAST_COMMIT` and `BEAST_IMAGE_ID` set, the `robot/` tar on stdin, and the install tar on stdout. A builder that cannot print `READY`, emit one image ID, or run Docker after `env.sh` fails the build before anything is deployed.

## Vendor source is not wired yet

`robot/sources.repos` is a listing, not a fetch. The build does not import it, applies no patches, and installs no vendor build dependencies (PCL, OpenCV, Boost, libudev); the manifest's `sources` is then empty. Building the Livox, LDROBOT, DepthAI and explore sources on Lyrical arm64 is open work in areas 05, 06 and 09.

When a driver PR wires a source, it fetches it into `robot/src/vendor/<repo>/` as a git checkout (`git` and `patch` are already in the image), adds any further build packages to the Dockerfile, and puts patches in `robot/patches/<repo>/`. The manifest then records that checkout's actual commit and patch files, and the build fails if a `patches/<repo>/` exists with no matching checkout, instead of silently never applying it. A source that is listed but not wired must never look built.

## Limits

- An x86 host would only emulate arm64. Native means an ARM host: a GitHub ARM runner or a local arm64 Docker host; the image checks the architecture.
- Rebuilding the builder image can pick up newer apt packages and newer Python tooling than the last image (see Builder image above). The pinned Ubuntu base digest does not pin apt contents.
- The image is large (toolchain plus the robot's full apt set). That is the cost of building against the robot's libraries.

## Output

The colcon install tree for linux/arm64 as a tar, with `beast-manifest.json` at its root. How that gets onto the robot is deploy, area 16.
