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
from fnmatch import fnmatchcase
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCHEMA = 1
ARCHITECTURE = "x86_64"

# Commands the probes actually invoke. All are supplied by the mandatory base
# profile; the detector refuses to run if any is missing (no reduced mode).
REQUIRED_TOOLS = (
    "uname",                # coreutils
    "systemd-detect-virt",  # systemd
    "lscpu",                # util-linux
    "lspci",                # pciutils
    "mokutil",              # mokutil
    "lsblk",                # util-linux-systemd
    "findmnt",              # util-linux-systemd
    "rfkill",               # util-linux
    "fstrim",               # util-linux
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
    "virtualization.other", "virtualization.spice",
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
    "gpu.driver-bound", "gpu.render-node", "gpu.inventory-complete",
    "display.internal", "display.external", "display.vrr", "display.hdr", "display.backlight",
    "storage.nvme", "storage.sata", "storage.ssd", "storage.hdd", "storage.emmc",
    "storage.removable", "storage.discard", "storage.trim-eligible", "storage.raid", "storage.lvm",
    "storage.encrypted",
    "filesystem.btrfs", "filesystem.root-btrfs",
    "network.ethernet", "network.wifi", "network.bluetooth", "network.wwan",
    "network.usb-ethernet", "network.wifi-intel", "network.bluetooth-initialized",
    "network.bluetooth-blocked", "network.wifi-blocked", "network.wwan-initialized",
    "network.wwan-blocked",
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

# These vendors also ship non-readers. An unclassified product is inconclusive.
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


def read_int(path, base=0):
    value = read_text(path)
    if value is None:
        return None
    try:
        return int(value, base)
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
            cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C"},
            text=True, errors="replace",
            timeout=timeout, check=False,
        )
        return result.returncode, result.stdout
    except (OSError, subprocess.SubprocessError):
        return None, ""


def exists(path):
    try:
        Path(path).stat()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return None


def any_evidence(values, complete=True):
    """One observation proves presence; absence needs a complete search."""
    for value in values:
        if value is True:
            return True
        if value is None:
            complete = False
    return False if complete else None


def driver_binding(device):
    link = device / "driver"
    try:
        link.readlink()
    except FileNotFoundError:
        return (None, False) if exists(device) else (None, None)
    except OSError:
        return None, None
    try:
        return link.resolve(strict=True).name, True
    except (OSError, RuntimeError):
        return None, None


def pci_id(device):
    if device["device"] is not None:
        return f"{device['vendor']:04x}:{device['device']:04x}"
    return None


def root_filesystem():
    code, out = run(["findmnt", "-n", "-o", "FSTYPE", "--mountpoint", "/"])
    if code == 0 and re.fullmatch(r"[a-zA-Z0-9_.+-]+", out.strip()):
        return out.strip()
    return None


def edid_hdr_support(path):
    """Read only EDID extension/block headers to find HDR static metadata."""
    try:
        with Path(path).open("rb") as edid:
            edid.seek(126)
            count = edid.read(1)
            if len(count) != 1:
                return None
            extensions = count[0]
            for index in range(1, extensions + 1):
                edid.seek(128 * index)
                head = edid.read(4)
                if len(head) != 4:
                    return None
                if head[0] != 0x02:
                    continue
                dtd_offset = head[2]
                end = dtd_offset if 4 <= dtd_offset <= 127 else 127
                position = 4
                while position < end:
                    edid.seek(128 * index + position)
                    block = edid.read(1)
                    if len(block) != 1:
                        return None
                    if block[0] == 0:
                        break
                    tag, length = block[0] >> 5, block[0] & 0x1F
                    if tag == 7:
                        if length < 1:
                            return None
                        edid.seek(128 * index + position + 1)
                        extended = edid.read(1)
                        if len(extended) != 1:
                            return None
                        if extended[0] == 0x06:
                            return True
                    position += 1 + length
            return False
    except OSError:
        return None


def module_alias_patterns():
    """Return native module alias patterns when the running modules database is readable."""
    release = read_text("/proc/sys/kernel/osrelease")
    if not release or not re.fullmatch(r"[A-Za-z0-9._+-]+", release):
        return None
    for base in (Path("/usr/lib/modules"), Path("/lib/modules")):
        path = base / release / "modules.alias"
        try:
            lines = path.read_text(errors="replace").splitlines()
        except OSError:
            continue
        patterns = []
        for line in lines:
            if line.startswith("alias ") and len(line.split()) == 3:
                _, pattern, module = line.split()
                patterns.append((pattern, module))
        return patterns
    return None



def gpu_dedicated_memory(card):
    if card is None:
        return None
    vram = read_int(card / "device" / "mem_info_vram_total")
    if vram is not None:
        return vram > 0
    for path in (card / "device" / "lmem", card / "device" / "lmem_total",
                 card / "device" / "gt" / "gt0" / "lmem",
                 card / "device" / "gt" / "gt0" / "lmem_total"):
        if exists(path) is True:
            return True
    return None

