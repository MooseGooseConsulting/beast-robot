# Feature audit

As of 21 December 2026. An audit of `beast-lyrical`, the previous stack, against stock, made to work out what this repo should take on. It lists candidates, not decisions: the [area docs](areas/areas.md) hold those. The files, line numbers and rules it cites are `beast-lyrical`'s, which has changed since.

The baseline and the test for a reason below are the audit's own. The ones in force here are in the [build-up plan](areas/areas.md#build-up-plan): `ugv_ws` is not stock, and wiring and the owner's capability decisions count as reasons too.

## Baseline

Stock, the code this robot runs with nothing of ours:

- Driver board: Waveshare's firmware, [`ugv_base_ros`](https://github.com/waveshareteam/ugv_base_ros/tree/2e7df97c331ff63e1481afb34feec52014a3632a/ROS_Driver) at `2e7df97`, unmodified.
- ROS code for this robot: Waveshare's [`ugv_ws`](https://github.com/waveshareteam/ugv_ws/tree/2680d2d543b35f26f304874c3f6c0d68af11d2e2) at `2680d2d` (branch `ros2-humble-develop`). It targets Humble; there is no vendor Lyrical stack.
- Everything else: upstream ROS 2 Lyrical packages at their default parameters.

Each box is one way we differ from stock. It states what stock does, what we do instead, and why. A reason counts only if it is a line in the vendor's source, a hardware fact with a source, or a problem recorded on this robot. A difference without one goes back to stock.

A box is ticked when the owner has decided; the verdict follows in bold.

## A. Motion path

Stock motion path: `cmd_vel` goes straight to `ugv_driver.py`, which writes one `T:13` (forward and turn speed) to the board for each message it receives. There is no mux, no e-stop, no collision monitor, no speed cap and no timeout.

- [ ] **1. One process on the board's serial port**
  - Stock: two nodes open it. `ugv_driver.py` writes commands and `ugv_bringup.py` reads feedback (and writes too).
  - Ours: one node, the bridge, does both.
  - Why: the `AGENTS.md` rule. No recorded problem with two openers.
  - Proposal: keep. It is one node where stock has two, not an extra layer.
- [ ] **2. Drive with `T:1` (left and right track speed) instead of stock's `T:13`**
  - Stock: `T:13` per message. The firmware turns it into track speeds with its own track width.
  - Ours: the bridge works out the track speeds and sends `T:1`.
  - Why: firmware source. Only `T:1` and the raw PWM command reset the board's watchdog clock ([`uart_ctrl.h` L9-29](https://github.com/waveshareteam/ugv_base_ros/blob/2e7df97c331ff63e1481afb34feec52014a3632a/ROS_Driver/uart_ctrl.h#L9-L29)); `T:13` never does. With stock, the watchdog fires once about 3 s after boot and never again, so the robot keeps its last speed until the next command. If teleop or Nav2 dies mid-drive, it drives on indefinitely.
  - Cost: the bridge needs a track width of its own (see 28).
  - Proposal: keep.
- [ ] **3. Board watchdog shortened from 3000 to 500 ms (`T:136` at every connect)**
  - Stock: the watchdog is the firmware's ([`movtion_module.h` `heartBeatCtrl`](https://github.com/waveshareteam/ugv_base_ros/blob/2e7df97c331ff63e1481afb34feec52014a3632a/ROS_Driver/movtion_module.h#L333-L340), default 3000 ms in `ugv_config.h:365`). The stock ROS driver never sends `T:136` and never arms the watchdog (2).
  - Ours: 500 ms, re-sent at every connect because the board does not save it.
  - Why: arithmetic only. 3 s is 0.75 m at the 0.25 m/s that teleop and Nav2 drive. The comment says 500 was "chosen without a test". No incident recorded.
  - Proposal: decide once 4 and 5 are gone. Then this watchdog is the robot's only stop when commands stop, and its value sets how far it rolls after a dropped link: 3000 ms is about 0.75 m, 500 ms about 0.12 m. Either keep stock 3000, or shorten it and pick the number with the stop test in the code comment.
- [ ] **4. The bridge re-sends the last command 20 times a second**
  - Stock: one write per incoming message.
  - Ours: a 50 ms write loop repeats the last command. The comment says this "keeps the tracks alive".
  - Why: none that holds. Every source already publishes continuously. The Foxglove pad publishes at 10 Hz and sends a stop on release (`beast-operator.foxglove.json:80-81`), and Nav2's controller publishes at its own rate. The loop also keeps the board's watchdog fed after the commands stop, which is what made 5 necessary.
  - Proposal: remove. Write once per message, as stock does.
