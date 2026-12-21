# Builder image: native arm64 Ubuntu 24.04, NVIDIA-only Lyrical packages plus
# a tooling-only ROS upstream source, minimal colcon toolchain. Context is
# robot/ (apt-packages.txt at root); no robot source is baked in —
# ci/build.sh runs on an extracted tree.
FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C.UTF-8

COPY apt-packages.txt /tmp/apt-packages.txt
RUN test "$(dpkg --print-architecture)" = arm64 \
 && install -d /usr/share/keyrings /etc/apt/preferences.d \
 && if [ -f /etc/apt/sources.list.d/ubuntu.sources ] \
      && ! grep -q '^Components:.*universe' /etc/apt/sources.list.d/ubuntu.sources; then \
        sed -i -E '/^Components:/ s/$/ universe/' /etc/apt/sources.list.d/ubuntu.sources; \
    fi \
 && apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
 && curl -fsSL https://isaac.download.nvidia.com/isaac-ros/repos.key \
      | gpg --batch --yes --dearmor -o /usr/share/keyrings/nvidia-isaac-ros.gpg \
 && printf 'deb [arch=arm64 signed-by=/usr/share/keyrings/nvidia-isaac-ros.gpg] https://isaac.download.nvidia.com/isaac-ros/ubuntu/main noble main\n' \
      > /etc/apt/sources.list.d/nvidia-isaac-ros.list \
 && curl -fsSL -o /tmp/ros2-apt-source_1.3.0.noble_all.deb \
      https://github.com/ros-infrastructure/ros-apt-source/releases/download/1.3.0/ros2-apt-source_1.3.0.noble_all.deb \
 && printf '%s  %s\n' 'f31d84adf5054c7d60ded0e82c0f776a77ea33af53d08f40b9ad7c94cca55296' '/tmp/ros2-apt-source_1.3.0.noble_all.deb' \
      | sha256sum -c - \
 && apt-get install -y --no-install-recommends /tmp/ros2-apt-source_1.3.0.noble_all.deb \
 && printf '%s\n' \
      '# Beast builder apt policy. Lyrical runtime packages come from NVIDIA' \
      '# only; Ubuntu noble is the base; ROS upstream (packages.ros.org) is' \
      '# tooling only, for the packages named below. Everything else from' \
      '# ROS upstream is denied. See docs/areas/02-ros-install.md.' \
      '' \
      'Package: ros-lyrical-*' \
      'Pin: origin "packages.ros.org"' \
      'Pin-Priority: -1' \
      '' \
      'Package: *' \
      'Pin: origin "packages.ros.org"' \
      'Pin-Priority: -1' \
      '' \
      'Package: ros-lyrical-*' \
      'Pin: origin "isaac.download.nvidia.com"' \
      'Pin-Priority: 1000' \
      '' \
      'Package: *' \
      'Pin: release o=Ubuntu' \
      'Pin-Priority: 990' \
      '' \
      '# NVIDIA Lyrical packages depend on these; neither NVIDIA nor Ubuntu' \
      '# noble ships them. The *-modules variants coexist with the Ubuntu' \
      '# python3-catkin-pkg / python3-rospkg (their Conflicts cover only' \
      '# versions older than 0.3.0 / 1.1.0, far below Ubuntu 1.0.0 / 1.5.0).' \
      'Package: python3-catkin-pkg-modules python3-rosdistro-modules python3-rospkg-modules' \
      'Pin: origin "packages.ros.org"' \
      'Pin-Priority: 600' \
      '' \
      '# Colcon toolchain: Ubuntu preferred, ROS upstream only as fallback.' \
      'Package: colcon python3-colcon-core python3-colcon-ros python3-colcon-package-information python3-colcon-parallel-executor python3-colcon-test-result' \
      'Pin: release o=Ubuntu' \
      'Pin-Priority: 990' \
      '' \
      'Package: colcon python3-colcon-core python3-colcon-ros python3-colcon-package-information python3-colcon-parallel-executor python3-colcon-test-result' \
      'Pin: origin "packages.ros.org"' \
      'Pin-Priority: 400' \
      > /etc/apt/preferences.d/beast-tooling \
 && rm -f /tmp/ros2-apt-source_1.3.0.noble_all.deb \
 && apt-get update \
 && names=$(sed -e 's/#.*//' -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' -e '/^$/d' /tmp/apt-packages.txt) \
 && test -n "$names" \
 && apt-get install -y --no-install-recommends \
      build-essential cmake git patch \
      python3-pytest ros-lyrical-ament-cmake-pytest \
      colcon \
      python3-colcon-ros \
      python3-colcon-package-information \
      python3-colcon-parallel-executor \
      python3-colcon-test-result \
      $names \
 && rm -f /tmp/apt-packages.txt \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/beast/robot
CMD ["bash", "-c", ". /opt/ros/lyrical/setup.bash && exec bash ci/build.sh"]
