# 06 Cameras

The Luxonis OAK-D Lite and the UVC pan-tilt camera.

## Stock

- `ros-lyrical-depthai-ros-driver` 3.4.0-1noble.20261118.053638, apt (`robot/apt-packages.txt`). It pulls in `ros-lyrical-depthai` 3.10.0-1noble.20261117.210631 as a dependency, which has no line of its own. [luxonis/depthai-ros](https://github.com/luxonis/depthai-ros)
- `ros-lyrical-usb-cam` 0.8.1-3noble.20261118.053950, apt (`robot/apt-packages.txt`). [ros-drivers/usb_cam](https://github.com/ros-drivers/usb_cam)

## Allowed

- Stock pick installed, not wired (initial stock pack, [plan step 1](areas.md#build-up-plan)).

## Removed

None yet.

## Departures from stock

None yet.

## Open

- [ ] DepthAI: keep NVIDIA's apt packages, or build `depthai-ros` 3.5.0 on `depthai-core` v3.13.0 from source off the robot. Recorded problem on this robot: the packaged driver on DepthAI 3.10.0 intermittently fails to start the OAK-D Lite's sensors (firmware crash `PlgSrcMipi ... Invalid config steps`, then `RTEMS_FATAL_SOURCE_INVALID_HEAP_FREE`; [luxonis/depthai#1252](https://github.com/luxonis/depthai/issues/1252), bisected to between DepthAI 3.6.1 and 3.7.1). DepthAI 3.13.0 passed 10 of 10 cold starts on this robot.
- [ ] `rviz2`, a desktop GUI, lands on the robot only because `depthai_descriptions` declares it as a run-time dependency. Keep it or leave it off.
- [ ] Pan-tilt camera driver: whether `usb_cam` passes the camera's MJPEG through or decodes and re-encodes it; compare `camera_ros` and `gscam`.
