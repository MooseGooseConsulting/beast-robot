# Build

Building turns source code into the programs and files the robot runs. Most of the robot's software arrives already built, as apt packages. We build only what has no package: our own ROS packages, and vendor drivers that ship only as source.

## Rules

1. **Nothing is built on the robot.** Builds run in a native arm64 Ubuntu 24.04 container on an ARM host: a GitHub ARM runner (`ubuntu-24.04-arm`, `.github/workflows/arm-build.yml`) or any arm64 Docker host with the same two commands. The robot receives the built result and has no compilers. Why: the robot builds an estimated 10 to 20 times slower (not measured: 6 cores at about 1.5–1.7 GHz against the host's faster and more numerous cores), and its 8 GB of memory is shared with the GPU and the running stack.
2. **The container matches the robot.** It uses the same Ubuntu release and the same NVIDIA Isaac ROS apt repo as the robot for Lyrical packages, so what we build links against the libraries the robot has. The one exception is tooling (area 02): the builder image also carries the signed ROS upstream apt source, preferred for the matching python3/colcon tools named there and denied for every `ros-lyrical-*` package. The container image is pinned by digest.
3. **If it has an apt package, it comes from apt.** Anything NVIDIA's repo packages for Lyrical is installed, not built, and never from ROS upstream: every upstream `ros-lyrical-*` is forbidden by apt pin (area 02). Building a packaged item from source (for example, to get a newer version than NVIDIA ships) is a change from stock, and its area doc gives the reason.
4. **Source dependencies are listed, not copied.** Each third-party source repo is one entry in `robot/sources.repos` (the `vcs import` format), pinned to a release tag or commit. No third-party source is committed to this repository.
5. **A patch is a file with a reason.** A change to third-party source is a `.patch` file in `robot/patches/<repo>/`. Its header names the problem it fixes: an upstream issue or a problem recorded on this robot. A patch with no reason is removed.
6. **Pins change by decision.** Each pin matches the version its area doc's Stock section names and its Allowed section allows; a different version is a change under step 2 of the build-up plan in `docs/areas/areas.md`. Pinning keeps the builder and the robot on the same versions.
7. **Every build records what went in.** The install tar carries `beast-manifest.json` at its root: the source commit, builder image ID, built package names, installed versions of the listed apt packages, and any fetched vendor sources. This build manifest is not the robot manifest in the build-up plan (`docs/areas/areas.md`), which lists what is allowed on the robot.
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

## Vendor source is not wired yet

`robot/sources.repos` is a listing, not a fetch. The build does not import it or apply patches; the manifest's `sources` is then empty. Building the Livox, LDROBOT and explore sources on Lyrical arm64 is open work in areas 05 and 09. [Area 06](../areas/06-cameras.md) uses NVIDIA's DepthAI apt packages.

When a driver PR wires a source, it fetches it into `robot/src/vendor/<repo>/` as a git checkout (`git` and `patch` are already in the image), and adds any further build packages to the Dockerfile. The manifest then records that checkout's actual commit. Nothing applies patches yet, so the build fails if a `robot/patches/<repo>/` exists: the PR that adds the first patch also adds the step that applies it and records it in the manifest. A source that is listed but not wired must never look built.

## Limits

- An x86 host would only emulate arm64. Native means an ARM host: a GitHub ARM runner or a local arm64 Docker host; the image checks the architecture.
- Rebuilding the builder image can pick up newer apt packages and newer Python tooling than the last image (see Builder image above). The pinned Ubuntu base digest does not pin apt contents.
- The image is large (toolchain plus the robot's full apt set). That is the cost of building against the robot's libraries.

## Output

The colcon install tree for linux/arm64 as a tar, with `beast-manifest.json` at its root. How that gets onto the robot is not decided (area 16).
