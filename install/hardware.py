#!/usr/bin/python3
"""Standalone, read-only hardware detector for nlzOS.

Inventories the machine and emits normalized, three-state capabilities plus
observational diagnostics. It never installs, configures, elevates, loads
modules, writes firmware, or touches the network. It collects no unique
identifiers (serials, UUIDs, MAC/IP addresses, SSIDs, credentials, ...).

Usage:
    sudo ./install/hardware.py            # human-readable report
    sudo ./install/hardware.py --json     # machine-readable document on stdout

Exit codes: 0 success, 1 detection/contract failure, 2 prerequisite failure
(missing root, missing tools, unsupported platform).

This file is self-contained: Python 3.11+ standard library only, no imports
from the installer, no configuration file required.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCHEMA = 1

# Commands the probes actually invoke. All are supplied by the mandatory base
# profile; the detector refuses to run if any is missing (no reduced mode).
REQUIRED_TOOLS = (
    "systemd-detect-virt",  # systemd
    "lspci",                # pciutils
    "lsusb",                # usbutils
    "dmidecode",            # dmidecode
    "mokutil",              # mokutil
    "lsblk",                # util-linux-systemd
    "findmnt",              # util-linux-systemd
    "rfkill",               # util-linux
    "udevadm",              # systemd-udev
)

# The fixed capability catalog. Every key is always emitted exactly once with
# True (proven present), False (proven absent) or None (unknown/insufficient
# evidence). Unknown is never treated as absent.
CAPABILITIES = (
    "environment.bare-metal", "environment.virtual-machine", "environment.container",
    "environment.chroot", "environment.live",
    "virtualization.kvm", "virtualization.qemu", "virtualization.vmware",
    "virtualization.virtualbox", "virtualization.hyperv", "virtualization.xen",
    "virtualization.parallels", "virtualization.bhyve", "virtualization.amazon",
    "virtualization.other",
    "chassis.desktop", "chassis.laptop", "chassis.convertible", "chassis.detachable",
    "chassis.tablet", "chassis.portable", "chassis.server", "chassis.all-in-one",
    "chassis.mini-pc",
    "firmware.uefi", "firmware.secure-boot", "firmware.tpm", "firmware.tpm2",
    "cpu.intel", "cpu.amd", "cpu.hybrid", "cpu.smt", "cpu.virtualization",
    "cpu.avx2", "cpu.avx512", "cpu.boost", "cpu.intel-pstate", "cpu.amd-pstate",
    "cpu.iommu-active",
    "memory.ecc", "memory.numa", "memory.swap-present", "memory.disk-swap",
    "memory.zram-active", "memory.zram-configured", "memory.zswap-active",
    "gpu.present", "gpu.intel", "gpu.amd", "gpu.nvidia", "gpu.virtual",
    "gpu.integrated", "gpu.discrete", "gpu.multiple", "gpu.hybrid",
    "gpu.driver-bound", "gpu.render-node",
    "display.internal", "display.external", "display.vrr", "display.hdr",
    "storage.nvme", "storage.sata", "storage.ssd", "storage.hdd", "storage.emmc",
    "storage.removable", "storage.discard", "storage.raid", "storage.lvm",
    "storage.encrypted",
    "filesystem.btrfs", "filesystem.root-btrfs",
    "network.ethernet", "network.wifi", "network.bluetooth", "network.wwan",
    "network.usb-ethernet", "network.wifi-intel", "network.bluetooth-initialized",
    "network.bluetooth-blocked", "network.wifi-blocked", "network.wwan-initialized",
    "input.keyboard", "input.touchpad", "input.touchscreen", "input.stylus",
    "input.trackpoint", "input.lid-switch", "input.tablet-mode-switch",
    "biometrics.fingerprint", "biometrics.fingerprint.supported",
    "sensor.accelerometer", "sensor.gyroscope", "sensor.ambient-light",
    "audio.present", "audio.sof", "audio.hda",
    "camera.uvc", "camera.ipu6",
    "power.battery", "power.charge-threshold",
    "connectivity.thunderbolt", "connectivity.usb4",
    "vendor.lenovo", "vendor.framework", "vendor.asus", "vendor.dell", "vendor.hp",
    "vendor.acer", "vendor.msi", "vendor.apple", "vendor.samsung", "vendor.microsoft",
    "vendor.qemu", "vendor.vmware", "vendor.virtualbox", "vendor.xen",
    "vendor.parallels", "vendor.other",
)

# SMBIOS chassis codes (sysfs /sys/class/dmi/id/chassis_type).
CHASSIS_DESKTOP = {3, 4, 5, 6, 7, 13, 15, 16, 35, 36}
CHASSIS_PORTABLE = {8, 9, 10, 11, 12, 14, 18, 21, 30, 31, 32}
CHASSIS_CONVERTIBLE = {31, 32}
CHASSIS_TABLET = {30}
CHASSIS_SERVER = {17, 23, 25, 28}

# PCI vendor IDs.
PCI_INTEL = 0x8086
PCI_AMD = 0x1002
PCI_NVIDIA = 0x10DE
PCI_VIRTIO = 0x1AF4
PCI_QXL = 0x1B36
PCI_VMWARE = 0x15AD
PCI_VIRTUALBOX = 0x80EE

# USB fingerprint-reader vendor IDs (presence only; libfprint support is
# verified by the installer after fprintd is installed).
USB_FINGERPRINT_VENDORS = {
    "27c6",  # Goodix
    "06cb",  # Synaptics
    "138a",  # Validity
    "04f3",  # Elan
    "08ff",  # AuthenTec
    "2808",  # FocalTech
    "1c7a",  # Egis
    "10a5",  # FPC
    "04e8",  # Samsung (some readers)
}

# Intel IPU6 MIPI camera PCI device IDs (userspace is not in official repos;
# detection only, reported as a gap by the installer).
IPU6_DEVICE_IDS = {"465d", "a75d", "7d19", "9a19", "4e19", "a72f"}

PROBE_TIMEOUT = 15


def read_text(path):
    """Read a sysfs/proc text file, returning stripped text or None."""
    try:
        return Path(path).read_text(errors="replace").strip()
    except (OSError, ValueError):
        return None


def read_int(path):
    value = read_text(path)
    if value is None:
        return None
    try:
        return int(value, 0)
    except ValueError:
        try:
            return int(value)
        except ValueError:
            return None


def run(cmd, timeout=PROBE_TIMEOUT):
    """Run a read-only command with a bound; return (returncode, stdout).

    Returns (None, "") when the command cannot be executed. Never raises.
    """
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, errors="replace",
            timeout=timeout, check=False,
        )
        return result.returncode, result.stdout
    except (OSError, subprocess.SubprocessError):
        return None, ""


class Detector:
    def __init__(self):
        self.hardware = {}
        self.cap = {key: None for key in CAPABILITIES}
        self.diagnostics = []
        self._pci = []
        self._pci_names = {}
        self._usb = []
        self._usb_names = {}

    # -- helpers -----------------------------------------------------------
    def note(self, severity, subsystem, message):
        self.diagnostics.append(
            {"severity": severity, "subsystem": subsystem, "message": message}
        )

    def set(self, key, value):
        if key not in self.cap:
            raise ValueError(f"unknown capability {key!r}")
        self.cap[key] = value

    def any_true(self, *keys):
        return any(self.cap[k] is True for k in keys)

    # -- guards ------------------------------------------------------------
    @staticmethod
    def check_prerequisites():
        """Return an error string, or None when the host is probeable."""
        if sys.platform != "linux":
            return "hardware detection requires Linux"
        if os.uname().machine != "x86_64":
            return f"unsupported architecture {os.uname().machine!r} (x86_64 required)"
        if os.geteuid() != 0:
            return "hardware detection requires root privileges; run with sudo"
        missing = [tool for tool in REQUIRED_TOOLS if shutil.which(tool) is None]
        if missing:
            return ("missing required detection tools: " + ", ".join(missing)
                    + " (install the nlzOS base profile)")
        return None

    # -- enumeration -------------------------------------------------------
    def enumerate_pci(self):
        code, out = run(["lspci", "-Dnn"])
        if code == 0:
            for line in out.splitlines():
                match = re.match(r"^([0-9a-fA-F:.]+)\s+(.*)$", line)
                if match:
                    self._pci_names[match.group(1)] = match.group(2)
        base = Path("/sys/bus/pci/devices")
        try:
            entries = sorted(base.iterdir())
        except OSError:
            self.note("warning", "pci", "PCI device information unavailable")
            return
        for slot in entries:
            vendor = read_int(slot / "vendor")
            device = read_int(slot / "device")
            klass = read_int(slot / "class")
            if vendor is None or klass is None:
                continue
            driver = None
            try:
                driver = (slot / "driver").resolve().name
            except OSError:
                pass
            self._pci.append({
                "slot": slot.name,
                "vendor": vendor,
                "device": device,
                "class": klass >> 16,
                "subsystem_vendor": read_int(slot / "subsystem_vendor"),
                "subsystem_device": read_int(slot / "subsystem_device"),
                "revision": read_int(slot / "revision"),
                "driver": driver,
                "name": self._pci_names.get(slot.name, ""),
            })

    def enumerate_usb(self):
        code, out = run(["lsusb"])
        if code == 0:
            for line in out.splitlines():
                match = re.search(r"ID\s+([0-9a-fA-F]{4}:[0-9a-fA-F]{4})\s+(.*)$", line)
                if match:
                    self._usb_names[match.group(1).lower()] = match.group(2)
        base = Path("/sys/bus/usb/devices")
        try:
            entries = sorted(base.iterdir())
        except OSError:
            self.note("warning", "usb", "USB device information unavailable")
            return
        for dev in entries:
            vendor = read_text(dev / "idVendor")
            product = read_text(dev / "idProduct")
            if not vendor or not product:
                continue  # root hubs / interfaces without IDs
            self._usb.append({
                "vendor": vendor.lower(),
                "product": product.lower(),
                "class": read_int(dev / "bDeviceClass"),
                "name": self._usb_names.get(f"{vendor}:{product}".lower(), ""),
            })

    def pci_by_class(self, base_class):
        return [d for d in self._pci if d["class"] == base_class]

    # -- subsystem probes --------------------------------------------------
    def probe_environment(self):
        info = {"virtualization": None, "container": None, "chroot": False,
                "live": False, "architecture": os.uname().machine}
        code, out = run(["systemd-detect-virt", "--vm"])
        vm = out.strip()
        if code == 0 and vm and vm != "none":
            info["virtualization"] = vm
        elif code == 1 and vm == "none":
            info["virtualization"] = "none"
        code, out = run(["systemd-detect-virt", "--container"])
        container = out.strip()
        if code == 0 and container and container != "none":
            info["container"] = container
        elif code == 1 and container == "none":
            info["container"] = "none"
        code, _ = run(["systemd-detect-virt", "--chroot"])
        info["chroot"] = code == 0
        # Live media heuristics (read-only).
        if Path("/run/live").exists() or Path("/run/initramfs/live").exists():
            info["live"] = True
        else:
            mounts = read_text("/proc/mounts") or ""
            for line in mounts.splitlines():
                parts = line.split()
                if len(parts) >= 3 and parts[1] == "/" and parts[2] in ("overlay", "squashfs", "iso9660"):
                    info["live"] = True
                    break
        self.hardware["environment"] = info

        is_vm = info["virtualization"] not in (None, "none")
        is_container = info["container"] not in (None, "none")
        self.set("environment.virtual-machine", is_vm)
        self.set("environment.container", is_container or info["chroot"])
        self.set("environment.chroot", info["chroot"])
        self.set("environment.live", info["live"])
        self.set("environment.bare-metal",
                 None if info["virtualization"] is None else (not is_vm and not is_container))
        virt_map = {
            "kvm": "virtualization.kvm", "qemu": "virtualization.qemu",
            "vmware": "virtualization.vmware", "oracle": "virtualization.virtualbox",
            "microsoft": "virtualization.hyperv", "xen": "virtualization.xen",
            "parallels": "virtualization.parallels", "bhyve": "virtualization.bhyve",
            "amazon": "virtualization.amazon",
        }
        for key in CAPABILITIES:
            if key.startswith("virtualization."):
                self.set(key, False)
        if is_vm:
            key = virt_map.get(info["virtualization"], "virtualization.other")
            self.set(key, True)
        if info["virtualization"] is None:
            self.note("info", "environment", "virtualization status could not be determined")

    def probe_chassis(self):
        chassis_type = read_int("/sys/class/dmi/id/chassis_type")
        info = {"type_code": chassis_type, "form_factor": None}
        battery = any(Path("/sys/class/power_supply").glob("BAT*"))
        backlight = any(Path("/sys/class/backlight").iterdir()) if Path("/sys/class/backlight").exists() else False
        form = None
        if chassis_type is not None:
            if chassis_type in CHASSIS_CONVERTIBLE:
                form = "convertible"
            elif chassis_type in CHASSIS_TABLET:
                form = "tablet"
            elif chassis_type in CHASSIS_PORTABLE:
                form = "laptop"
            elif chassis_type in CHASSIS_SERVER:
                form = "server"
            elif chassis_type in CHASSIS_DESKTOP:
                form = "all-in-one" if chassis_type == 13 else ("mini-pc" if chassis_type in (35, 36) else "desktop")
        if form is None and (battery or backlight):
            form = "laptop"
        info["form_factor"] = form
        self.hardware["chassis"] = info
        for key in CAPABILITIES:
            if key.startswith("chassis."):
                self.set(key, False)
        if form:
            self.set(f"chassis.{form}", True)
        self.set("chassis.portable", form in ("laptop", "convertible", "detachable", "tablet"))
        if chassis_type is None and not battery and not backlight:
            self.note("info", "chassis", "chassis type could not be determined")

    def probe_vendor(self):
        vendor = (read_text("/sys/class/dmi/id/sys_vendor") or "").lower()
        product = (read_text("/sys/class/dmi/id/product_name") or "").lower()
        board = (read_text("/sys/class/dmi/id/board_name") or "").lower()
        self.hardware["system"] = {
            "manufacturer": read_text("/sys/class/dmi/id/sys_vendor"),
            "product": read_text("/sys/class/dmi/id/product_name"),
            "board": read_text("/sys/class/dmi/id/board_name"),
            "bios_version": read_text("/sys/class/dmi/id/bios_version"),
        }
        blob = f"{vendor} {product} {board}"
        matched = "vendor.other"
        for needle, key in (
            ("lenovo", "vendor.lenovo"), ("thinkpad", "vendor.lenovo"), ("yoga", "vendor.lenovo"),
            ("framework", "vendor.framework"), ("asus", "vendor.asus"), ("asustek", "vendor.asus"),
            ("dell", "vendor.dell"), ("hp", "vendor.hp"), ("hewlett", "vendor.hp"),
            ("acer", "vendor.acer"), ("msi", "vendor.msi"), ("micro-star", "vendor.msi"),
            ("apple", "vendor.apple"), ("samsung", "vendor.samsung"), ("microsoft", "vendor.microsoft"),
            ("qemu", "vendor.qemu"), ("vmware", "vendor.vmware"), ("virtualbox", "vendor.virtualbox"),
            ("innotek", "vendor.virtualbox"), ("xen", "vendor.xen"), ("parallels", "vendor.parallels"),
        ):
            if needle in blob:
                matched = key
                break
        for key in CAPABILITIES:
            if key.startswith("vendor."):
                self.set(key, False)
        if vendor or product:
            self.set(matched, True)

    def probe_firmware(self):
        uefi = Path("/sys/firmware/efi").exists()
        self.set("firmware.uefi", uefi)
        secure = None
        if uefi:
            code, out = run(["mokutil", "--sb-state"])
            text = out.lower()
            if code == 0 and "secureboot enabled" in text:
                secure = True
            elif code == 0 and "secureboot disabled" in text:
                secure = False
            elif "not supported" in text or "efi variables" in text:
                secure = None
        self.set("firmware.secure-boot", secure)
        tpm_dirs = list(Path("/sys/class/tpm").glob("tpm*")) if Path("/sys/class/tpm").exists() else []
        self.set("firmware.tpm", bool(tpm_dirs))
        tpm2 = False
        for tpm in tpm_dirs:
            if read_int(tpm / "tpm_version_major") == 2:
                tpm2 = True
        self.set("firmware.tpm2", tpm2 if tpm_dirs else False)
        self.hardware["firmware"] = {"uefi": uefi, "secure_boot": secure, "tpm2": tpm2}

    def probe_cpu(self):
        cpuinfo = read_text("/proc/cpuinfo") or ""
        vendor = None
        match = re.search(r"^vendor_id\s*:\s*(\S+)", cpuinfo, re.M)
        if match:
            vendor = match.group(1)
        flags = set()
        match = re.search(r"^flags\s*:\s*(.*)$", cpuinfo, re.M)
        if match:
            flags = set(match.group(1).split())
        model = None
        match = re.search(r"^model name\s*:\s*(.*)$", cpuinfo, re.M)
        if match:
            model = match.group(1).strip()
        logical = len(re.findall(r"^processor\s*:", cpuinfo, re.M))
        self.set("cpu.intel", vendor == "GenuineIntel")
        self.set("cpu.amd", vendor == "AuthenticAMD")
        self.set("cpu.virtualization", bool(flags & {"vmx", "svm"}))
        self.set("cpu.avx2", "avx2" in flags)
        self.set("cpu.avx512", any(f.startswith("avx512") for f in flags))
        self.set("cpu.smt", "ht" in flags)
        scaling = read_text("/sys/devices/system/cpu/cpu0/cpufreq/scaling_driver")
        self.set("cpu.intel-pstate", scaling in ("intel_pstate", "intel_cpufreq"))
        self.set("cpu.amd-pstate", scaling in ("amd_pstate", "amd-pstate-epp"))
        boost = read_text("/sys/devices/system/cpu/cpufreq/boost")
        if boost is not None:
            self.set("cpu.boost", boost == "1")
        else:
            no_turbo = read_text("/sys/devices/system/cpu/intel_pstate/no_turbo")
            self.set("cpu.boost", None if no_turbo is None else no_turbo == "0")
        hybrid = Path("/sys/devices/system/cpu/types").exists()
        self.set("cpu.hybrid", hybrid)
        iommu = Path("/sys/class/iommu")
        self.set("cpu.iommu-active", iommu.exists() and any(iommu.iterdir()))
        nodes = list(Path("/sys/devices/system/node").glob("node[0-9]*")) if Path("/sys/devices/system/node").exists() else []
        self.set("memory.numa", len(nodes) > 1)
        self.hardware["cpu"] = {
            "vendor": vendor, "model": model, "logical_processors": logical,
            "scaling_driver": scaling, "hybrid": hybrid,
        }

    def probe_memory(self):
        meminfo = read_text("/proc/meminfo") or ""
        total_kb = None
        match = re.search(r"^MemTotal:\s*(\d+)\s*kB", meminfo, re.M)
        if match:
            total_kb = int(match.group(1))
        swaps = read_text("/proc/swaps") or ""
        swap_lines = [l for l in swaps.splitlines()[1:] if l.strip()]
        disk_swap = any(l.split()[0].startswith("/dev/") and not l.split()[0].startswith("/dev/zram") for l in swap_lines)
        zram_active = any(l.split()[0].startswith("/dev/zram") for l in swap_lines)
        zram_configured = (
            any(Path("/sys/block").glob("zram*"))
            or any(Path("/etc/systemd").glob("zram-generator.conf*"))
            or Path("/etc/systemd/zram-generator.conf").exists()
        )
        zswap = read_text("/sys/module/zswap/parameters/enabled")
        self.set("memory.swap-present", bool(swap_lines))
        self.set("memory.disk-swap", disk_swap)
        self.set("memory.zram-active", zram_active)
        self.set("memory.zram-configured", bool(zram_configured))
        self.set("memory.zswap-active", None if zswap is None else zswap == "Y")
        self.hardware["memory"] = {
            "total_mib": total_kb // 1024 if total_kb is not None else None,
            "swap_present": bool(swap_lines), "zram_active": zram_active,
            "zswap_active": None if zswap is None else zswap == "Y",
        }

    def probe_memory_modules(self):
        code, out = run(["dmidecode", "-t", "memory"])
        if code != 0:
            self.note("info", "memory", "memory module details unavailable (dmidecode)")
            return
        modules = []
        ecc = None
        current = {}
        # Allowlist only; never emit Serial/Part/Asset identifiers.
        allow = {"Size", "Type", "Speed", "Locator", "Manufacturer"}

        def flush():
            size = current.get("Size")
            if size and "No Module Installed" not in size:
                modules.append({k: current[k] for k in allow if k in current})

        for line in out.splitlines():
            line = line.strip()
            if line.startswith("Memory Device"):
                flush()
                current = {}
                continue
            if line.startswith("Error Correction Type:"):
                ecc = "ECC" in line.split(":", 1)[1]
            key, sep, value = line.partition(":")
            if sep and key.strip() in allow:
                current[key.strip()] = value.strip()
        flush()
        if ecc is not None:
            self.set("memory.ecc", ecc)
        self.hardware.setdefault("memory", {})["modules"] = modules

    def probe_gpu(self):
        display = self.pci_by_class(0x03)
        gpus = []
        for dev in display:
            vendor = dev["vendor"]
            kind = "unknown"
            if vendor == PCI_INTEL:
                kind = "intel"
            elif vendor == PCI_AMD:
                kind = "amd"
            elif vendor == PCI_NVIDIA:
                kind = "nvidia"
            elif vendor in (PCI_VIRTIO, PCI_QXL, PCI_VMWARE, PCI_VIRTUALBOX):
                kind = "virtual"
            gpus.append({
                "vendor": kind,
                "pci_id": f"{vendor:04x}:{dev['device']:04x}" if dev["device"] is not None else None,
                "driver": dev["driver"],
                "name": dev["name"],
            })
        self.hardware["graphics"] = gpus
        self.set("gpu.present", bool(gpus))
        self.set("gpu.intel", any(g["vendor"] == "intel" for g in gpus))
        self.set("gpu.amd", any(g["vendor"] == "amd" for g in gpus))
        self.set("gpu.nvidia", any(g["vendor"] == "nvidia" for g in gpus))
        self.set("gpu.virtual", any(g["vendor"] == "virtual" for g in gpus))
        self.set("gpu.multiple", len(gpus) > 1)
        self.set("gpu.hybrid", self.any_true("gpu.nvidia") and self.any_true("gpu.intel", "gpu.amd"))
        self.set("gpu.integrated", self.any_true("gpu.intel") or None)
        self.set("gpu.discrete", self.any_true("gpu.nvidia") or None)
        self.set("gpu.driver-bound", any(g["driver"] for g in gpus) if gpus else False)
        self.set("gpu.render-node", any(Path("/sys/class/drm").glob("renderD*")) if Path("/sys/class/drm").exists() else False)
        for gpu in gpus:
            if gpu["driver"] is None:
                self.note("warning", "graphics",
                          f"graphics device {gpu['pci_id']} has no bound kernel driver")

    def probe_display(self):
        connectors = []
        drm = Path("/sys/class/drm")
        internal = external = False
        vrr = None
        if drm.exists():
            for card in sorted(drm.glob("card*-*")):
                status = read_text(card / "status")
                name = card.name.split("-", 1)[1] if "-" in card.name else card.name
                connected = status == "connected"
                is_internal = name.startswith(("eDP", "DSI", "LVDS"))
                if connected:
                    internal = internal or is_internal
                    external = external or not is_internal
                vrr_cap = read_text(card / "vrr_capable")
                if vrr_cap is not None:
                    vrr = (vrr or False) or vrr_cap == "1"
                connectors.append({"connector": name, "status": status})
        self.hardware["display"] = {"connectors": connectors}
        self.set("display.internal", internal)
        self.set("display.external", external)
        self.set("display.vrr", vrr)
        self.set("display.hdr", None)

    def probe_storage(self):
        code, out = run(["lsblk", "-J", "-o", "NAME,TYPE,SIZE,ROTA,RM,TRAN,MODEL"])
        devices = []
        if code == 0:
            try:
                data = json.loads(out)
                def walk(nodes):
                    for node in nodes:
                        devices.append(node)
                        walk(node.get("children", []))
                walk(data.get("blockdevices", []))
            except (ValueError, TypeError):
                self.note("warning", "storage", "could not parse block device inventory")
        else:
            self.note("warning", "storage", "block device inventory unavailable")
        disks = [d for d in devices if d.get("type") == "disk"
                 and not d.get("name", "").startswith(("zram", "loop", "ram"))]
        nvme = any(d.get("tran") == "nvme" or d.get("name", "").startswith("nvme") for d in disks)
        sata = any(d.get("tran") == "sata" for d in disks)
        ssd = any(d.get("rota") in (0, "0", False) for d in disks)
        hdd = any(d.get("rota") in (1, "1", True) for d in disks)
        emmc = any(d.get("name", "").startswith("mmcblk") for d in disks)
        removable = any(d.get("rm") in (1, "1", True) for d in disks)
        raid = any(str(d.get("type", "")).startswith("raid") for d in devices)
        lvm = any(d.get("type") == "lvm" for d in devices)
        encrypted = any(d.get("type") == "crypt" for d in devices)
        discard = False
        for disk in disks:
            max_bytes = read_int(f"/sys/block/{disk.get('name')}/queue/discard_max_bytes")
            if max_bytes and max_bytes > 0:
                discard = True
        self.set("storage.nvme", nvme)
        self.set("storage.sata", sata)
        self.set("storage.ssd", ssd)
        self.set("storage.hdd", hdd)
        self.set("storage.emmc", emmc)
        self.set("storage.removable", removable)
        self.set("storage.discard", discard)
        self.set("storage.raid", raid)
        self.set("storage.lvm", lvm)
        self.set("storage.encrypted", encrypted)
        self.hardware["storage"] = {
            "devices": [
                {"name": d.get("name"), "type": d.get("type"), "size": d.get("size"),
                 "transport": d.get("tran"), "rotational": d.get("rota"), "model": d.get("model")}
                for d in disks
            ],
        }

    def probe_filesystem(self):
        code, out = run(["findmnt", "-n", "-o", "FSTYPE", "/"])
        root_fs = out.strip() if code == 0 else None
        self.set("filesystem.root-btrfs", root_fs == "btrfs")
        code, out = run(["findmnt", "-n", "-t", "btrfs", "-o", "TARGET"])
        self.set("filesystem.btrfs", bool(out.strip()) if code == 0 else None)
        self.hardware["filesystem"] = {"root": root_fs}

    def probe_network(self):
        # PCI class 0x02 covers ethernet (0x0200) and wifi (0x0280); refine
        # using the raw class value from sysfs.
        wifi_ctrl = []
        eth_ctrl = []
        for dev in self._pci:
            raw = read_int(Path("/sys/bus/pci/devices") / dev["slot"] / "class")
            if raw is None:
                continue
            if raw >> 16 == 0x02:
                sub = (raw >> 8) & 0xFF
                if sub == 0x80:
                    wifi_ctrl.append(dev)
                elif sub == 0x00:
                    eth_ctrl.append(dev)
        usb_eth = any(d.get("class") == 0x02 for d in self._usb)
        wifi = bool(wifi_ctrl)
        wifi_intel = any(d["vendor"] == PCI_INTEL for d in wifi_ctrl)
        bluetooth = Path("/sys/class/bluetooth")
        bt_initialized = bluetooth.exists() and any(bluetooth.glob("hci*"))
        bt_present = bt_initialized or any(d.get("class") == 0xE0 for d in self._usb)
        wwan = Path("/sys/class/wwan").exists() and any(Path("/sys/class/wwan").iterdir())
        self.set("network.ethernet", bool(eth_ctrl) or usb_eth)
        self.set("network.usb-ethernet", usb_eth)
        self.set("network.wifi", wifi)
        self.set("network.wifi-intel", wifi_intel)
        self.set("network.bluetooth", bt_present)
        self.set("network.bluetooth-initialized", bt_initialized)
        self.set("network.wwan", bool(wwan))
        self.set("network.wwan-initialized", bool(wwan))
        # Radio blocks via rfkill (type + soft/hard only; no addresses).
        wifi_blocked = bt_blocked = None
        code, out = run(["rfkill", "list"])
        if code == 0:
            current = None
            for line in out.splitlines():
                line = line.strip()
                if "Wireless LAN" in line:
                    current = "wifi"
                elif "Bluetooth" in line:
                    current = "bluetooth"
                elif line.startswith("Soft blocked:") or line.startswith("Hard blocked:"):
                    blocked = line.endswith("yes")
                    if current == "wifi":
                        wifi_blocked = (wifi_blocked or False) or blocked
                    elif current == "bluetooth":
                        bt_blocked = (bt_blocked or False) or blocked
        self.set("network.wifi-blocked", wifi_blocked)
        self.set("network.bluetooth-blocked", bt_blocked)
        self.hardware["network"] = {
            "ethernet_controllers": [d["name"] for d in eth_ctrl],
            "wifi_controllers": [{"pci_id": f"{d['vendor']:04x}:{d['device']:04x}", "driver": d["driver"], "name": d["name"]} for d in wifi_ctrl],
            "bluetooth_initialized": bt_initialized,
        }
        for dev in wifi_ctrl + eth_ctrl:
            if dev["driver"] is None:
                self.note("warning", "network",
                          f"network controller {dev['vendor']:04x}:{dev['device']:04x} has no bound kernel driver")

    def probe_input(self):
        flags = {"keyboard": False, "touchpad": False, "touchscreen": False, "stylus": False}
        trackpoint = False
        code, out = run(["udevadm", "info", "--export-db"])
        if code == 0:
            current = {}
            blocks = []
            for line in out.splitlines() + [""]:
                if not line.strip():
                    if current:
                        blocks.append(current)
                    current = {}
                    continue
                if line.startswith("E: "):
                    key, _, value = line[3:].partition("=")
                    current[key] = value
            for block in blocks:
                if not block.get("ID_INPUT"):
                    continue
                name = block.get("NAME", "").strip('"').lower()
                if block.get("ID_INPUT_KEYBOARD") == "1":
                    flags["keyboard"] = True
                if block.get("ID_INPUT_TOUCHPAD") == "1":
                    flags["touchpad"] = True
                if block.get("ID_INPUT_TOUCHSCREEN") == "1":
                    flags["touchscreen"] = True
                if block.get("ID_INPUT_TABLET") == "1" or "wacom" in name or "stylus" in name:
                    flags["stylus"] = True
                if "trackpoint" in name:
                    trackpoint = True
        else:
            self.note("warning", "input", "input device properties unavailable")
        # Lid / tablet-mode switches from the input subsystem switch bitmasks.
        lid = tablet = False
        devices = read_text("/proc/bus/input/devices") or ""
        for block in devices.split("\n\n"):
            sw = re.search(r"^B: SW=(.*)$", block, re.M)
            if sw:
                try:
                    bits = int(sw.group(1).replace(" ", ""), 16)
                    lid = lid or bool(bits & 0x1)        # SW_LID
                    tablet = tablet or bool(bits & 0x2)  # SW_TABLET_MODE
                except ValueError:
                    pass
        for key, value in flags.items():
            self.set(f"input.{key}", value)
        self.set("input.trackpoint", trackpoint)
        self.set("input.lid-switch", lid)
        self.set("input.tablet-mode-switch", tablet)
        self.hardware["input"] = {**flags, "trackpoint": trackpoint,
                                  "lid_switch": lid, "tablet_mode_switch": tablet}

    def probe_biometrics(self):
        readers = [d for d in self._usb if d["vendor"] in USB_FINGERPRINT_VENDORS]
        self.set("biometrics.fingerprint", bool(readers))
        # libfprint support is verified by the installer after fprintd install.
        self.set("biometrics.fingerprint.supported", None)
        self.hardware["biometrics"] = {
            "fingerprint_readers": [
                {"usb_id": f"{d['vendor']}:{d['product']}", "name": d["name"]} for d in readers
            ],
        }

    def probe_sensors(self):
        accel = gyro = light = False
        base = Path("/sys/bus/iio/devices")
        if base.exists():
            for dev in base.glob("iio:device*"):
                if (dev / "in_accel_x_raw").exists():
                    accel = True
                if (dev / "in_anglvel_x_raw").exists():
                    gyro = True
                if (dev / "in_illuminance_raw").exists():
                    light = True
        self.set("sensor.accelerometer", accel)
        self.set("sensor.gyroscope", gyro)
        self.set("sensor.ambient-light", light)
        self.hardware["sensors"] = {"accelerometer": accel, "gyroscope": gyro, "ambient_light": light}

    def probe_audio(self):
        audio = self.pci_by_class(0x04)
        sof = any((d["driver"] or "").startswith("snd_sof") for d in audio)
        hda = any((d["driver"] or "").startswith("snd_hda") for d in audio)
        self.set("audio.present", bool(audio))
        self.set("audio.sof", sof)
        self.set("audio.hda", hda)
        self.hardware["audio"] = {
            "controllers": [{"pci_id": f"{d['vendor']:04x}:{d['device']:04x}", "driver": d["driver"]} for d in audio],
        }

    def probe_camera(self):
        uvc = False
        base = Path("/sys/class/video4linux")
        if base.exists():
            for dev in base.glob("video*"):
                try:
                    driver = (dev / "device" / "driver").resolve().name
                except OSError:
                    driver = None
                if driver == "uvcvideo":
                    uvc = True
        ipu6 = any(
            d["vendor"] == PCI_INTEL and d["device"] is not None
            and f"{d['device']:04x}" in IPU6_DEVICE_IDS
            for d in self._pci
        )
        self.set("camera.uvc", uvc)
        self.set("camera.ipu6", ipu6)
        self.hardware["camera"] = {"uvc": uvc, "ipu6": ipu6}
        if ipu6:
            self.note("info", "camera", "Intel IPU6 MIPI camera detected; userspace support is not in official repositories")

    def probe_power(self):
        battery = False
        threshold = False
        base = Path("/sys/class/power_supply")
        if base.exists():
            for supply in base.iterdir():
                if read_text(supply / "type") != "Battery":
                    continue
                scope = read_text(supply / "scope")
                if scope and scope != "System":
                    continue  # peripheral batteries are not system batteries
                battery = True
                if (supply / "charge_control_start_threshold").exists() or \
                   (supply / "charge_control_end_threshold").exists():
                    threshold = True
        self.set("power.battery", battery)
        self.set("power.charge-threshold", threshold)
        self.hardware["power"] = {"battery": battery, "charge_threshold": threshold}

    def probe_connectivity(self):
        base = Path("/sys/bus/thunderbolt/devices")
        thunderbolt = base.exists() and any(base.iterdir())
        self.set("connectivity.thunderbolt", thunderbolt)
        self.set("connectivity.usb4", None)
        self.hardware["connectivity"] = {"thunderbolt": thunderbolt}

    # -- assembly ----------------------------------------------------------
    def probe_all(self):
        self.enumerate_pci()
        self.enumerate_usb()
        probes = (
            self.probe_environment, self.probe_chassis, self.probe_vendor,
            self.probe_firmware, self.probe_cpu, self.probe_memory,
            self.probe_memory_modules, self.probe_gpu, self.probe_display, self.probe_storage,
            self.probe_filesystem, self.probe_network, self.probe_input,
            self.probe_biometrics, self.probe_sensors, self.probe_audio,
            self.probe_camera, self.probe_power, self.probe_connectivity,
        )
        for probe in probes:
            try:
                probe()
            except Exception as error:  # keep the inventory going; record the gap
                self.note("warning", probe.__name__.replace("probe_", ""),
                          f"probe failed: {type(error).__name__}")
        return {"schema": SCHEMA, "hardware": self.hardware,
                "capabilities": self.cap, "diagnostics": self.diagnostics}


def validate(document):
    if document.get("schema") != SCHEMA:
        raise ValueError("unexpected detector schema")
    caps = document.get("capabilities", {})
    missing = [key for key in CAPABILITIES if key not in caps]
    if missing:
        raise ValueError(f"capability catalog incomplete: {missing[:5]}")
    for key, value in caps.items():
        if value is not None and not isinstance(value, bool):
            raise ValueError(f"capability {key!r} is not tri-state")
    return document


def render_text(document):
    hw = document["hardware"]
    cap = document["capabilities"]
    lines = []

    def section(title):
        lines.append("")
        lines.append(title)
        lines.append("-" * len(title))

    def kv(label, value):
        lines.append(f"  {label:<24} {value}")

    def yesno(value):
        return "yes" if value is True else ("no" if value is False else "unknown")

    section("SYSTEM")
    system = hw.get("system", {})
    kv("Manufacturer", system.get("manufacturer") or "unknown")
    kv("Product", system.get("product") or "unknown")
    kv("Board", system.get("board") or "unknown")
    kv("BIOS version", system.get("bios_version") or "unknown")
    chassis = hw.get("chassis", {})
    kv("Form factor", chassis.get("form_factor") or "unknown")
    env = hw.get("environment", {})
    kv("Virtualization", env.get("virtualization") or "unknown")
    kv("Container", env.get("container") or "none")
    kv("Live environment", yesno(env.get("live")))

    section("FIRMWARE")
    fw = hw.get("firmware", {})
    kv("UEFI", yesno(fw.get("uefi")))
    kv("Secure Boot", yesno(fw.get("secure_boot")))
    kv("TPM 2.0", yesno(fw.get("tpm2")))

    section("CPU")
    cpu = hw.get("cpu", {})
    kv("Model", cpu.get("model") or "unknown")
    kv("Logical processors", cpu.get("logical_processors"))
    kv("Scaling driver", cpu.get("scaling_driver") or "unknown")
    kv("Hybrid cores", yesno(cpu.get("hybrid")))
    kv("Virtualization (VT-x/AMD-V)", yesno(cap["cpu.virtualization"]))

    section("MEMORY")
    mem = hw.get("memory", {})
    kv("Total (MiB)", mem.get("total_mib"))
    kv("Swap present", yesno(mem.get("swap_present")))
    kv("ZRAM active", yesno(mem.get("zram_active")))
    kv("ZSWAP active", yesno(mem.get("zswap_active")))

    section("GRAPHICS")
    for gpu in hw.get("graphics", []):
        kv(gpu.get("vendor", "gpu"), f"{gpu.get('name') or gpu.get('pci_id')} (driver: {gpu.get('driver') or 'none'})")
    if not hw.get("graphics"):
        kv("Devices", "none detected")
    kv("Hybrid", yesno(cap["gpu.hybrid"]))

    section("STORAGE")
    for disk in hw.get("storage", {}).get("devices", []):
        kv(disk.get("name", "disk"), f"{disk.get('model') or ''} {disk.get('size') or ''} ({disk.get('transport') or 'unknown'})".strip())
    kv("Root filesystem", hw.get("filesystem", {}).get("root") or "unknown")
    kv("Encrypted", yesno(cap["storage.encrypted"]))

    section("NETWORK")
    net = hw.get("network", {})
    kv("Ethernet", yesno(cap["network.ethernet"]))
    kv("Wi-Fi", yesno(cap["network.wifi"]))
    for wifi in net.get("wifi_controllers", []):
        kv("  Wi-Fi device", f"{wifi.get('name') or wifi.get('pci_id')} (driver: {wifi.get('driver') or 'none'})")
    kv("Bluetooth", yesno(cap["network.bluetooth"]))
    kv("WWAN", yesno(cap["network.wwan"]))

    section("INPUT & SENSORS")
    inp = hw.get("input", {})
    for key in ("keyboard", "touchpad", "touchscreen", "stylus", "trackpoint", "lid_switch", "tablet_mode_switch"):
        kv(key.replace("_", " "), yesno(inp.get(key)))
    sensors = hw.get("sensors", {})
    for key in ("accelerometer", "gyroscope", "ambient_light"):
        kv(key.replace("_", " "), yesno(sensors.get(key)))
    readers = hw.get("biometrics", {}).get("fingerprint_readers", [])
    kv("Fingerprint reader", ", ".join(r["usb_id"] for r in readers) if readers else "none")

    section("AUDIO / CAMERA / POWER")
    kv("Audio present", yesno(cap["audio.present"]))
    kv("Intel SOF", yesno(cap["audio.sof"]))
    kv("UVC camera", yesno(cap["camera.uvc"]))
    kv("IPU6 MIPI camera", yesno(cap["camera.ipu6"]))
    kv("System battery", yesno(cap["power.battery"]))
    kv("Charge threshold", yesno(cap["power.charge-threshold"]))
    kv("Thunderbolt", yesno(cap["connectivity.thunderbolt"]))

    if document["diagnostics"]:
        section("DIAGNOSTICS")
        for diag in document["diagnostics"]:
            lines.append(f"  [{diag['severity'].upper()}] {diag['subsystem']}: {diag['message']}")
    return "\n".join(lines).lstrip()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only nlzOS hardware detector.")
    parser.add_argument("--json", action="store_true",
                        help="emit the machine-readable document on stdout")
    args = parser.parse_args(argv)

    error = Detector.check_prerequisites()
    if error:
        print(f"hardware.py: {error}", file=sys.stderr)
        return 2

    detector = Detector()
    try:
        document = validate(detector.probe_all())
    except (ValueError, RuntimeError) as exc:
        print(f"hardware.py: detection contract failure: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(document, indent=2, sort_keys=True))
    else:
        print(render_text(document))
    return 0


if __name__ == "__main__":
    sys.exit(main())