- [ ] **5. The bridge stops the tracks after 0.4 s without a command**
  - Stock: none.
  - Ours: zeroes the tracks when `/cmd_vel_safe` is silent for 0.4 s. The comment says the value was "chosen without a test".
  - Why: only because 4 keeps the board's watchdog from firing.
  - Proposal: remove with 4. The board's watchdog does this job.
- [ ] **6. In-process link supervision and reconnect**
  - Stock: the port is opened once when the driver starts. A serial error raises in the callback and the node stops `[INFERENCE: not run]`.
  - Ours: no feedback for 0.5 s counts as link down, the port is reopened every 0.5 s, and the setup commands are re-sent.
  - Why: a board reset loses `T:136` (3).
  - Proposal: replace with exiting and letting the launch respawn the node, which is how the cameras and the D500 already recover. Setup is sent again on start.
- [ ] **7. `T:900` (tells the board it is a Beast) sent at every connect**
  - Stock: the ROS driver never sends it. The board's boot mission sends `T:900 main 3 module 0` at every boot, and the board also stores the setting (`driver-board.md:29`).
  - Ours: also sent by the bridge at every connect.
  - Why: the comment gives the firmware reason (built as a Rover), but the boot mission already covers it. The only gap is after a chip erase, which also wipes the boot mission.
  - Module 0 rather than 2 is a recorded problem and stays: with module 2, feedback drops from 20 to 5 frames a second (`driver-board.md:91`).
  - Proposal: remove from the bridge. The boot mission owns it; how it gets written belongs in the flash procedure.
- [ ] **8. Forward speed capped at 0.35 m/s**
  - Stock: none.
  - Why: none beyond what 10 already does. With 10 in place, a straight command over 0.35 still ends at 0.35. On a turn, this cap changes the curve. 0.5 m/s at 1.0 rad/s gives tracks of 0.212/0.35 with it (a tighter turn than asked) and 0.247/0.35 without it (the turn asked for), from `kinematics.command_tracks`.
  - Proposal: remove.
- [ ] **9. Turn rate capped at 2.0 rad/s**
  - Stock: none.
  - Why: none. The comment says "Unconfirmed", and the fastest turn ever driven is 1.1 rad/s.
  - Proposal: remove. Afterwards 10 is the only limit on turning: a full pivot is 2 × 0.35 / 0.1727 ≈ 4.05 rad/s, which has never been driven.