class Detector:
    def __init__(self):
        self.hardware = {}
        self.cap = {key: None for key in CAPABILITIES}
        self.diagnostics = []
        self._pci = []
        self._usb = []
        self._pci_complete = self._usb_complete = False

    # -- helpers -----------------------------------------------------------
    def note(self, severity, subsystem, message):
        self.diagnostics.append(
            {"severity": severity, "subsystem": subsystem, "message": message}
        )

    def set(self, key, value):
        if key not in self.cap:
            raise ValueError(f"unknown capability {key!r}")
        self.cap[key] = value

    def entries(self, path, subsystem, pattern=None):
        try:
            return sorted(entry for entry in Path(path).iterdir()
                          if pattern is None or entry.match(pattern))
        except OSError:
            self.note("info", subsystem, "device inventory unavailable")
            return None

    def pci_any(self, observations):
        return any_evidence(observations, self._pci_complete)

    def usb_any(self, observations):
        return any_evidence(observations, self._usb_complete)

    # -- guards ------------------------------------------------------------
    @staticmethod
    def check_prerequisites():
        """Return an error string, or None when the host is probeable."""
        if sys.platform != "linux":
            return "hardware detection requires Linux"
        if os.geteuid() != 0:
            return "hardware detection requires root privileges; run with sudo"
        missing = [tool for tool in REQUIRED_TOOLS if shutil.which(tool) is None]
        if missing:
            return ("missing required detection tools: " + ", ".join(missing)
                    + " (install the nlzOS base profile)")
        code, architecture = run(["uname", "-m"])
        if code != 0 or architecture.strip() != ARCHITECTURE:
            return f"unsupported or unknown architecture ({ARCHITECTURE} required)"
        return None

    # -- enumeration -------------------------------------------------------
    def enumerate_pci(self):
        names = {}
        code, out = run(["lspci", "-Dnn"])
        if code == 0:
            for line in out.splitlines():
                match = re.match(r"^([0-9a-fA-F:.]+)\s+(.*)$", line)
                if match:
                    names[match.group(1)] = match.group(2)
        else:
            self.note("info", "pci", "PCI product names unavailable")
        entries = self.entries("/sys/bus/pci/devices", "pci")
        if entries is None:
            return
        complete = True
        for slot in entries:
            vendor = read_int(slot / "vendor")
            device = read_int(slot / "device")
            klass = read_int(slot / "class")
            if vendor is None or not 0 <= vendor <= 0xffff or klass is None or not 0 <= klass <= 0xffffff:
                complete = False
                continue
            if device is None or not 0 <= device <= 0xffff:
                complete = False
                device = None
            driver, bound = driver_binding(slot)
            self._pci.append({
                "slot": slot.name,
                "modalias": read_text(slot / "modalias"),
                "vendor": vendor,
                "device": device,
                "class": klass >> 16,
                "subclass": (klass >> 8) & 0xFF,
                "subsystem_vendor": read_int(slot / "subsystem_vendor"),
                "subsystem_device": read_int(slot / "subsystem_device"),
                "revision": read_int(slot / "revision"),
                "driver": driver, "driver_bound": bound,
                "name": names.get(slot.name, ""),
            })
        self._pci_complete = complete
        if not complete:
            self.note("warning", "pci", "incomplete PCI device information")

    def enumerate_usb(self):
        entries = self.entries("/sys/bus/usb/devices", "usb")
        if entries is None:
            return
        complete = True
        for dev in entries:
            if ":" in dev.name or dev.name.startswith("usb"):
                continue  # Interfaces are inventoried under their device; skip root hubs.
            vendor = read_text(dev / "idVendor")
            product = read_text(dev / "idProduct")
            if not all(re.fullmatch("[0-9a-fA-F]{4}", v or "") for v in (vendor, product)):
                complete = False
                continue
            interfaces = []
            for interface in entries:
                if not interface.name.startswith(dev.name + ":"):
                    continue
                driver, bound = driver_binding(interface)
                interfaces.append({
                    "class": read_int(interface / "bInterfaceClass", 16),
                    "subclass": read_int(interface / "bInterfaceSubClass", 16),
                    "protocol": read_int(interface / "bInterfaceProtocol", 16),
                    "driver": driver, "driver_bound": bound,
                })
            code, out = run(["udevadm", "info", "--query=property",
                             "--property=ID_MODEL_FROM_DATABASE", str(dev)])
            model = re.fullmatch(r"ID_MODEL_FROM_DATABASE=(.+)", out.strip()) if code == 0 else None
            name = model.group(1) if model else ""
            if code != 0:
                complete = False
                self.note("info", "usb", "USB product name unavailable")
            record = {
                "vendor": vendor.lower(), "product": product.lower(), "name": name,
                "class": read_int(dev / "bDeviceClass", 16),
                "subclass": read_int(dev / "bDeviceSubClass", 16),
                "protocol": read_int(dev / "bDeviceProtocol", 16),
                "interfaces": interfaces,
            }
            if (read_int(dev / "bNumInterfaces") != len(interfaces)
                    or any(d[k] is None or not 0 <= d[k] <= 0xff for d in [record, *interfaces]
                           for k in ("class", "subclass", "protocol"))):
                complete = False
            self._usb.append(record)
        self._usb_complete = complete
        if not complete:
            self.note("warning", "usb", "incomplete USB device or interface information")

    def pci_by_class(self, base_class):
        return [d for d in self._pci if d["class"] == base_class]

    # -- subsystem probes --------------------------------------------------
    def probe_environment(self):
        info = {"architecture": ARCHITECTURE}
        for option, field, capability in (("--vm", "virtualization", "virtual-machine"),
                                          ("--container", "container", "container")):
            code, out = run(["systemd-detect-virt", option])
            kind = out.strip()
            if code == 1 and kind == "none":
                present = False
            elif code == 0 and kind != "none" and re.fullmatch("[a-z0-9-]+", kind):
                present = True
            else:
                kind = present = None
            info[field] = kind
            self.set(f"environment.{capability}", present)
        code, out = run(["systemd-detect-virt", "--chroot"])
        chroot = None
        if not out.strip() and code == 0:
            chroot = True
        elif not out.strip() and code == 1:
            # systemd also exits 1 on errors, e.g. inaccessible PID 1 root.
            try:
                if os.path.samefile("/", "/proc/1/root"):
                    chroot = False
            except OSError:
                pass
        info["chroot"] = chroot
        self.set("environment.chroot", chroot)
        root = root_filesystem()
        live = any_evidence([exists("/run/live"), exists("/run/initramfs/live"),
                             root in ("overlay", "squashfs", "iso9660") if root else None])
        info["live"] = live
        self.set("environment.live", live)
        self.hardware["environment"] = info
        guest = any_evidence([self.cap["environment.virtual-machine"],
                              self.cap["environment.container"], chroot, live])
        self.set("environment.bare-metal", None if guest is None else not guest)
        virt_map = {
            "kvm": "virtualization.kvm", "qemu": "virtualization.qemu",
            "vmware": "virtualization.vmware", "oracle": "virtualization.virtualbox",
            "microsoft": "virtualization.hyperv", "xen": "virtualization.xen",
            "parallels": "virtualization.parallels", "bhyve": "virtualization.bhyve",
            "amazon": "virtualization.amazon",
        }
        vm = info["virtualization"]
        if vm is not None:
            selected = virt_map.get(vm, "virtualization.other") if vm != "none" else None
            for key in CAPABILITIES:
                if key.startswith("virtualization."):
                    self.set(key, key == selected)
        if None in info.values():
            self.note("warning", "environment", "some environment checks were inconclusive")

    def probe_chassis(self):
        chassis_type = read_int("/sys/class/dmi/id/chassis_type")
        info = {"type_code": chassis_type, "form_factor": None}
        form = None
        if chassis_type is not None:
            if chassis_type == 31:
                form = "convertible"
            elif chassis_type == 32:
                form = "detachable"
            elif chassis_type in CHASSIS_TABLET:
                form = "tablet"
            elif chassis_type in CHASSIS_PORTABLE:
                form = "laptop"
            elif chassis_type in CHASSIS_SERVER:
                form = "server"
            elif chassis_type in CHASSIS_DESKTOP:
                form = "all-in-one" if chassis_type == 13 else ("mini-pc" if chassis_type in (35, 36) else "desktop")
        info["form_factor"] = form
        self.hardware["chassis"] = info
        if not form:
            self.note("info", "chassis", "chassis type could not be determined")
            return
        for key in CAPABILITIES:
            if key.startswith("chassis."):
                self.set(key, key == f"chassis.{form}")
        self.set("chassis.portable", chassis_type in CHASSIS_PORTABLE)

    def probe_vendor(self):
        self.hardware["system"] = {
            "manufacturer": read_text("/sys/class/dmi/id/sys_vendor"),
            "product": read_text("/sys/class/dmi/id/product_name"),
            "board": read_text("/sys/class/dmi/id/board_name"),
            "bios_version": read_text("/sys/class/dmi/id/bios_version"),
        }
        system = self.hardware["system"]
        blob = " ".join(system[k] or "" for k in ("manufacturer", "product", "board")).lower()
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
        if not system["manufacturer"] and matched == "vendor.other":
            self.note("info", "system", "system vendor unavailable")
            return
        for key in CAPABILITIES:
            if key.startswith("vendor."):
                self.set(key, key == matched)

    def probe_firmware(self):
        uefi = exists("/sys/firmware/efi")
        self.set("firmware.uefi", uefi)
        secure = None
        if uefi:
            code, out = run(["mokutil", "--sb-state"])
            text = out.lower()
            if code == 0 and "secureboot enabled" in text:
                secure = True
            elif code == 0 and "secureboot disabled" in text:
                secure = False
            else:
                self.note("info", "firmware", "Secure Boot status unavailable")
        self.set("firmware.secure-boot", secure)
        tpm_dirs = self.entries("/sys/class/tpm", "firmware", "tpm[0-9]*")
        self.set("firmware.tpm", bool(tpm_dirs) if tpm_dirs is not None else None)
        versions = [read_int(d / "tpm_version_major") for d in tpm_dirs or []]
        tpm2 = any_evidence(({1: False, 2: True}.get(v) for v in versions), tpm_dirs is not None)
        self.set("firmware.tpm2", tpm2)
        self.hardware["firmware"] = {"uefi": uefi, "secure_boot": secure, "tpm2": tpm2}

    def probe_cpu(self):
        fields = {}
        code, out = run(["lscpu", "-J"])
        if code == 0:
            try:
                fields = {item["field"].rstrip(":"): item["data"].strip()
                          for item in json.loads(out).get("lscpu", [])
                          if isinstance(item.get("field"), str) and isinstance(item.get("data"), str)}
            except (KeyError, ValueError, TypeError):
                fields = {}
        vendor = fields.get("Vendor ID") or None
        flags = set(fields.get("Flags", "").split())
        model = fields.get("Model name") or None
        logical = int(fields["CPU(s)"]) if fields.get("CPU(s)", "").isdigit() else None
        if vendor:
            self.set("cpu.intel", vendor == "GenuineIntel")
            self.set("cpu.amd", vendor == "AuthenticAMD")
        if flags:
            self.set("cpu.virtualization", bool(flags & {"vmx", "svm"}))
            self.set("cpu.avx2", "avx2" in flags)
            self.set("cpu.avx512", any(f.startswith("avx512") for f in flags))
        if not vendor or not flags:
            self.note("warning", "cpu", "CPU vendor or features unavailable")
        self.set("cpu.smt", {0: False, 1: True}.get(read_int("/sys/devices/system/cpu/smt/active")))
        scaling = read_text("/sys/devices/system/cpu/cpu0/cpufreq/scaling_driver")
        if scaling:
            self.set("cpu.intel-pstate", scaling in ("intel_pstate", "intel_cpufreq"))
            self.set("cpu.amd-pstate", scaling in ("amd_pstate", "amd-pstate", "amd-pstate-epp"))
        boost = read_text("/sys/devices/system/cpu/cpufreq/boost")
        if boost in ("0", "1"):
            self.set("cpu.boost", boost == "1")
        else:
            no_turbo = read_text("/sys/devices/system/cpu/intel_pstate/no_turbo")
            self.set("cpu.boost", {"0": True, "1": False}.get(no_turbo))
        hybrid = True if "hybrid_cpu" in flags else None
        self.set("cpu.hybrid", hybrid)
        iommu = self.entries("/sys/class/iommu", "cpu")
        if iommu is not None:
            self.set("cpu.iommu-active", bool(iommu))
        nodes = self.entries("/sys/devices/system/node", "memory", "node[0-9]*")
        if nodes:
            self.set("memory.numa", len(nodes) > 1)
        self.hardware["cpu"] = {
            "vendor": vendor, "model": model, "logical_processors": logical or None,
            "scaling_driver": scaling, "hybrid": hybrid,
        }

    def probe_memory(self):
        meminfo = read_text("/proc/meminfo") or ""
        total_kb = None
        match = re.search(r"^MemTotal:\s*(\d+)\s*kB", meminfo, re.M)
        if match:
            total_kb = int(match.group(1))
        match = re.search(r"^SwapTotal:\s*(\d+)\s*kB", meminfo, re.M)
        swap_present = int(match.group(1)) > 0 if match else None
        self.set("memory.swap-present", swap_present)
        # Filter in lsblk: swap filenames and device-mapper names can contain identifiers.
        code, out = run(["lsblk", "--filter", 'MOUNTPOINT == "[SWAP]"', "-ln", "-o", "KNAME"])
        if code == 0 and all(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._!+-]*", d) for d in out.splitlines()):
            devices = out.splitlines()
            if devices:
                swap_present = True
                self.set("memory.swap-present", True)
            self.set("memory.zram-active", any(d.startswith("zram") for d in devices))
            self.set("memory.disk-swap", any(not d.startswith("zram") for d in devices))
        elif swap_present is False:
            self.set("memory.zram-active", False)
            self.set("memory.disk-swap", False)
        else:
            self.note("info", "memory", "active swap devices unavailable")
        blocks = self.entries("/sys/block", "memory", "zram[0-9]*")
        configured = any_evidence([bool(blocks) if blocks is not None else None,
                                   exists("/etc/systemd/zram-generator.conf"),
                                   exists("/etc/systemd/zram-generator.conf.d")])
        self.set("memory.zram-configured", configured)
        zswap = read_text("/sys/module/zswap/parameters/enabled")
        self.set("memory.zswap-active", {"Y": True, "N": False}.get(zswap))
        self.hardware["memory"] = {
            "total_mib": total_kb // 1024 if total_kb is not None else None,
            "swap_present": swap_present, "zram_active": self.cap["memory.zram-active"],
            "zswap_active": self.cap["memory.zswap-active"],
        }

    def probe_memory_modules(self):
        entries = self.entries("/sys/firmware/dmi/entries", "memory")
        if entries is None:
            return
        modules = []
        ecc = []
        incomplete = False
        for entry in entries:
            if not entry.name.startswith(("16-", "17-")):
                continue
            try:
                # SMBIOS types 16/17: never buffer the adjacent identifying strings.
                with (entry / "raw").open("rb", buffering=0) as data:
                    header = data.read(2)
                    if len(header) != 2 or not entry.name.startswith(f"{header[0]}-"):
                        incomplete = True
                        continue
                    length = header[1]

                    def field(offset, width=1):
                        if offset + width > length:
                            return None
                        data.seek(offset)
                        value = data.read(width)
                        return int.from_bytes(value, "little") if len(value) == width else None

                    if entry.name.startswith("16-"):
                        ecc.append({3: False, 4: False, 5: True, 6: True, 7: True}.get(field(6)))
                        continue
                    size = field(12, 2)
                    if size == 0:
                        continue  # empty slot
                    if size == 0x7fff:
                        size = field(28, 4)
                    elif size in (None, 0xffff):
                        size = None
                    elif size & 0x8000:
                        size = (size & 0x7fff) // 1024
                    speed = field(21, 2)
                    if speed == 0xffff:
                        speed = field(84, 4)
                    modules.append({"size_mib": size, "type_code": field(18), "speed_mt_s": speed or None})
            except OSError:
                incomplete = True
        if incomplete or not ecc:
            self.note("info", "memory", "some memory module details unavailable")
        self.set("memory.ecc", any_evidence(ecc, bool(ecc) and not incomplete))
        self.hardware.setdefault("memory", {})["modules"] = modules

    def drm_card_for_slot(self, slot):
        target = Path("/sys/bus/pci/devices") / slot
        try:
            target = target.resolve(strict=True)
        except OSError:
            return None
        for card in self.entries("/sys/class/drm", "graphics", "card[0-9]*") or []:
            try:
                if (card / "device").resolve(strict=True) == target:
                    return card
            except OSError:
                continue
        return None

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
            card = self.drm_card_for_slot(dev["slot"])
            boot_vga = {0: False, 1: True}.get(read_int(Path("/sys/bus/pci/devices") / dev["slot"] / "boot_vga"))
            gpus.append({
                "vendor": kind, "slot": dev["slot"], "modalias": dev["modalias"],
                "pci_id": pci_id(dev), "name": dev["name"], "subclass": dev["subclass"],
                "driver": dev["driver"], "driver_bound": dev["driver_bound"],
                "boot_vga": boot_vga, "dedicated_memory": gpu_dedicated_memory(card),
            })
        self.hardware["graphics"] = gpus
        self.set("gpu.inventory-complete", self._pci_complete and all(g["modalias"] for g in gpus))
        self.set("gpu.present", self.pci_any([bool(gpus)]))
        for kind in ("intel", "amd", "nvidia", "virtual"):
            self.set(f"gpu.{kind}", self.pci_any(g["vendor"] == kind for g in gpus))
        self.set("gpu.multiple", self.pci_any([len(gpus) > 1]))
        nonvirtual = [gpu for gpu in gpus if gpu["vendor"] != "virtual"]
        if not self._pci_complete:
            self.set("gpu.hybrid", None)
        elif len(nonvirtual) <= 1:
            self.set("gpu.hybrid", False)
        elif len({gpu["vendor"] for gpu in nonvirtual}) > 1:
            self.set("gpu.hybrid", True)
        else:
            self.set("gpu.hybrid", None)
        discrete, integrated = [], []
        for gpu in nonvirtual:
            dedicated = gpu["dedicated_memory"]
            if dedicated is True or gpu["subclass"] == 2:
                discrete.append(True)
                integrated.append(False)
            elif (gpu["vendor"] == "intel" and gpu["driver"] in ("i915", "xe")
                  and gpu["boot_vga"] is True and dedicated is not True):
                discrete.append(False)
                integrated.append(True)
            elif (gpu["vendor"] == "amd" and gpu["driver"] in ("amdgpu", "radeon")
                  and gpu["boot_vga"] is True and dedicated is False):
                discrete.append(False)
                integrated.append(True)
            else:
                discrete.append(None)
                integrated.append(None)
        complete = self._pci_complete
        self.set("gpu.discrete", any(discrete) if any(v is True for v in discrete)
                 else (False if complete and not any(v is None for v in discrete) else None))
        self.set("gpu.integrated", any(integrated) if any(v is True for v in integrated)
                 else (False if complete and not any(v is None for v in integrated) else None))
        self.set("gpu.driver-bound", self.pci_any(g["driver_bound"] for g in gpus))
        render = self.entries("/sys/class/drm", "graphics", "renderD*")
        if render is not None:
            self.set("gpu.render-node", bool(render))
        for gpu in gpus:
            if gpu["driver_bound"] is False:
                self.note("warning", "graphics",
                          f"graphics device {gpu['pci_id'] or 'unknown'} has no bound kernel driver")

    def probe_display(self):
        cards = self.entries("/sys/class/drm", "display", "card*-*")
        if cards is None:
            return
        connectors = []
        internal, external, vrr, hdr = [], [], [], []
        statuses_complete = True
        for card in cards:
            status = read_text(card / "status")
            name = card.name.split("-", 1)[1]
            connected = {"connected": True, "disconnected": False}.get(status)
            if connected is None:
                statuses_complete = False
            group = internal if name.startswith(("eDP", "DSI", "LVDS")) else external
            group.append(connected)
            vrr.append({"0": False, "1": True}.get(read_text(card / "vrr_capable")))
            hdr_value = edid_hdr_support(card / "edid") if connected is True else False
            if hdr_value is not None:
                hdr.append(hdr_value)
            elif connected is not False:
                statuses_complete = False
            connectors.append({"connector": name, "status": status, "hdr": hdr_value if connected is True else None})
        backlight = self.entries("/sys/class/backlight", "display")
        self.set("display.backlight", bool(backlight) if backlight is not None else None)
        self.hardware["display"] = {
            "connectors": connectors,
            "backlight_devices": len(backlight) if backlight is not None else None,
        }
        self.set("display.internal", any_evidence(internal))
        self.set("display.external", any_evidence(external))
        self.set("display.vrr", any_evidence(vrr, bool(vrr)))
        self.set("display.hdr", any_evidence(hdr, statuses_complete))

    def probe_storage(self):
        code, out = run(["lsblk", "-Jl", "-o", "KNAME,TYPE,SIZE,ROTA,RM,TRAN,MODEL"])
        if code != 0:
            self.note("warning", "storage", "block device inventory unavailable")
            return
        try:
            devices = json.loads(out)["blockdevices"]
            if not isinstance(devices, list) or not all(
                isinstance(d, dict) and isinstance(d.get("type"), str) and d["type"]
                and isinstance(d.get("kname"), str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._!+-]*", d["kname"])
                for d in devices
            ):
                raise ValueError
        except (KeyError, ValueError, TypeError, RecursionError):
            self.note("warning", "storage", "could not parse block device inventory")
            return
        disks = [d for d in devices if d["type"] == "disk"
                 and not d["kname"].startswith(("zram", "loop", "ram"))]
        for bus in ("nvme", "sata"):
            self.set(f"storage.{bus}", any_evidence(
                True if bus == "nvme" and d["kname"].startswith("nvme") else
                d["tran"] == bus if d.get("tran") else None for d in disks))
        for key, field, flag in (("ssd", "rota", False), ("hdd", "rota", True), ("removable", "rm", True)):
            self.set(f"storage.{key}", any_evidence(
                d[field] == flag if isinstance(d.get(field), bool) else None for d in disks))
        self.set("storage.emmc", any(d["kname"].startswith("mmcblk") for d in disks))
        self.set("storage.raid", any(d["type"].startswith("raid") for d in devices))
        self.set("storage.lvm", any(d["type"] == "lvm" for d in devices))
        self.set("storage.encrypted", any(d["type"] == "crypt" for d in devices))
        discard = [read_int(f"/sys/block/{d['kname']}/queue/discard_max_bytes") for d in disks]
        self.set("storage.discard", any_evidence(n > 0 if n is not None else None for n in discard))
        self.set("storage.trim-eligible", self.trim_eligibility())
        self.hardware["storage"] = {
            "devices": [
                {"name": d["kname"], "type": d["type"], "size": d.get("size"),
                 "transport": d.get("tran"), "rotational": d.get("rota"), "model": d.get("model")}
                for d in disks
            ],
        }

    def trim_eligibility(self):
        """Use the native non-modifying TRIM check for the root filesystem."""
        code, out = run(["fstrim", "--dry-run", "--verbose", "/"])
        if code is None:
            return None
        return code == 0 and "(dry run)" in out and "trimmed" in out

    def probe_filesystem(self):
        root_fs = root_filesystem()
        if root_fs:
            self.set("filesystem.root-btrfs", root_fs == "btrfs")
        else:
            self.note("warning", "filesystem", "root filesystem type unavailable")
        code, out = run(["findmnt", "-ln", "-o", "FSTYPE"])
        if root_fs == "btrfs":
            self.set("filesystem.btrfs", True)
        elif code == 0 and out.strip() and all(re.fullmatch(r"[a-zA-Z0-9_.+-]+", t) for t in out.splitlines()):
            self.set("filesystem.btrfs", "btrfs" in out.splitlines())
        else:
            self.note("info", "filesystem", "mounted filesystem types unavailable")
        self.hardware["filesystem"] = {"root": root_fs}

    def probe_network(self):
        controllers = self.pci_by_class(0x02)
        wifi_ctrl = [d for d in controllers if d["subclass"] == 0x80]
        eth_ctrl = [d for d in controllers if d["subclass"] == 0x00]
        interfaces = [i for d in self._usb for i in d["interfaces"]]
        usb_eth = self.usb_any(
            (i["class"] == 0x02 and i["subclass"] in (0x06, 0x0C, 0x0D))
            or i["driver"] in ("asix", "ax88179_178a", "r8152", "cdc_ether") for i in interfaces)
        self.set("network.ethernet", any_evidence([self.pci_any([bool(eth_ctrl)]), usb_eth]))
        self.set("network.usb-ethernet", usb_eth)
        self.set("network.wifi", self.pci_any([bool(wifi_ctrl)]))
        self.set("network.wifi-intel", self.pci_any(d["vendor"] == PCI_INTEL for d in wifi_ctrl))
        bluetooth = self.entries("/sys/class/bluetooth", "network", "hci[0-9]*")
        bt_initialized = bool(bluetooth) if bluetooth is not None else None
        usb_bt = self.usb_any((d["class"], d["subclass"], d["protocol"]) == (0xE0, 1, 1)
                              or d.get("driver") == "btusb" for d in self._usb + interfaces)
        self.set("network.bluetooth", any_evidence([bt_initialized, usb_bt]))
        self.set("network.bluetooth-initialized", bt_initialized)
        wwan = self.entries("/sys/class/wwan", "network")
        wwan_initialized = bool(wwan) if wwan is not None else None
        # Identify cellular controllers even before ModemManager/wwan sysfs exist.
        wwan_controller = self.pci_any(d["driver"] in {"iosm", "mhi_pci_generic"} for d in self._pci) or self.usb_any(
            i["driver"] in {"qmi_wwan", "cdc_mbim"} or (i["class"] == 0x0A and i["protocol"] == 0x02)
            for d in self._usb for i in d["interfaces"])
        self.set("network.wwan-initialized", wwan_initialized)
        self.set("network.wwan", any_evidence([wwan_initialized, wwan_controller]))
        code, out = run(["rfkill", "-nr", "-o", "TYPE,SOFT,HARD"])
        if code == 0:
            radios = {"wlan": [], "bluetooth": [], "wwan": []}
            for line in out.splitlines():
                fields = line.split()
                if fields and fields[0] in radios:
                    states = [{"blocked": True, "unblocked": False}.get(s) for s in fields[1:]]
                    radios[fields[0]].append(any_evidence(states, len(states) == 2))
            for radio, key in (("wlan", "wifi"), ("bluetooth", "bluetooth"), ("wwan", "wwan")):
                if radios[radio]:
                    self.set(f"network.{key}-blocked", any_evidence(radios[radio]))
            if radios["wwan"]:
                self.set("network.wwan", True)
        else:
            self.note("info", "network", "radio block status unavailable")
        self.hardware["network"] = {
            "ethernet_controllers": [d["name"] for d in eth_ctrl],
            "wifi_controllers": [{"pci_id": pci_id(d), "driver": d["driver"], "driver_bound": d["driver_bound"],
                                  "name": d["name"]} for d in wifi_ctrl],
            "bluetooth_initialized": bt_initialized,
            "wwan_initialized": wwan_initialized,
            "wwan_controller": wwan_controller,
        }
        for dev in wifi_ctrl + eth_ctrl:
            if dev["driver_bound"] is False:
                self.note("warning", "network",
                          f"network controller {pci_id(dev) or 'unknown'} has no bound kernel driver")

    def probe_input(self):
        events = self.entries("/sys/class/input", "input", "event[0-9]*")
        if events is None:
            return
        properties = {"keyboard": "ID_INPUT_KEYBOARD", "touchpad": "ID_INPUT_TOUCHPAD",
                      "touchscreen": "ID_INPUT_TOUCHSCREEN", "stylus": "ID_INPUT_TABLET",
                      "trackpoint": "ID_INPUT_POINTINGSTICK", "joystick": "ID_INPUT_JOYSTICK"}
        flags = {}
        switches = []
        observed = set()
        complete = True
        for event in events:
            code, out = run(["udevadm", "info", "--query=property",
                             "--property=ID_INPUT," + ",".join(properties.values()), str(event)])
            if code == 0 and "ID_INPUT=1" in out.splitlines():
                observed.update(out.splitlines())
            else:
                complete = False
            switches.append(read_int(event / "device/capabilities/sw", 16))
        if not complete or None in switches:
            self.note("warning", "input", "some input properties or switches unavailable")
        for key, prop in properties.items():
            flags[key] = any_evidence([f"{prop}=1" in observed], complete)
        for key, mask in (("lid_switch", 1), ("tablet_mode_switch", 2)):
            flags[key] = any_evidence(bool(bits & mask) if bits is not None else None for bits in switches)
        for key, value in flags.items():
            if key == "joystick":
                continue
            self.set("input." + key.replace("_", "-"), value)
        self.hardware["input"] = flags

    def probe_biometrics(self):
        # Only driver-specific VID:PID pairs: hwdb's unsupported list also contains card readers.
        hwdb = read_text("/usr/lib/udev/hwdb.d/60-autosuspend-fingerprint-reader.hwdb") or ""
        ids = set()
        for block in hwdb.split("\n\n"):
            if block.startswith("# Supported by libfprint driver "):
                ids.update(re.findall(r"^usb:v([0-9a-f]{4})p([0-9a-f]{4})\*$", block.lower(), re.M))
        model = re.compile(r"\bfinger[ -]?print(?:$| (?:swipe |touch )?"
                           r"(?:reader|sensor|scanner|device|coprocessor)\b)", re.I)
        readers = [d for d in self._usb if (d["vendor"], d["product"]) in ids or model.search(d["name"])]
        uncertain = any(not d["name"] and (not ids or d["vendor"] in USB_FINGERPRINT_VENDORS) for d in self._usb)
        self.set("biometrics.fingerprint", any_evidence([bool(readers)], self._usb_complete and not uncertain))
        if uncertain and not readers:
            self.note("info", "biometrics", "USB product could not be identified as a fingerprint reader")
        for reader in readers:
            reader["supported"] = (reader["vendor"], reader["product"]) in ids
        supported = [reader["supported"] for reader in readers]
        if any(supported):
            self.set("biometrics.fingerprint.supported", True)
        elif not readers and self.cap["biometrics.fingerprint"] is False:
            self.set("biometrics.fingerprint.supported", False)
        elif readers:
            self.set("biometrics.fingerprint.supported", None)
        self.hardware["biometrics"] = {
            "fingerprint_readers": [
                {"usb_id": f"{d['vendor']}:{d['product']}", "name": d["name"],
                 "supported": d["supported"]} for d in readers
            ],
        }

    def probe_sensors(self):
        devices = self.entries("/sys/bus/iio/devices", "sensors", "iio:device*")
        if devices is None:
            return
        sensors = {}
        for key, field in (("accelerometer", "in_accel_x_raw"), ("gyroscope", "in_anglvel_x_raw"),
                           ("ambient-light", "in_illuminance_raw")):
            value = any_evidence(exists(d / field) for d in devices)
            self.set(f"sensor.{key}", value)
            sensors[key.replace("-", "_")] = value
        self.hardware["sensors"] = sensors

    def probe_audio(self):
        audio = [d for d in self.pci_by_class(0x04) if d["subclass"] in (1, 3)]
        usb_audio = self.usb_any(any(i["class"] == 0x01 for i in d["interfaces"]) for d in self._usb)
        self.set("audio.present", any_evidence([self.pci_any([bool(audio)]), usb_audio]))
        aliases = module_alias_patterns()

        def module_supports(devices, prefixes):
            if not devices:
                return False if self._pci_complete else None
            values = []
            for device in devices:
                if device.get("driver") and device["driver"].startswith(prefixes):
                    values.append(True)
            if aliases is None:
                values.append(None)
            else:
                for device in devices:
                    modalias = device.get("modalias")
                    if modalias:
                        values.append(any(fnmatchcase(modalias.lower(), pattern.lower())
                                          and module.startswith(prefixes)
                                          for pattern, module in aliases))
            return any_evidence(values, bool(devices))

        self.set("audio.sof", module_supports(audio, ("snd_sof", "sof-audio-")))
        self.set("audio.hda", module_supports(audio, ("snd_hda",)))
        self.hardware["audio"] = {
            "controllers": [{"pci_id": pci_id(d), "driver": d["driver"], "driver_bound": d["driver_bound"]}
                            for d in audio],
            "usb_audio": usb_audio,
        }

    def probe_camera(self):
        uvc = self.usb_any(i["class"] == 0x0E or i["driver"] == "uvcvideo"
                           for d in self._usb for i in d["interfaces"])
        ipu6 = self.pci_any(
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
        # Global power_supply names can contain peripheral MAC addresses.
        devices = self.entries("/sys/bus/acpi/devices", "power", "PNP0C0A:*")
        if devices is None:
            return
        batteries = []
        thresholds = []
        for device in devices:
            supplies = self.entries(device / "power_supply", "power")
            if not supplies:
                batteries.append(None)
                thresholds.append(None)
            for supply in supplies or []:
                if read_text(supply / "type") != "Battery":
                    batteries.append(None)
                    thresholds.append(None)
                    continue
                present = {0: False, 1: True}.get(read_int(supply / "present"))
                batteries.append(present)
                if present is not False:
                    thresholds.extend([exists(supply / "charge_control_start_threshold"),
                                       exists(supply / "charge_control_end_threshold")])
        battery = any_evidence(batteries)
        threshold = any_evidence(thresholds, battery is not None)
        self.set("power.battery", battery)
        self.set("power.charge-threshold", threshold)
        self.hardware["power"] = {"battery": battery, "charge_threshold": threshold}

    def probe_connectivity(self):
        devices = self.entries("/sys/bus/thunderbolt/devices", "connectivity")
        thunderbolt = bool(devices) if devices is not None else None
        generations = [read_int(device / "generation") for device in devices or []]
        self.set("connectivity.thunderbolt", thunderbolt)
        usb4 = any_evidence(g >= 4 if g is not None else None for g in generations)
        self.set("connectivity.usb4", usb4 if devices is not None else None)
        ports = self.entries("/sys/class/virtio-ports", "virtualization")
        port_names = [read_text(port / "name") for port in ports or []]
        spice = any_evidence((name == "com.redhat.spice.0" for name in port_names if name is not None),
                             ports is not None and None not in port_names)
        self.set("virtualization.spice", spice)
        self.hardware["connectivity"] = {
            "thunderbolt": thunderbolt, "usb4": self.cap["connectivity.usb4"],
            "spice_channel": spice,
        }

    def probe_peripherals(self):
        names = {"printers": set(), "scanners": set(), "smartcard_readers": set()}
        for device in self._usb:
            for interface in device["interfaces"]:
                key = {0x07: "printers", 0x06: "scanners", 0x0B: "smartcard_readers"}.get(interface["class"])
                if key and device.get("name"):
                    names[key].add(device["name"])
        joystick = self.hardware.get("input", {}).get("joystick")
        self.hardware["peripherals"] = {
            key: (sorted(value) if value else []) for key, value in names.items()
        }
        self.hardware["peripherals"]["joystick"] = joystick

    # -- assembly ----------------------------------------------------------
    def probe_all(self):
        probes = (
            self.enumerate_pci, self.enumerate_usb,
            self.probe_environment, self.probe_chassis, self.probe_vendor,
            self.probe_firmware, self.probe_cpu, self.probe_memory,
            self.probe_memory_modules, self.probe_gpu, self.probe_display, self.probe_storage,
            self.probe_filesystem, self.probe_network, self.probe_input,
            self.probe_biometrics, self.probe_sensors, self.probe_audio,
            self.probe_camera, self.probe_power, self.probe_connectivity,
            self.probe_peripherals,
        )
        for probe in probes:
            try:
                probe()
            except (OSError, ValueError, KeyError, TypeError, RuntimeError):  # Never include raw exception details.
                self.note("warning", probe.__name__.split("_", 1)[-1], "probe failed")
        return {"schema": SCHEMA, "hardware": self.hardware,
                "capabilities": self.cap, "diagnostics": self.diagnostics}


def validate(document):
    if not isinstance(document, dict) or set(document) != {"schema", "hardware", "capabilities", "diagnostics"}:
        raise ValueError("invalid detector document")
    if type(document["schema"]) is not int or document["schema"] != SCHEMA:
        raise ValueError("unexpected detector schema")
    caps = document["capabilities"]
    if not isinstance(caps, dict) or set(caps) != set(CAPABILITIES) or len(caps) != len(CAPABILITIES):
        raise ValueError("unexpected or incomplete capability catalog")
    for key, value in caps.items():
        if value is not None and not isinstance(value, bool):
            raise ValueError(f"capability {key!r} is not tri-state")
    hardware = document["hardware"]
    if not isinstance(hardware, dict) or any(
        not isinstance(section, str) or not isinstance(value, list if section == "graphics" else dict)
        for section, value in hardware.items()
    ):
        raise ValueError("invalid detector inventory")
    for section, field in (("memory", "modules"), ("storage", "devices"), ("display", "connectors"),
                           ("network", "wifi_controllers"), ("audio", "controllers"),
                           ("biometrics", "fingerprint_readers")):
        records = hardware.get(section, {}).get(field, [])
        if not isinstance(records, list) or not all(isinstance(record, dict) for record in records):
            raise ValueError(f"invalid {section} inventory")
    for reader in hardware.get("biometrics", {}).get("fingerprint_readers", []):
        if not isinstance(reader.get("usb_id"), str) or not re.fullmatch("[0-9a-f]{4}:[0-9a-f]{4}", reader["usb_id"]):
            raise ValueError("invalid fingerprint USB ID")
    for disk in hardware.get("storage", {}).get("devices", []):
        if not isinstance(disk.get("name"), str):
            raise ValueError("invalid storage device name")
    for gpu in hardware.get("graphics", []):
        if not isinstance(gpu, dict) or not isinstance(gpu.get("vendor"), str):
            raise ValueError("invalid graphics controller")
        identifier = gpu.get("pci_id")
        if identifier is not None and (not isinstance(identifier, str)
                                       or not re.fullmatch("[0-9a-f]{4}:[0-9a-f]{4}", identifier)
                                       or (gpu["vendor"] == "nvidia" and not identifier.startswith("10de:"))):
            raise ValueError("invalid graphics PCI ID")
    diagnostics = document["diagnostics"]
    if not isinstance(diagnostics, list):
        raise ValueError("invalid detector diagnostics")
    for diag in diagnostics:
        if (not isinstance(diag, dict) or set(diag) != {"severity", "subsystem", "message"}
                or diag["severity"] not in ("info", "warning", "error")
                or not all(isinstance(v, str) and v.strip() and v.isprintable() for v in diag.values())):
            raise ValueError("invalid detector diagnostic")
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

    def driver(device):
        return device.get("driver") or ("none" if device.get("driver_bound") is False else "unknown")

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
    kv("Container", env.get("container") or "unknown")
    kv("Chroot", yesno(env.get("chroot")))
    kv("Live environment", yesno(env.get("live")))

    section("FIRMWARE")
    fw = hw.get("firmware", {})
    kv("UEFI", yesno(fw.get("uefi")))
    kv("Secure Boot", yesno(fw.get("secure_boot")))
    kv("TPM 2.0", yesno(fw.get("tpm2")))

    section("CPU")
    cpu = hw.get("cpu", {})
    kv("Model", cpu.get("model") or "unknown")
    kv("Logical processors", cpu.get("logical_processors") or "unknown")
    kv("Scaling driver", cpu.get("scaling_driver") or "unknown")
    kv("Hybrid cores", yesno(cpu.get("hybrid")))
    kv("Virtualization (VT-x/AMD-V)", yesno(cap["cpu.virtualization"]))

    section("MEMORY")
    mem = hw.get("memory", {})
    kv("Total (MiB)", mem.get("total_mib") or "unknown")
    kv("Swap present", yesno(mem.get("swap_present")))
    kv("ZRAM active", yesno(mem.get("zram_active")))
    kv("ZSWAP active", yesno(mem.get("zswap_active")))

    section("GRAPHICS")
    for gpu in hw.get("graphics", []):
        kv(gpu.get("vendor", "gpu"), f"{gpu.get('name') or gpu.get('pci_id') or 'unknown'} (driver: {driver(gpu)})")
    if not hw.get("graphics"):
        kv("Devices", "none detected" if cap["gpu.present"] is False else "unknown")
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
        kv("  Wi-Fi device", f"{wifi.get('name') or wifi.get('pci_id') or 'unknown'} (driver: {driver(wifi)})")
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
    kv("Fingerprint reader", ", ".join(r["usb_id"] for r in readers) if readers else yesno(cap["biometrics.fingerprint"]))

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
