# Build

Building turns source code into the programs and files the robot runs. Most of the robot's software arrives already built, as apt packages. We build only what has no package: our own ROS packages, and vendor drivers that ship only as source.

## Rules

1. **Nothing is built on the robot.** Builds run in a native arm64 Ubuntu 24.04 container on an ARM host: either a GitHub ARM runner (`ubuntu-24.04-arm`, local Docker via `robot/deploy/deploy.sh --build-only`) or local Docker on a deploy host (a workstation, or a builder host over SSH when `BEAST_BUILDER_SSH_HOST` is set). The robot receives the built result and has no compilers. Why: the robot builds an estimated 10 to 20 times slower (not measured: 6 cores at about 1.5–1.7 GHz against the host's faster and more numerous cores), and its 8 GB of memory is shared with the GPU and the running stack.
2. **The container matches the robot.** It uses the same Ubuntu release and the same NVIDIA Isaac ROS apt repo as the robot for Lyrical packages, so what we build links against the libraries the robot has. The one exception is tooling (area 02): the builder image also carries the ROS upstream apt source, pinned so it can supply only the named python3/colcon tools, never a `ros-lyrical-*` package. The container image is pinned by digest.
3. **If it has an apt package, it comes from apt.** Anything NVIDIA's repo packages for Lyrical is installed, not built, and never from ROS upstream: every upstream `ros-lyrical-*` is forbidden by apt pin (area 02). Building a packaged item from source (for example, to get a newer version than NVIDIA ships) is a change from stock, and its area doc gives the reason.
4. **Source dependencies are listed, not copied.** Each third-party source repo is one entry in `robot/sources.repos` (the `vcs import` format), pinned to a release tag or commit. No third-party source is committed to this repository.
5. **A patch is a file with a reason.** A change to third-party source is a `.patch` file in `robot/patches/<repo>/`, which the build applies. Its header names the problem it fixes: an upstream issue or a problem recorded on this robot. A patch with no reason is removed.
6. **Pins change by decision.** Each pin is the version its area doc's Allowed section names. Pinning makes every build use the same versions, so the builder and the robot agree on what is installed, and a version moves only when we decide, not when upstream publishes. Moving a pin is a decision with a reason: a fix or feature this robot uses, named from the release notes. A newer upstream version is not a reason on its own.
7. **Every build records what went in.** The install tar carries `beast-manifest.json` at its root: the source commit, the builder image ID, the built package names, the dpkg version of each package in `robot/apt-packages.txt` as installed in the image, and each fetched vendor source checkout under `robot/src/vendor/` with its commit and the patches applied to it. The manifest records what was actually installed and fetched; it never guesses a version.
8. **The build runs the tests.** `colcon test` for our packages runs in the same container after the build. A failing test fails the build.

## Builder image

`robot/builder/Dockerfile`, built with the `robot/` directory as its context (`apt-packages.txt` at the context root) on a native arm64 host (no `--platform` flag; the image refuses a non-arm64 architecture):

- Base `ubuntu:24.04`, pinned by digest (`sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391`). The image refuses to build or run for a non-arm64 architecture.
- ROS apt sources, Lyrical from NVIDIA only: NVIDIA's Isaac ROS Buildfarm for Lyrical on noble (`https://isaac.download.nvidia.com/isaac-ros/ubuntu/main`, suite `noble`), with NVIDIA's documented key (`https://isaac.download.nvidia.com/isaac-ros/repos.key`) dearmored to `/usr/share/keyrings/nvidia-isaac-ros.gpg`; plus ROS upstream (`http://packages.ros.org/ros2/ubuntu`, suite `noble`) added only through the version-pinned `ros2-apt-source` 1.3.0 noble deb from `ros-infrastructure/ros-apt-source` release 1.3.0 (`ros2-apt-source_1.3.0.noble_all.deb`, sha256 `f31d84adf5054c7d60ded0e82c0f776a77ea33af53d08f40b9ad7c94cca55296`, checked with `sha256sum -c` before install; the deb installs its own signed source and keyring). Apt preferences in `/etc/apt/preferences.d/beast-tooling` forbid every upstream `ros-lyrical-*` (`-1`), deny every other ROS upstream package by default (`*` at `-1`), favour NVIDIA for `ros-lyrical-*` (1000) and Ubuntu noble as base (990), and permit only the tooling named in area 02. The measured failure this exception answers is recorded in area 02.
- Toolchain from Ubuntu noble: `build-essential`, `cmake`, `git`, `patch`, `python3-pytest`, `ros-lyrical-ament-cmake-pytest` (NVIDIA), plus `colcon` (Ubuntu's metapackage, pulling `python3-colcon-core`) with only the extensions the build uses — `python3-colcon-ros`, `python3-colcon-package-information` (`colcon list`), `python3-colcon-parallel-executor`, `python3-colcon-test-result` (their Ubuntu dependencies pull in what colcon-ros needs). These colcon names are pinned to Ubuntu at 990, with ROS upstream permitted at 400 only as a fallback. Ubuntu's `python3-catkin-pkg` — pulled in by Ubuntu `python3-colcon-ros` — stays Ubuntu's: the ROS `*-modules` variants permitted in area 02 conflict only with `python3-catkin-pkg` << 0.3.0 and `python3-rospkg` << 1.1.0, far below Ubuntu's 1.0.0 and 1.5.0. No `ros-dev-tools` metapackage, no `vcstool`, no `rosdep`: nothing fetches or resolves dependencies online, so a package's dependencies must be in `apt-packages.txt` (robot packages) or named in the Dockerfile (toolchain).
- Every apt install uses `--no-install-recommends`.
- The robot's packages are installed from `robot/apt-packages.txt`, names only. Its trailing version comments are records, not pins: exact pinning or a repo snapshot is still open in area 02, so an image rebuild takes whatever NVIDIA publishes that day. The manifest records the versions actually installed, which is how drift shows up.
- No robot source is baked into the image; only `apt-packages.txt` is copied, to install the robot's libraries.

## Build script

`robot/ci/build.sh` runs inside the image, as `bash ci/build.sh`, with the extracted robot tree as the working directory:

- Environment: `BEAST_COMMIT` (full 40-hex source commit) and `BEAST_IMAGE_ID` (`sha256:...`). Both are required and validated; the manifest will not record a missing or malformed value.
- ROS environment: the image's default command and `ci/build.sh` both source `/opt/ros/lyrical/setup.bash` before colcon runs.
- Output: stdout is exactly one uncompressed tar of the colcon install tree, with `beast-manifest.json` as a root member. All logs go to stderr. A failed build, test or manifest step writes no tar.
- No network: the script fetches nothing. Run the container with `--network=none` so the colcon build and tests have no network at all.
- Colcon defaults are kept (default install layout, no `--symlink-install`), so the install tree stays relocatable as a whole. Do not cherry-pick files out of it.
- Empty `robot/src/` is a valid harness build: it skips colcon, and the manifest records `packages: []`. That proves the pipeline only; it says nothing about any package. Once `src/` has packages, colcon builds them, `colcon test` runs, and any failure fails the build.

## Vendor source is not wired yet

`robot/sources.repos` is a listing, not a fetch. The build does not import it, applies no patches, and installs no vendor build dependencies (PCL, OpenCV, Boost, libudev); the manifest's `sources` is then empty. Building the Livox, LDROBOT, DepthAI and explore sources on Lyrical arm64 is open work in areas 05, 06 and 09.

When a driver PR wires a source, it fetches it into `robot/src/vendor/<repo>/` as a git checkout (`git` and `patch` are already in the image), adds any further build packages to the Dockerfile, and puts patches in `robot/patches/<repo>/`. The manifest then records that checkout's actual commit and patch files, and the build fails if a `patches/<repo>/` exists with no matching checkout, instead of silently never applying it. A source that is listed but not wired must never look built.

## Limits

- Apt versions float until area 02 decides pinning or a snapshot — including the permitted ROS tooling packages; only the `ros2-apt-source` deb itself is version- and hash-pinned. Rebuilds can differ, and the manifest is the record of what each build used.
- An x86 host would only emulate arm64. Native means an ARM host: a GitHub ARM runner or a local arm64 Docker host; the image checks the architecture.
- The image is large (toolchain plus the robot's full apt set). That is the cost of building against the robot's libraries.

## Output

The colcon install tree for linux/arm64 as a tar, with `beast-manifest.json` at its root. How that gets onto the robot is deploy, area 16.
