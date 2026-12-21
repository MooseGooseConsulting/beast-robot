#!/bin/bash
# Build the Intel iwlwifi driver for the Intel AX210, for the robot's
# JetPack 7.2.1 kernel (6.8.12-1021-tegra), off the robot.
#
# NVIDIA's kernel ships with CONFIG_IWLWIFI unset, CONFIG_CFG80211=m and
# CONFIG_MAC80211=m, so the driver is built as loadable modules against
# NVIDIA's own .config and Module.symvers: that is what ties the modules
# to the exact kernel already on the robot. This script installs nothing
# to the system and nothing to the robot; it writes a plain output
# directory (modules, firmware, SHA256SUMS) for a later deploy step.
# Loading the modules on the robot is not done or checked here.
#
# Usage:
#   build/iwlwifi.sh <output-dir> [headers-deb-or-url] \
#       [public-sources-or-url] [cache-dir]
#
# Defaults for the two inputs are NVIDIA's published downloads for
# JetPack 7.2.1 (R39.2.1). An argument may instead be a local path
# (used in place) or a URL (downloaded once into the cache).
# The cache defaults to ~/.cache/beast-robot-iwlwifi: it lives outside
# the repo because the downloads are ~330 MB and are reused between runs.
# Set KEEP_WORK=1 to keep the temporary build tree for debugging.
set -euo pipefail

EXPECT_KERNELRELEASE="6.8.12-1021-tegra"
# The headers .config has CONFIG_LOCALVERSION="" and no
# CONFIG_LOCALVERSION_AUTO, so appending this to the 6.8.12 base version
# gives exactly EXPECT_KERNELRELEASE (checked below, not assumed).
LOCALVERSION="-1021-tegra"
ARCH="arm64" # the robot's architecture; the build is native, not cross

HEADERS_URL="https://repo.download.nvidia.com/jetson/som/pool/main/n/nvidia-l4t-kernel-headers/nvidia-l4t-kernel-headers_6.8.12-tegra-39.2.1-20260806224157_arm64.deb"
PUBLIC_SOURCES_URL="https://developer.download.nvidia.com/embedded/L4T/r39_Release_v2.1/sources/public_sources.tbz2"
HEADERS_NAME="nvidia-l4t-kernel-headers_6.8.12-tegra-39.2.1-20260806224157_arm64.deb"
PUBLIC_SOURCES_NAME="public_sources.tbz2"

die() { echo "iwlwifi.sh: $*" >&2; exit 1; }

[ "${1:-}" ] && [ "${1:-}" != "-h" ] && [ "${1:-}" != "--help" ] || {
	echo "usage: $0 <output-dir> [headers-deb-or-url] [public-sources-or-url] [cache-dir]" >&2
	exit 2
}

