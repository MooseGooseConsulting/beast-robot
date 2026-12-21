# Build

Building turns source code into the programs and files the robot runs. Most of the robot's software arrives already built, as apt packages. We build only what has no package: our own ROS packages, and vendor drivers that ship only as source.

## Rules

1. **Nothing is built on the robot.** Builds run on the Mac Studio, in a native arm64 Ubuntu 24.04 container. The robot receives the built result and has no compilers. Why: the robot builds an estimated 10 to 20 times slower (not measured: 6 cores at about 1.5–1.7 GHz against the Mac's faster and more numerous cores), and its 8 GB of memory is shared with the GPU and the running stack.
2. **The container matches the robot.** It uses the same Ubuntu release and the same NVIDIA Isaac ROS apt repo as the robot, so what we build links against the libraries the robot has. The container image is pinned by digest.
3. **If it has an apt package, it comes from apt.** Anything NVIDIA's repo packages for Lyrical is installed, not built. Building a packaged item from source (for example, to get a newer version than NVIDIA ships) is a change from stock, and its area doc gives the reason.
4. **Source dependencies are listed, not copied.** Each third-party source repo is one entry in `robot/sources.repos` (the `vcs import` format), pinned to a release tag or commit. No third-party source is committed to this repository.
5. **A patch is a file with a reason.** A change to third-party source is a `.patch` file in `robot/patches/<repo>/`, which the build applies. Its header names the problem it fixes: an upstream issue or a problem recorded on this robot. A patch with no reason is removed.
6. **Pins change by decision.** Each pin is the version its area doc's Allowed section names. Pinning makes every build use the same versions, so the builder and the robot agree on what is installed, and a version moves only when we decide, not when upstream publishes. Moving a pin is a decision with a reason: a fix or feature this robot uses, named from the release notes. A newer upstream version is not a reason on its own.
7. **Every build records what went in.** Beside its output, the build writes a manifest: each source repo and commit, each patch, the apt package versions it built against, and the container image digest.
8. **The build runs the tests.** `colcon test` for our packages runs in the same container after the build. A failing test fails the build.

## Output

The colcon install tree for linux/arm64, and its manifest. How that gets onto the robot is deploy, area 16.
