# 06 Cameras

The Luxonis OAK-D Lite and the UVC pan-tilt camera.

## Stock

- `depthai-ros` 3.5.0 on `depthai-core` v3.13.0, source (`robot/sources.repos`). [depthai-ros 3.5.0](https://github.com/luxonis/depthai-ros/releases/tag/3.5.0), [depthai-core v3.13.0](https://github.com/luxonis/depthai-core/releases/tag/v3.13.0)
- `ros-lyrical-usb-cam` 0.8.1-3noble.20261118.053950, apt (`robot/apt-packages.txt`). [ros-drivers/usb_cam](https://github.com/ros-drivers/usb_cam)

## Allowed

- Stock pick installed, not wired (initial stock pack, [setup step 3](areas.md#setting-up-an-area)).

## Removed

None yet.

## Departures from stock

- DepthAI is built from source instead of NVIDIA's apt packages (`depthai-ros` 3.4.0 on DepthAI 3.10.0). Recorded problem on this robot: the packaged driver intermittently fails to start the OAK-D Lite's sensors (firmware crash `PlgSrcMipi ... Invalid config steps`, then `RTEMS_FATAL_SOURCE_INVALID_HEAP_FREE`; [luxonis/depthai#1252](https://github.com/luxonis/depthai/issues/1252), bisected there to between DepthAI 3.6.1 and 3.7.1). DepthAI 3.13.0 passed 10 of 10 cold starts on this robot.

## Open

- [ ] Build `depthai-ros` 3.5.0 (marked pre-release on GitHub) against `depthai-core` v3.13.0 on Lyrical arm64. Not built yet.
- [ ] `rviz2`, a desktop GUI, lands on the robot only because `depthai_descriptions` declares it as a run-time dependency. Keep it or leave it off.
- [ ] Pan-tilt camera driver: whether `usb_cam` passes the camera's MJPEG through or decodes and re-encodes it; compare `camera_ros` and `gscam`.