# Resolve local paths to absolute now, before the script cd's into its
# temporary build tree (a relative path would then point elsewhere).
abs_path() {
	case "$1" in
	/*) printf '%s' "$1" ;;
	*) printf '%s/%s' "$PWD" "$1" ;;
	esac
}

OUT_DIR="$(abs_path "$1")"
HEADERS_SRC="${2:-$HEADERS_URL}"
PUBLIC_SRC="${3:-$PUBLIC_SOURCES_URL}"
case "$HEADERS_SRC" in http://*|https://*) ;; *) HEADERS_SRC="$(abs_path "$HEADERS_SRC")" ;; esac
case "$PUBLIC_SRC" in http://*|https://*) ;; *) PUBLIC_SRC="$(abs_path "$PUBLIC_SRC")" ;; esac
CACHE_DIR="${4:-${XDG_CACHE_HOME:-$HOME/.cache}/beast-robot-iwlwifi}"
mkdir -p "$CACHE_DIR" "$OUT_DIR"
CACHE_DIR="$(cd "$CACHE_DIR" && pwd)"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"

case "$(uname -m)" in
aarch64 | arm64) ;;
# The modules must match the robot's arm64 kernel exactly (same vermagic
# and symbol CRCs), so this builds natively on arm64 rather than
# cross-compiling; a cross toolchain would be a second thing to pin.
*) die "need an arm64 host (uname -m = $(uname -m)); this script builds natively" ;;
esac

# --- build dependencies -------------------------------------------------
# A stock Ubuntu 24.04 container has no compiler, no modinfo and no zstd,
# so install them when missing (and only then: re-running apt on every
# build would just waste minutes). The list is the kernel-build set the
# on-robot recipe used, plus kmod (modinfo) and curl (downloads).
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
# apt() sets DEBIAN_FRONTEND via env: "$SUDO VAR=x cmd" breaks when SUDO
# is empty (root in a container), because the assignment is then parsed
# as the command name.
apt() { $SUDO env DEBIAN_FRONTEND=noninteractive apt-get "$@"; }
missing=""
for cmd in make gcc flex bison bc tar dpkg-deb modinfo curl zstd pahole; do
	command -v "$cmd" >/dev/null 2>&1 || missing="$missing $cmd"
done
if [ -n "$missing" ]; then
	command -v apt-get >/dev/null 2>&1 || die "missing:$missing and no apt-get to install them (need an Ubuntu 24.04 environment)"
	echo "iwlwifi.sh: installing build dependencies (missing:$missing)"
	apt update -qq
	apt install -y -qq --no-upgrade \
		build-essential bc bison flex libssl-dev libelf-dev dwarves zstd \
		kmod curl bzip2 ca-certificates
fi

# --- inputs (paths or URLs, cached outside the repo) ---------------------
fetch_input() { # $1 = path-or-url, $2 = cache filename; prints the local file
	case "$1" in
	http://* | https://*)
		if [ ! -f "$CACHE_DIR/$2" ]; then
			# Status to stderr: this function's stdout is captured as the path.
			echo "iwlwifi.sh: downloading $1" >&2
			curl -fL --retry 3 -o "$CACHE_DIR/$2.tmp" "$1"
			mv "$CACHE_DIR/$2.tmp" "$CACHE_DIR/$2"
		fi
		printf '%s' "$CACHE_DIR/$2"
		;;
	*)
		# A local path is used in place; keeping it outside the repo
		# (the default cache is) is the caller's choice of location.
		[ -f "$1" ] || die "input not found: $1"
		printf '%s' "$1"
		;;
	esac
}
HEADERS_DEB="$(fetch_input "$HEADERS_SRC" "$HEADERS_NAME")"
PUBLIC_SOURCES="$(fetch_input "$PUBLIC_SRC" "$PUBLIC_SOURCES_NAME")"

# --- temporary build tree (removed on exit unless KEEP_WORK=1) ----------
WORK="$(mktemp -d "$CACHE_DIR/work.XXXXXXXX")"
cleanup() {
	if [ "${KEEP_WORK:-}" = "1" ]; then
		echo "iwlwifi.sh: keeping build tree at $WORK"
	else
		rm -rf "$WORK"
	fi
}
trap cleanup EXIT

# --- .config and Module.symvers from the headers package -----------------
# Unpack, don't install the .deb: installing would need root and would
# drop a second headers tree into /usr/src for nothing. NVIDIA puts the
# .config and Module.symvers the robot's kernel was built with in
# usr/src/linux-headers-.../3rdparty/canonical/linux-noble/ inside it.
mkdir -p "$WORK/headers"
dpkg-deb -x "$HEADERS_DEB" "$WORK/headers"
HDR_DIR="$(find "$WORK/headers" -type d -path '*/3rdparty/canonical/linux-noble' | head -n 1)"
[ -n "$HDR_DIR" ] || die "linux-noble headers directory not found in $HEADERS_DEB"
[ -f "$HDR_DIR/.config" ] || die "no .config in $HDR_DIR"
[ -f "$HDR_DIR/Module.symvers" ] || die "no Module.symvers in $HDR_DIR"

# --- kernel source from public_sources.tbz2 -------------------------------
# public_sources.tbz2 wraps the kernel as one member,
# Linux_for_Tegra/source/kernel_src.tbz2; unpack that, then the kernel
# inside it (~310 MB download, several GB unpacked, hence the temp tree).
mkdir -p "$WORK/public" "$WORK/kernel"
tar -xjf "$PUBLIC_SOURCES" -C "$WORK/public" Linux_for_Tegra/source/kernel_src.tbz2
tar -xjf "$WORK/public/Linux_for_Tegra/source/kernel_src.tbz2" -C "$WORK/kernel"

# Locate the tree by its iwlwifi directory instead of assuming NVIDIA's
# internal layout (kernel/kernel-noble/ today) never changes.
IWL_DIR="$(find "$WORK/kernel" -type d -path '*/drivers/net/wireless/intel/iwlwifi' | head -n 1)"
[ -n "$IWL_DIR" ] || die "drivers/net/wireless/intel/iwlwifi not found in kernel source"
TREE="$IWL_DIR"
for _ in 1 2 3 4 5; do TREE="$(dirname "$TREE")"; done # iwlwifi/intel/wireless/net/drivers -> tree root
[ -f "$TREE/Makefile" ] && [ -f "$TREE/scripts/config" ] || die "kernel tree root not found above $IWL_DIR"

# --- configure against the robot's kernel ---------------------------------
cd "$TREE"
cp "$HDR_DIR/.config" .config
# Module.symvers carries the symbol CRCs of the robot's kernel (cfg80211
# and mac80211 are modules there); without it modpost cannot check the
# new modules' references against that kernel.
cp "$HDR_DIR/Module.symvers" Module.symvers
# =m (modules, not built-in): NVIDIA's kernel has the stack as modules,
# and a built-in driver would mean rebuilding the kernel, which is not
# this script's job.
scripts/config -m IWLWIFI -m IWLMVM
make ARCH="$ARCH" olddefconfig
# olddefconfig silently drops options whose dependencies are unmet, so
# confirm both survived as modules rather than trusting scripts/config.
grep -qx 'CONFIG_IWLWIFI=m' .config || die "CONFIG_IWLWIFI is not =m after olddefconfig"
grep -qx 'CONFIG_IWLMVM=m' .config || die "CONFIG_IWLMVM is not =m after olddefconfig"

make ARCH="$ARCH" LOCALVERSION="$LOCALVERSION" modules_prepare
KR="$(make -s ARCH="$ARCH" LOCALVERSION="$LOCALVERSION" kernelrelease)"
echo "kernelrelease: $KR"
# The exact match is the point: a module built for any other release
# string will not load on the robot's 6.8.12-1021-tegra kernel.
[ "$KR" = "$EXPECT_KERNELRELEASE" ] || die "kernelrelease $KR != $EXPECT_KERNELRELEASE"

# --- build -----------------------------------------------------------------
# M= builds only the iwlwifi subtree against the prepared tree; the rest
# of NVIDIA's kernel (cfg80211, mac80211, ...) already exists on the robot.
make ARCH="$ARCH" LOCALVERSION="$LOCALVERSION" -j"$(nproc)" \
	M=drivers/net/wireless/intel/iwlwifi modules

D=drivers/net/wireless/intel/iwlwifi
[ -f "$D/iwlwifi.ko" ] || die "iwlwifi.ko was not built"
[ -f "$D/mvm/iwlmvm.ko" ] || die "iwlmvm.ko was not built"

# --- vermagic must match the headers kernel --------------------------------
# vermagic is "<kernelrelease> <arch> [SMP] [preempt] [mod_unload]
# [modversions] ...". Check the release and arch fields directly, and
# each flag field against the headers .config value that produces it;
# a mismatch in any of them is what makes the kernel refuse the module.
check_vermagic() { # $1 = module; prints its vermagic
	local vm
	vm="$(modinfo -F vermagic "$1")" || die "modinfo found no vermagic in $1"
	echo "$(basename "$1") vermagic: $vm" >&2 # stderr: stdout is captured as the vermagic
	[ "${vm%% *}" = "$KR" ] || die "vermagic release in $1 != $KR"
	case " $vm " in *" aarch64 "*) ;; *) die "vermagic arch in $1 is not aarch64" ;; esac
	local cfg token
	for pair in "CONFIG_SMP SMP" "CONFIG_PREEMPT preempt" \
		"CONFIG_MODULE_UNLOAD mod_unload" "CONFIG_MODVERSIONS modversions"; do
		cfg="${pair%% *}"; token="${pair##* }"
		if grep -qx "$cfg=y" .config; then
			case " $vm " in *" $token "*) ;; *) die "$1 vermagic lacks '$token' though $cfg=y in headers .config" ;; esac
		fi
	done
	printf '%s' "$vm"
}
VM_IWL="$(check_vermagic "$D/iwlwifi.ko")"; echo
VM_MVM="$(check_vermagic "$D/mvm/iwlmvm.ko")"; echo
# Both modules load together into the same kernel, so they must also
# agree with each other, not just with the config flags.
[ "$VM_IWL" = "$VM_MVM" ] || die "vermagic mismatch between iwlwifi.ko and iwlmvm.ko"

