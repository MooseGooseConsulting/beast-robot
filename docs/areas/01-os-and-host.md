# 01 OS and host

The operating system image and host software on the Jetson Orin Nano.

## Stock

- JetPack 7.2.2 (Jetson Linux R39.2.2, November 2026), the newest when this area was set up. Not in `robot/apt-packages.txt` or `robot/sources.repos`.

## Allowed

- **JetPack 7.2.1 (Jetson Linux R39.2.1), as flashed (decided 2026-12-21).** JetPack 7.2.2 fixes nothing this robot uses ([R39.2.2 release notes](https://docs.nvidia.com/jetson/archives/r39.2.2/ReleaseNotes/Jetson_Linux_Release_Notes_r39.2.2.pdf)). Reassess when the next JetPack after 7.2.2 is released.

## Removed

None yet.

## Departures from stock

- **`iwlwifi` driver for the Intel AX210, built once for kernel `6.8.12-1021-tegra` (decided 2026-12-21).** Vendor fact: NVIDIA's 39.2.1 kernel ships with `CONFIG_IWLWIFI` unset. The driver already built on the robot (`iwlwifi.ko`, `iwlmvm.ko`, and the AX210 firmware unpacked) is kept in Garage `hangar-library` under `06-Jetson-Orin/iwlwifi-6.8.12-1021-tegra/`. Rebuild only when the kernel changes.

## Open

- [x] Wi-Fi driver for the Intel AX210: built once, kept in Garage (see Departures).
- [ ] Host setup tool: Ansible ([Ubuntu noble `ansible` 9.2.0](https://packages.ubuntu.com/noble/ansible)) or another. Shared with area 16.