- [ ] **10. Both tracks scaled down together to stay within 0.35 m/s**
  - Stock: none. The firmware silently ignores any track command over ±2.0 m/s and keeps the previous speed ([`movtion_module.h` L263-272](https://github.com/waveshareteam/ugv_base_ros/blob/2e7df97c331ff63e1481afb34feec52014a3632a/ROS_Driver/movtion_module.h#L263-L272)).
  - Ours: if either track would go over 0.35 m/s, both are multiplied by the same factor, so the curve stays and only the speed drops.
  - Why: firmware source (an out-of-range command is dropped and the robot keeps going) and the product's top speed of 0.35 m/s (`compute.md`).
  - Proposal: keep.
- [ ] **11. Stock's minimum pivot rate dropped**
  - Stock: `ugv_driver.py` raises any pure turn slower than 0.2 rad/s to 0.2. Its code gives no reason.
  - Ours: no such floor.
  - Why: none recorded either way.
  - Proposal: decide by test. Command a 0.1 rad/s pivot on carpet. If the robot doesn't turn, restore the floor.

Not yet worked, each a difference from stock's direct `cmd_vel` path:

- [ ] 12. `twist_stamper` for Foxglove's unstamped commands
- [ ] 13. `twist_mux`: teleop (100) over Nav2 (10), 0.5 s input expiry
- [ ] 14. E-stop lock in `twist_mux` (latching, priority 255)
- [ ] 15. E-stop on at every boot (`BEAST_ENABLE_MOTION=false`)
- [ ] 16. Bridge's own e-stop handling
- [ ] 17. Collision monitor
- [ ] 18. Collision monitor after the mux, so it filters teleop too
- [ ] 19. One "approach" zone, no stop or slow zones
- [ ] 20. A scan older than 2 s stops the robot
- [ ] 21. OAK depth cloud as an optional collision-monitor source
- [ ] 22. Robot outline in one file for the monitor, costmaps and Livox mask
- [ ] 23. `/drive_state`
- [ ] 24. Gyro yaw hold in the bridge (PR #133, unmerged)
- [ ] 25. Nav2 speed limits 0.25 m/s and 0.8 rad/s instead of stock 0.5 and 2.0 (`nav2.yaml:138-141`)
- [ ] 26. Head limits (pan ±π, tilt −30° to +90°)
- [ ] 27. Head commands refused during e-stop

## Not yet restated against stock

The items below are an inventory of what our code does. Each still needs to be put as a difference from the baseline above: what stock does, what we do instead, and why.

### B. Board readings

- [ ] 28. Wheel odometry from the board's distance counters
- [ ] 29. Calibration file: only 4 keys, an unknown key stops the bridge
- [ ] 30. Effective track width 0.1727 m (fitted)
- [ ] 31. Wheel distance scale 0.9333 (fitted)
- [ ] 32. Gyro bias re-measured whenever the robot stands still
- [ ] 33. `calibrate_gyro` service (RE-ZERO GYRO)
- [ ] 34. `/imu/data` (bias-corrected) beside `/imu/data_raw`
- [ ] 35. Magnetometer and compass heading published (not usable)
- [ ] 36. Board tilt (roll, pitch) in the `motion` diagnostic
- [ ] 37. Head joint states published from the last command
- [ ] 38. `ESP32` link-health diagnostic
- [ ] 39. `settings` diagnostic once a minute
- [ ] 40. Battery state from the board's voltage

### C. Odometry and maps

- [ ] 41. `rko_lio` lidar-inertial odometry as default
- [ ] 42. Wheel+gyro EKF as the alternative
- [ ] 43. 2D SLAM (`slam_toolbox`)
- [ ] 44. AMCL localization option
- [ ] 45. RTAB-Map 3D mapping (`map3d.launch.py`)
- [ ] 46. Navigating on a 3D map (`rtabmap`, `map3d_live`)
- [ ] 47. RTAB-Map database sweep (`live/`, `interrupted/`, `unreadable/`)
- [ ] 48. `BEAST_LOCALIZATION` selection

### D. Navigation

- [ ] 49. Nav2 overlay on stock parameters
- [ ] 50. Costmaps from both scans
- [ ] 51. Keepout and speed masks on by default
- [ ] 52. Frontier exploration (`explore`)
- [ ] 53. Click-to-goal from Foxglove
- [ ] 54. Goal cancel exposed to Foxglove

### E. Lidars

- [ ] 55. D500 driver, respawned every 5 s
- [ ] 56. D500 range filter hiding the pan-tilt pedestal
- [ ] 57. Mid-360S driver in its own container
- [ ] 58. Mid-360S waits for the Ethernet address
- [ ] 59. Mid-360S motor speed switch (`beast lidar-speed`)
- [ ] 60. Mid-360S cloud flattened to `/scan_3d`
- [ ] 61. Mid-360S self-return mask (`/scan_3d_filtered`)
- [ ] 62. Livox IMU rescaled to SI units (vendored driver change)
- [ ] 63. DDS receive buffers raised for the cloud

### F. Cameras

- [ ] 64. Our own OAK-D Lite node (pinned DepthAI)
- [ ] 65. OAK H.265 and H.264 video
- [ ] 66. OAK detections and 3D scene markers
- [ ] 67. OAK IMU published (nothing uses it)
- [ ] 68. OAK depth cloud pipeline
- [ ] 69. OAK crash-dump counting
- [ ] 70. Pan-tilt camera MJPEG passthrough (no re-encode)
- [ ] 71. Pan-tilt lens calibration in one place (`twin.yaml`)
- [ ] 72. Pan-tilt capture throttled to 2 Hz
- [ ] 73. OAK RGB throttled to 2 Hz
- [ ] 74. Cameras respawned every 5 s
- [ ] 75. Camera diagnostics (uptime, memory)

### G. Power and standby

- [ ] 76. Auto-standby: sensors sleep after 300 s idle
- [ ] 77. Per-device `auto_sleep` and `off` switches
- [ ] 78. `beast sleep` / `beast wake`
- [ ] 79. No software low-voltage cutoff (the UPS board cuts the pack)
- [ ] 80. Battery percentage curve on the OLED
- [ ] 81. Telemetry sampler every 8 s (pack, Jetson, Wi-Fi)
- [ ] 82. `beast power`

### H. Robot feedback

- [ ] 83. Bridge OLED pages
- [ ] 84. Host OLED helper before and after the stack (`beast-oled.py`)
- [ ] 85. Status sounds
- [ ] 86. Owner-replaceable sound clips
- [ ] 87. `beast mute` / `unmute`
- [ ] 88. Headlight brightness parameters

### I. Recording, metrics, backup

- [ ] 89. Always-on recorder
- [ ] 90. Recorder topic list
- [ ] 91. Recorder stops below 16 GiB free
- [ ] 92. A run keeps its newest 144 files
- [ ] 93. Diagnostics exported to VictoriaMetrics
- [ ] 94. Tiered restic backup
- [ ] 95. Recordings deleted only after a verified backup
- [ ] 96. Journal forwarded to the homelab (Alloy)

### J. Operator and agent interfaces

- [ ] 97. Foxglove bridge on loopback only
- [ ] 98. Foxglove whitelists (what a client may see, publish, set, call)
- [ ] 99. Foxglove operator layout in the repo
- [ ] 100. Foxglove through Tailscale or `beast foxglove`
- [ ] 101. Synapse MCP bridge (never driven)
- [ ] 102. dimOS draft (not operational)
- [ ] 103. Cockpit switch (`cockpit:=none|synapse|dimos`)
- [ ] 104. LiDAR navigation skill doc for agents

### K. `beast` CLI

- [ ] 105. Route choice (Wi-Fi, Tailscale, wired; remembers the last)
- [ ] 106. `status`
- [ ] 107. `ssh`, `ip`, `host`
- [ ] 108. `usb-c`
- [ ] 109. `start`, `stop`, `restart` refusing over a hand-started stack
- [ ] 110. `logs`
- [ ] 111. `synapse` tunnel

### L. One-off tools

- [x] 112. `beast drive-test` and `drive_test.py` (includes its rear-clearance refusal): **remove**
- [ ] 113. `beast tilt` and `tilt.py`
- [ ] 114. `camera-bench`
- [ ] 115. `fit_calibration.py`
- [ ] 116. `foxglove-check.py`
- [ ] 117. `soak-check.py` and profiles
- [ ] 118. `hardware-report.sh`
- [ ] 119. `beast-map3d` off-robot reconstruction
- [ ] 120. `export_beast_model.py` (Blender)
- [ ] 121. `track-dynamics.md` (uncommitted research note)

### M. Host and OS

- [ ] 122. Declarative host setup (check / apply)
- [ ] 123. Sweep of unlisted files in owned folders
- [ ] 124. Retired-package removal and masking
- [ ] 125. Pinned offline DepthAI wheel and OAK model
- [ ] 126. udev rules (serial names, i2c, OAK)
- [ ] 127. CycloneDDS, localhost-only discovery
- [ ] 128. Key-only SSH
- [ ] 129. Passwordless sudo for `beast`
- [ ] 130. Ethernet carrier-wait off (shared port)
- [ ] 131. timesyncd restart on link-up, LAN-first NTP
- [ ] 132. Journal kept, 8 GiB
- [ ] 133. tmpfiles rules (scratch, unlisted)
- [ ] 134. Out-of-tree Wi-Fi driver build
- [ ] 135. USB-C host-mode unit
- [ ] 136. `beast.service`: waits up to 60 s for NTP
- [ ] 137. `/etc/beast/env` profile selection (`BEAST_*`)

### N. Deploy

- [ ] 138. Release built off-robot, tested before it ships
- [ ] 139. Host setup brought to the same commit at deploy
- [ ] 140. Atomic switch of `/opt/beast/current`
- [ ] 141. Readiness gate with automatic rollback
- [ ] 142. Manual rollback without a workstation
- [ ] 143. Clean sweep against the keep list
- [ ] 144. Old releases pruned

### O. Robot model

- [ ] 145. URDF split into xacro files
- [ ] 146. Measured sensor mounts
- [ ] 147. Exported visual meshes

### P. Checks

- [ ] 148. ARM integration CI on the builder image
- [ ] 149. Host checks (`host-checks.sh`)
- [ ] 150. Pre-push hook
- [ ] 151. `check_urdf` on the model
- [ ] 152. Simulator lane (`testbed/`)