# --- AX210 firmware from Ubuntu noble's linux-firmware ----------------------
# Noble-updates split the old single linux-firmware package: the
# metapackage now contains no files, and Intel Wi-Fi firmware lives in
# linux-firmware-intel-wireless. That subpackage is what is fetched here.
# Ask the built driver which firmware it wants (modinfo firmware list)
# and take only the AX210 (ty-a0-gf-a0) files. The robot's kernel has no
# CONFIG_FW_LOADER_COMPRESS, so .zst-compressed firmware from the Ubuntu
# package must be decompressed here; the kernel cannot read it compressed.
FW_LINE="$(modinfo -F firmware "$D/iwlwifi.ko" | grep 'ty-a0-gf-a0' || true)"
[ -n "$FW_LINE" ] || die "no ty-a0-gf-a0 firmware listed by iwlwifi.ko"

FW_DEB="$(ls "$CACHE_DIR"/linux-firmware-intel-wireless_*_arm64.deb "$CACHE_DIR"/linux-firmware-intel-wireless_*_all.deb 2>/dev/null | head -n 1 || true)"
if [ -z "$FW_DEB" ]; then
	# apt-get download fetches noble's current package without installing
	# it onto this system; only the handful of files above are extracted.
	echo "iwlwifi.sh: downloading Ubuntu noble linux-firmware-intel-wireless package"
	apt update -qq
	(cd "$CACHE_DIR" && apt-get download linux-firmware-intel-wireless)
	FW_DEB="$(ls "$CACHE_DIR"/linux-firmware-intel-wireless_*_arm64.deb "$CACHE_DIR"/linux-firmware-intel-wireless_*_all.deb 2>/dev/null | head -n 1 || true)"
