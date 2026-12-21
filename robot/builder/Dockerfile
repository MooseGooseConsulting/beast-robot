# Builder image: native arm64 Ubuntu 24.04, NVIDIA-only Lyrical packages plus
# a tooling-only ROS upstream source, minimal colcon toolchain. Context is
# robot/ (apt-packages.txt at root); no robot source is baked in —
# ci/build.sh runs on an extracted tree.
FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 LC_ALL=C.UTF-8

# Base apt setup: keys, sources, and pinning. Kept separate from
# COPY apt-packages.txt below so changing the package list does not redo it.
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
     '# ROS upstream (packages.ros.org) is tooling-only here: prefer it' \
     '# (700 over the Ubuntu default 500) for the colcon/catkin tooling' \
     '# named below, deny everything else from it. In particular' \
     '# ros-lyrical-* must come from NVIDIA only, never ROS upstream.' \
     'Package: python3-colcon-* python3-catkin-pkg* python3-rospkg* python3-rosdistro*' \
     'Pin: origin "packages.ros.org"' \
     'Pin-Priority: 700' \
     '' \
     'Package: *' \
     'Pin: origin "packages.ros.org"' \
     'Pin-Priority: -1' \
     > /etc/apt/preferences.d/beast-tooling \
 && rm -f /tmp/ros2-apt-source_1.3.0.noble_all.deb \
 && apt-get update

COPY apt-packages.txt /tmp/apt-packages.txt
RUN names=$(sed -e 's/#.*//' -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' -e '/^$/d' /tmp/apt-packages.txt) \
 && test -n "$names" \
 && apt-get install -y --no-install-recommends \
     build-essential cmake git patch \
     python3-pytest ros-lyrical-ament-cmake-pytest \
     python3-colcon-common-extensions \
     $names \
 && rm -f /tmp/apt-packages.txt \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/beast/robot
CMD ["bash", "-c", ". /opt/ros/lyrical/setup.bash && exec bash ci/build.sh"]