fi
[ -n "${FW_DEB:-}" ] && [ -f "$FW_DEB" ] || die "linux-firmware-intel-wireless package not available"
echo "iwlwifi.sh: firmware from $(basename "$FW_DEB")"

# The package's file list (one listing, reused for every firmware file).
FW_LISTING="$(dpkg-deb --fsys-tarfile "$FW_DEB" | tar -tf -)"
mkdir -p "$WORK/firmware"
FW_FILES=""
for fw in $(printf '%s\n' "$FW_LINE" | sort -u); do
	want="lib/firmware/$fw"
	if printf '%s\n' "$FW_LISTING" | grep -qx "./$want"; then
		member="./$want"; out="$WORK/firmware/$(basename "$fw")"; compressed=""
	elif printf '%s\n' "$FW_LISTING" | grep -qx "./$want.zst"; then
		member="./$want.zst"; out="$WORK/firmware/$(basename "${fw%.zst}")"; compressed=1
	else
		die "firmware $fw not in linux-firmware package (neither $fw nor $fw.zst)"
	fi
	dpkg-deb --fsys-tarfile "$FW_DEB" | tar -x -C "$WORK" "$member"
	# Ubuntu stores these as symlinks (lib/firmware/iwlwifi-*.ucode.zst
	# -> intel/iwlwifi/iwlwifi-*.ucode.zst); extracting only the link
	# leaves it dangling, so follow it and extract the target too.
	# (Targets in this package are plain relative paths, no "..".)
	while [ -L "$WORK/$member" ]; do
		target="$(readlink "$WORK/$member")"
		case "$target" in
		/*) member=".$target" ;;
		*) member="$(dirname "$member")/$target" ;;
		esac
		dpkg-deb --fsys-tarfile "$FW_DEB" | tar -x -C "$WORK" "$member"
	done
	if [ -n "$compressed" ]; then
		zstd -d -q -f -o "$out" "$WORK/$member"
	else
		cp "$WORK/$member" "$out"
	fi
	rm -f "$WORK/$member"
	FW_FILES="$FW_FILES $(basename "$out")"
done

# --- output ------------------------------------------------------------------
install -m 0644 "$D/iwlwifi.ko" "$D/mvm/iwlmvm.ko" "$OUT_DIR/"
# shellcheck disable=SC2086 # FW_FILES is a deliberate word list of basenames
cp "$WORK/firmware"/* "$OUT_DIR/"
(
	cd "$OUT_DIR"
	# SHA256SUMS covers the deliverables only (not itself), in a fixed
	# order, so a later deploy can verify the directory as received.
	# shellcheck disable=SC2086
	sha256sum iwlwifi.ko iwlmvm.ko $FW_FILES >SHA256SUMS
)

echo "iwlwifi.sh: done. Output in $OUT_DIR:"
ls -l "$OUT_DIR"
