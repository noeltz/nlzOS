# nlzOS

Post-installation setup for a fresh, minimal openSUSE Tumbleweed or Slowroll
system.

**Goal:** one run turns a fresh minimal install into its author's complete,
consistently themed daily-driver desktop; this is a personal system published
as-is, with no support promise.

nlzOS prepares the system, reconciles repositories, installs missing profile
packages, runs configured shell scripts, installs user Flatpak apps, and
applies user dotfiles. It has no versions: `main` is always the current
installer.

The default desktop setup targets fresh minimal installations. Existing
systems need manual review and migration, not automatic cleanup; see
[Notes for existing setups](#notes-for-existing-setups).

Related repositories: [dotfiles](https://github.com/noeltz/dotfiles),
[nlzOS-packages](https://github.com/noeltz/nlzOS-packages), and
[nlzOS-cc](https://github.com/noeltz/nlzOS-cc).

## Quick start

From an interactive terminal on Tumbleweed or Slowroll, run as your normal
user:

```bash
curl -fO https://noeltz.github.io/nlzOS/i && bash i
```

The launcher downloads the current `main` archive as your normal user, then
uses `sudo` to run the installer.

> [!WARNING]
> This performs a real `zypper dup` and runs downloaded code as root. Use a
> disposable VM while testing, and prefer a checkout if you want to inspect
> the files first.

If you already have `main` checked out:

```bash
sudo ./install/install.sh
sudo ./install/install.sh --config /path/to/config.toml
```

> [!NOTE]
> Review Zypper's proposal before confirming: an upgrade can replace or
> remove packages. Verify unfamiliar signing-key fingerprints independently.

## What a run does

| Stage | What happens |
|---|---|
| System detection | Identifies Tumbleweed or Slowroll from `/etc/os-release` and its enabled official repositories; refuses a system whose official repositories belong to the other variant. Refuses unsafe targets (container, chroot, live media, read-only root) and opens a Snapper pre-installation snapshot when one is available. |
| Configuration | Validates the selected TOML, sudo caller's profile override (also with `--config`), script directory and existing configured repository aliases. |
| Repository refresh | Refreshes every enabled repository once. |
| Distribution upgrade | Runs `zypper dup --no-force-resolution`; exit status 102 is accepted. |
| Base packages | Installs missing `base` packages (including the hardware detection toolset) from official Tumbleweed or Slowroll OSS and Update repositories. |
| Reboot check | Asks Zypper whether a reboot is recommended. |
| Repositories | Rechecks existing aliases after the upgrade, then adds or updates configured repositories. |
| Hardware detection | Runs the standalone `install/hardware.py` detector and freezes a read-only hardware inventory and capability catalog, then evaluates the declarative profile rules. |
| Desktop preflight | Runs the bundled desktop script read-only before desktop packages, when applicable. |
| Profile packages | Installs missing packages for the manually selected profiles in one transaction (mandatory). |
| Hardware packages | Installs missing packages for the activated automatic hardware profiles, best effort with a per-profile fallback. |
| Shell scripts | Runs `.sh` files from `script_directory` as root in filename order; `02_hardware.sh` dispatches the hardware configuration modules. |
| User applications | Installs requested Flatpak apps for the sudo caller when desktop is active. |
| User dotfiles | Applies public chezmoi defaults for the sudo caller. |

A failure stops the run, shows a red `FAILED: stage` panel, and prints the
summary of stages reached. The bootstrap runs inside Rich and uses the same
failure panel as setup. Hardware configuration is best effort: an isolated
module failure is recorded as a warning and does not stop the run. The summary
reports confirmed work only; the reboot row reflects Zypper's checks and
hardware results, not changes made by arbitrary shell scripts. A matching
Snapper post-installation snapshot closes the pair on completion or failure
when a pre-snapshot was opened.

## Daily usage

Re-running is the normal update path. The installer skips satisfied work,
refreshes only changed repositories, and installs only missing packages. The
desktop script removes only the automatically installed GNOME Polkit agent;
no other unlisted repository or package is removed. Shell scripts run every
time and must be repeatable themselves.

### Custom configuration

Copy `config.toml`, edit it, and pass it explicitly:

```bash
sudo ./install/install.sh --config /path/to/config.toml
```

A relative `script_directory` resolves beside the selected TOML file, and
the directory must exist. Create `scripts/` next to a copied config if it
does not exist.

### Opt-in profiles

`development`, `gaming`, and `virtualization` are available but not active
by default. Activate one by adding its name to `default_profiles` in a copy
of `config.toml` and installing with `--config`, or pick it in the
`nlzOS Profiles` entry of `nlzOS-cc`.

- `development` adds `ShellCheck`; Git is already in `base`. Docker and Zed are not
  included.
- `gaming` requests `steam` from the official Tumbleweed or Slowroll Non-OSS
  repository, which must already be enabled. nlzOS does not add it or
  install Proton tools separately.
- `virtualization` is for the host and requests `libvirt`, its QEMU driver,
  and `virt-manager` without installer-managed services, networks, or
  groups.

### Profile override

The `nlzOS Profiles` entry in `nlzOS-cc` (the
[ControlCenter](https://github.com/noeltz/nlzOS-cc)) lists every profile
without hardware detection and writes the selected names to
`~/.config/nlzOS/config.toml` in the sudo caller's home:

```toml
default_profiles = ["base", "desktop", "cli"]
```

The installer merges only that key over whichever configuration it loads, the
bundled one or one named with `--config`: the selection is the caller's choice,
not part of the configuration. Automatic (hardware-detected) profiles are never
written there: they activate themselves.

The installer refuses an override that is not a regular file (symlinks
included), is not owned by the sudo caller, is group- or world-writable, sets
any key other than `default_profiles`, names an unknown or detected profile, or
omits `base`. `nlzOS-cc` applies the same rules before writing. A direct root shell
has no `SUDO_USER`, so it reads no override.

Applying a selection runs this same `install.sh`. Deselecting a profile does
not remove packages: after a successful run, the ControlCenter offers to
remove the packages that only the deselected profiles requested, through an
interactive `zypper remove`. Review its proposal before confirming.

### Base-only run

Use a custom config with `default_profiles = ["base"]`, remove the `kvm`
profile if it would match, and remove repository tables you do not want
added. This does not undo previously installed packages, enabled services,
or repositories.

### Custom config directory

`04_xdg_user_dirs.sh` initializes standard user folders for the non-root
sudo caller before chezmoi, even if chezmoi is already connected. It leaves
existing mappings alone. To use a custom config directory, pass it
explicitly as shown; sudo can strip it from the caller's environment.
Absolute paths only:

```bash
sudo NLZOS_XDG_CONFIG_HOME="$XDG_CONFIG_HOME" ./install/install.sh
```

## Configuration

### openSUSE variants

nlzOS supports openSUSE Tumbleweed and Slowroll. The first stage reads the
`ID` field from `/etc/os-release` (`opensuse-tumbleweed` or
`opensuse-slowroll`) and checks which variant's official OSS, Non-OSS, and
Update repositories are enabled. A system whose enabled official
repositories belong to the other variant is refused, because that indicates
an unfinished conversion. Complete the switch with
`opensuse-migration-tool` (or by running `zypper dup` against the target
repositories) before running nlzOS.

Detection requires an enabled official OSS or Update repository and refuses
recognized enabled official repositories without GPG checking. A literal
`$opensuse_variant` in an installed repository URL stops the run, even if
the repository is disabled. Detection never changes repositories.

### Package profiles

The default profiles are `base`, `cli`, and `desktop`. Every configuration
and override must select `base`, which cannot have hardware detection.
`base` owns the tools the installer and hooks need, including Git, chezmoi,
curl, unzip, fontconfig, zram-generator and xdg-user-dirs, plus the hardware
detection toolset (coreutils, pciutils, mokutil, util-linux, util-linux-systemd,
systemd, udev). Keeping these in
`config.toml` also keeps them out of ControlCenter's removal proposals.
Custom configurations must keep the tools their scripts need in `base`.

The `desktop` profile installs Niri, Noctalia, tuigreet, the KDE Polkit
authentication agent, and greetd with `greetd-branding-upstream` to ensure
the stock config on fresh installs. It explicitly includes
`xwayland-satellite` for X11 applications.

The combined profile transaction installs recommended packages, including
for packages from other active profiles. Zypper's global configuration and
the initial distribution upgrade are unchanged. Because `niri` recommends
`polkit-gnome`, the desktop script removes that agent when Zypper installed
it automatically, so it cannot conflict with the KDE Polkit agent; an
explicitly installed GNOME agent still requires manual review. Apart from
that automatically installed agent, the installer does not remove existing
packages or guarantee they stay absent after unrelated package-manager
operations.

The nlzOS theme packages are installed without applying a theme or changing
Qt environment variables. Review Zypper conflicts; the installer does not
force replacements.

### Automatic profiles

A profile with a `detection` table activates itself when the hardware matches;
it is never written to the profile override and cannot be selected by hand.
Matches are combined with `default_profiles`. Detection rules reference the
capability catalog produced by `install/hardware.py` and use three groups:

- `detection.all` — every listed capability must be proven present (`true`).
- `detection.any` — at least one listed capability must be `true`.
- `detection.none` — every listed capability must be proven absent (`false`).

All specified groups must pass. A capability that is unknown (`null`) satisfies
neither a positive nor a negative requirement, so uncertain hardware never
activates a profile.

```toml
[profiles.microcode-intel]
packages = ["ucode-intel"]
detection.all = ["environment.bare-metal", "cpu.intel"]

[profiles.kvm]
packages = ["qemu-guest-agent"]
detection.any = ["virtualization.kvm", "virtualization.qemu"]
```

The bundled automatic profiles cover CPU microcode, audio (PipeWire and Intel
SOF firmware), Bluetooth, WWAN, battery power management, NVMe and SMART
storage tools, firmware updates (fwupd), TPM 2.0 tools, fingerprint readers,
convertible sensors, brightness control, Thunderbolt/USB4, hybrid graphics,
and guest integration (KVM/QEMU, VirtualBox, VMware, Hyper-V, Xen, SPICE).
Hardware-specific packages live in these profiles rather than `desktop`, so
they install only when the matching hardware is present.

After the declared profile packages, the installer asks Zypper for native
hardware recommendations (`inr --no-recommends --dry-run`): matching
`kernel-firmware-*` packages are installed from official repositories, and
NVIDIA systems use the official openSUSE/NVIDIA repository plus native
recommendation metadata (no hardcoded GPU generation list; signed open KMP is
selected only when its supplements cover every visible NVIDIA GPU). Unsafe or
untrusted transactions stop the run; unavailable optional packages are
reported and skipped.

### Hardware detection

`install/hardware.py` is a standalone, read-only detector. It inventories the
machine (CPU, memory, graphics, storage, network, input, sensors, audio,
cameras, power, firmware, chassis, virtualization) and emits a normalized,
three-state capability catalog (`true`/`false`/`null`) plus observational
diagnostics. It never installs, configures, or changes the system, and it
collects no unique identifiers at source (serials, UUIDs, MAC/IP addresses,
SSIDs, and similar data are not read into memory). Failed probes stay unknown
(`null`) rather than becoming false.

Run it independently (root and the base detection toolset are required):

```bash
sudo ./install/hardware.py          # human-readable report
sudo ./install/hardware.py --json   # machine-readable document
```

The installer runs it once after the base packages are installed, validates the
document, and freezes it in a private temporary directory for the hardware
configuration modules. Exit codes: 0 success, 1 detection failure, 2 missing
root/tools or unsupported platform.

### Machine-readable configuration

`install/main.py --describe` prints the validated configuration as one JSON
document and exits, so tools do not have to parse `config.toml` themselves:

```bash
python3 -B install/main.py --describe
```

Trimmed example, with keys sorted:

```json
{
  "default_profiles": ["base", "desktop", "cli"],
  "profiles": {
    "base": {"automatic": false, "packages": ["jq"]},
    "kvm": {"automatic": true, "packages": ["qemu-guest-agent"]}
  },
  "schema": 2
}
```

The mode is read-only and unprivileged: it needs no root, no `SUDO_USER`,
no TTY, no Zypper, and no Rich, and uses only the Python standard library.
It validates the bundled `config.toml` or the file named with `--config`
through the same loader the installer uses, and it never reads the caller's
`~/.config/nlzOS/config.toml` profile override. Each profile carries an explicit
`automatic` boolean; the detection rules themselves stay internal to the
installer, so consumers only need to know which profiles are selectable and
which activate themselves. A missing, null, or non-boolean `automatic` is
rejected. Invalid or unreadable configuration prints `nlzOS: ...` on stderr and
exits 2, with nothing on stdout.

`nlzOS-cc` reads this document instead of re-implementing the configuration
schema, so the format is a cross-repo contract with nlzOS-cc and both
repositories are published together.

### Repositories

The bundled configuration adds the `nlzOS-packages` community OBS
repository for `adw-gtk3-theme` and `qtengine` and the official Brave
release repository for `brave-origin`, alongside Firefox. Vivaldi is not
configured as a repository: `02_vivaldi.sh` installs it from the official
RPM, and the package adds its own update repository, which nlzOS leaves
enabled.
Official repositories have preference at the standard Zypper priority
of 99; `nlzOS-packages` uses 120. Its URL ends in `$opensuse_variant`, which
resolves to `openSUSE_Tumbleweed` or `openSUSE_Slowroll` for the detected
variant.
Review signing-key prompts before trusting a key. Existing third-party
repositories and packages are not removed automatically. An existing
repository whose URL differs from the configured one is refused rather than
rewritten, so review it manually after converting a system.

To configure another signed source, add a table like this to a copy of
`config.toml`, replacing the example URL:

```toml
[[repositories]]
alias = "example"
url = "https://example.org/tumbleweed/"
name = "Example repository"
enabled = true
autorefresh = true
priority = 120
```

Only `alias` and `url` are required. Omitted properties are left alone on
existing repositories and use Zypper defaults on new ones. nlzOS will not
change the URL of an existing alias, disable GPG checks, or remove unlisted
repositories. After reconciliation it refreshes only enabled repositories
that changed. Previously enabled repositories can participate in the
initial `zypper dup` on later runs.

### Shell scripts

The installer runs Bash modules in filename order: `01_optimize.sh`,
`02_browser_theme.sh`, `02_hardware.sh`, `02_vivaldi.sh`, `03_desktop.sh`,
`04_xdg_user_dirs.sh`, `05_opencode.sh`, `07_vivaldi_mods.sh`, and
`08_nlzos_cc.sh`. `02_hardware.sh` dispatches the hardware configuration
modules in `scripts/hardware/` (memory, power, networking, audio, storage,
graphics, biometrics); that subdirectory is not scanned directly.

After package setup, nlzOS runs the `.sh` files directly inside
`script_directory` in filename order with Bash. Subdirectories are ignored.
Scripts run as root with the installer's working directory unchanged; use
only trusted scripts.

`INSTALLER_ACTIVE_PROFILES` contains the selected names separated by spaces
(for example, `base kvm`). Profile names cannot contain whitespace. Hardware
modules also receive `INSTALLER_HARDWARE_JSON` (the frozen hardware inventory)
and `INSTALLER_HARDWARE_RESULTS` (a JSONL file where they record structured
results for the installer summary).

Scripts run on every execution and must handle repeat runs themselves. A
nonzero exit stops the installer before the next script. The configured
directory must exist for both bundled and custom configurations; an empty
directory does nothing, and a missing directory stops the installer rather
than silently skipping system setup. Relative paths are resolved beside the
TOML file.

The bundled `05_opencode.sh` installs the OpenCode CLI for the non-root sudo
caller when the `cli` profile is active. It skips the download when the
installed version is current, runs the official installer without modifying
shell configuration, and links the binary into `~/.local/bin`.

The bundled `08_nlzos_cc.sh` installs nlzOS-cc for the non-root sudo caller on
every run: it downloads nlzOS-cc `main`, builds it with the host Go toolchain
when one exists (otherwise the current Go from go.dev, so the system gains no
package), and runs the project's `scripts/install-dev.sh`. That writes
`nlz` to `~/.local/bin` and replaces bundled plugins in `~/.config/nlz/plugins`
on every run. Put local plugins under different filenames.

### User applications

The `desktop` profile installs Flatpak. The `[flatpak]` app list defaults to
`com.github.tchx84.Flatseal`; an empty or absent list requests no apps. The
user-applications stage uses the invoking non-root sudo user's official
user-scoped Flathub remote and installs missing requested apps
interactively. It does not provision system remotes or apps, grant
permissions, or launch apps. It skips when desktop, requested apps, or a
valid non-root sudo user are missing. Remote or installation failures warn
in the final summary and allow dotfiles to continue; malformed
configuration and mandatory-stage failures remain fatal. Confirmed earlier
work is not rolled back.

### User dotfiles

After system setup, the installer applies dotfiles from the latest default
branch of the repository selected by `dotfiles_repo`:

```toml
dotfiles_repo = "https://github.com/noeltz/dotfiles.git"
```

Set your own URL in a custom config and use `--config` to select it. Omit
the key or leave it empty to disable the stage. An unreachable repository,
or one without recognizable chezmoi source entries and usable targets, is
skipped.

The default dotfiles source deploys all public CLI and desktop
configuration, including Noctalia's left bar and QtEngine template, even on
CLI-only runs. Package profiles still control which packages the installer
installs; deploying configuration does not install or activate desktop apps.
`DOTFILES_PROFILE=bootstrap` excludes opinionated personal files and hooks.

Only use a repository you trust: chezmoi templates and scripts can run as
your user. The installer fetches the latest default branch, not a local
sibling checkout, so installer and dotfiles changes must be released
together.

The stage runs as the user who invoked `sudo`. It skips if that user already
has a chezmoi source directory or if the installer runs directly as root.
Otherwise it overwrites the selected files without prompting. The checkout
and chezmoi state are temporary; the binary stays installed. To connect
later, run `chezmoi init https://github.com/noeltz/dotfiles.git` as your
regular user. That only connects; review `chezmoi diff`, then run
`chezmoi apply`. When it creates the chezmoi configuration, `chezmoi init`
asks whether to enable personal workflows and defaults to no.

Personal workflows require ordinary, non-bootstrap chezmoi use and explicit
opt-in: answer yes to that question, or run `chezmoi edit-config` and set
`personal = true` in the `[data]` table. Bootstrap excludes those files and
hooks even if the setting is present. Review `chezmoi diff` before running
`chezmoi apply`. Re-running the installer leaves an existing chezmoi
connection and configuration alone.

The desktop profile supplies DejaVu fonts. The shared dotfiles font hook
also makes Nerdwand Mono available to apps such as Noctalia and Kitty,
including during bootstrap when its prerequisites are present. Apps may
use a fallback if the font cannot be installed. Noctalia starts through the user's Niri autostart,
not a system-wide service; if chezmoi is skipped, review your own Niri
configuration for that autostart. See the
[dotfiles README](https://github.com/noeltz/dotfiles#noctalia-desktop-defaults)
for `bar.toml` and GUI override precedence.

For QEMU/KVM guests, enable 3D acceleration for the VM's Virtio video device
(and OpenGL on the display backend if required). Without it, Niri may start
without a usable output and leave the console black.

### Bootstrap packages

A short Bash prelude installs Python (3.11 or newer) and Rich when they are
missing, then hands off to the Rich installer. It requests the distribution's
default Python flavor through the `python3-base` and `python3-rich`
capabilities instead of pinning a version. This happens before Python can
validate the configuration. The prelude restricts installation and any
retry refresh to enabled, GPG-checked official OSS and Update repositories
for the detected variant.

After the distribution upgrade, Python installs the `base` profile before
adding configured repositories. Nothing imports arbitrary keys automatically
or forces conflict resolution. All missing bootstrap packages are installed
only from enabled, GPG-checked repositories at the standard Tumbleweed or
Slowroll OSS and Update URLs on `download.opensuse.org` or
`cdn.opensuse.org` for the detected variant. Custom repository URLs are not
recognized for this step.

## Desktop session

### Greeter preflight

With `desktop` active, a read-only preflight accepts only a missing greetd
config, the stock openSUSE config (`vt = 1`, `agreety --cmd /bin/sh`,
user `greeter`), or the exact current tuigreet config written by nlzOS.
Older tuigreet configurations require manual handling.

The preflight refuses custom or Dux configs, additional settings (including
an initial session), invalid TOML, symlinks, non-regular files, and the
legacy system-level DMS dependency at
`/etc/systemd/user/niri.service.wants/dms.service`. It does not remove that
dependency or migrate custom configs. The earliest refusal is after the
`install.sh` snapshot upgrade but before profile package installation;
bootstrap and repository reconciliation may already have made changes.

### Login and session

The desktop script repeats the guard before writing, checks for conflicting
display managers, and configures tuigreet to run as `greeter`. The default
login runs the packaged `niri-session` with Wayland and Niri session
metadata. Tuigreet remembers the last successful username and selected
session in `/var/cache/tuigreet`; an F3 session selection overrides the
default command on subsequent logins. The installer creates the cache for
`greeter` if missing and refuses an existing cache that is a symlink,
incorrectly owned, or not writable.

`niri-session` uses the normal user bus, imports the activation environment,
and manages `niri.service`; no extra `dbus-run-session` wrapper is needed.
The installer enables greetd for the next graphical boot without starting
it.

On a minimal fresh install it also attaches the packaged KDE Polkit agent to
Niri for future logins. An explicitly installed conflicting `polkit-gnome`
agent is rejected rather than removed; an agent that Zypper installed
automatically is removed. This is not an exhaustive check for every possible
conflicting daemon. The installer does not change the current session.

Custom greeter setups require manual migration. Keep a working recovery TTY
and back up `/etc/greetd/config.toml` before editing it. Reboot manually
rather than restarting greetd within Niri. If login fails, restore the
backup from the recovery TTY and reboot.

### Keyring unlocking

The desktop setup configures greetd's PAM stack for GNOME Keyring unlocking
by default, preserving the stock authentication controls and packaged
common PAM handling. It refuses unexpected local PAM configurations rather
than overwriting them.

The root-owned backup `/var/lib/nlzos/pam-greetd.original` contains `local`
or `vendor` on its first line, followed by the recognized original PAM
configuration. It is published before the local override is written. From a
recovery TTY, check that first line. For `local`, restore the original as
root with:

```bash
tail -n +2 /var/lib/nlzos/pam-greetd.original > /etc/pam.d/greetd
chmod 644 /etc/pam.d/greetd
```

For `vendor`, remove the installer-created `/etc/pam.d/greetd` override
instead. An originless or conflicting backup needs manual review and is
never overwritten. This does not undo package scriptlets or other earlier
installation work, and greetd is not restarted.

Unlocking requires a password login and matching login and keyring
passwords; passwordless login does not guarantee unlocking. The installer
does not create or reset keyrings, migrate wallets, or add
lock-on-screen-lock policy.

## Desktop apps and shell

### Applications

The default desktop includes Brave Origin, Vivaldi, and Firefox;
Dolphin, Ark, Gwenview, KWrite, Okular, PDF Arranger, Filelight,
Partition Manager, KFind, and Plasma System Monitor; Haruna, mpv,
Audacious, yt-dlp, MediaInfo, and pavucontrol-qt; KDE Connect, Print
Manager, Skanpage, and firewall-config. The dotfiles prefer Brave Origin
for web links and Haruna for video, retaining Firefox and mpv as
alternatives. KWrite and Okular remain the text and PDF defaults.

`02_vivaldi.sh` installs Vivaldi from the official signed RPM published
on vivaldi.com for x86_64 or aarch64. It reads the current stable version
from the download page, skips the download when the installed version is
current or newer, imports the published signing key, checks the RPM
signature, and installs with Zypper. The RPM's post-install script adds
Vivaldi's own update repository and signing key; nlzOS leaves that
repository enabled, so `zypper dup` keeps the browser current. Vivaldi is
not managed by policy; configure it in its own settings, which include
the built-in ad and tracker blocker.

Vivaldi does not support the Chromium `BrowserThemeColor` policy, so its
palette sync runs as a UI mod instead. `07_vivaldi_mods.sh` installs
`/usr/local/lib/nlzos/vivaldi-inject.sh`, which copies the dotfiles-managed
mod into Vivaldi's resources and patches `window.html`, and a systemd path
unit that re-applies the injection after Vivaldi updates or chezmoi
changes. The injector runs as root and trusts the user's staged JavaScript.
The installer also seeds the two settings the mod needs as root while Vivaldi is not
running: the `vivaldi-css-mods` experiment in `Local State` and the
`vivaldi.appearance.css_ui_mods_directory` preference in every profile, so
first start works without the manual experiments toggle and folder picker
(seeded profiles verified on Vivaldi 8.3.1). It additionally presets a
search-only Start Page: widgets, navigation shortcuts and add buttons off
(values written only when absent), with the speed dial grid hidden by the
dotfiles CSS mod. The Google default search engine is set once by the
injected mod on first start because search-engine GUIDs are per profile.
Seeding and injection are skipped when no non-root sudo caller exists or
Vivaldi is running. The palette mechanics are documented in the dotfiles
README.

`02_browser_theme.sh` creates a `color.json` policy file for each installed
Chromium-family browser and gives it to the desktop user, so the dotfiles can
rewrite it from the Noctalia palette without elevation. Chromium, Chrome, and
Brave apply it; Vivaldi ignores the policy and is covered by the mod above.
The script also writes Brave's `brave-privacy.json` policy file itself,
root-owned, so a dotfiles hook only asks running browsers to reload that
policy. For Brave Origin, it installs a local signed extension that replaces
the stock new-tab page with a minimal search page. The root-owned
`nlzos-newtab.json` forces installation; the user-writable
`nlzos-newtab-color.json` carries only the Noctalia surface color. Publish
installer and dotfiles changes together.

KDE Connect pairing and plugins are manual. Its package can enable its
firewall service in the default and home zones and persist runtime firewall
settings; nlzOS adds no other rules or zone reassignment. Printing and
scanning use package service defaults and require device configuration.

### Themes and multimedia

QtEngine and the Noctalia palette remain selected. qt6ct, Kvantum, Papirus,
and nwg-look are installed as inactive alternatives, not applied
automatically. The desktop includes PipeWire, WirePlumber, PulseAudio
compatibility and available multimedia codecs. No extra codec repository or
vendor migration is added; existing enabled sources still participate in
Zypper resolution, and codec coverage is not guaranteed. KWrite's editor
color scheme is separate from its window theme and can be selected in
KWrite. The installer does not synchronize application or greeter
appearance with Noctalia.

### Base and CLI

The `base` profile installs Micro. The `cli` profile installs Zsh, Sheldon,
Starship, and daily CLI tools. Chezmoi supplies all user CLI defaults, sets
Micro as `EDITOR` if unset, and does not change the account login shell. Run
`nlzos-zsh-setup` to build the optional Sheldon bundle.

The bootstrap **Super+T** binding launches Alacritty. The desktop profile
includes DejaVu fonts so a minimal installation has a system monospace font.
nlzOS also ships Kitty as an alternative terminal and does not overwrite
unmanaged Niri `custom/` fragments.

If chezmoi is skipped, no dotfiles defaults are applied. Standard user-folder
initialization still runs independently.

## System tuning

The bundled `scripts/01_optimize.sh` runs on every default installation. It
configures a visible two-second boot menu and disables Plymouth on supported
installations (systemd-boot, GRUB2-BLS, and classic GRUB2). It masks PackageKit
when present and idle, sets Zypper's download concurrency to 10 for future
operations, and configures Snapper root retention (10 ordinary, 4 important,
30-minute minimum age). It does not delete snapshots or change vendor or
recommendation policy. ZRAM and lid handling are handled by the hardware
modules (see Hardware configuration).

## Hardware configuration

`02_hardware.sh` dispatches the modules in `scripts/hardware/` after package
setup. Each module is driven by the activated hardware profiles and the frozen
hardware inventory, is best effort, and records a structured result for the
summary. An isolated module failure is a warning, not a fatal error.

- Memory: configures ZRAM (half of RAM, capped at 8 GiB, zstd, priority 100)
  for the next boot unless zswap or an unmanaged zram configuration is already
  in use; disk swap is left intact.
- Power: on hardware with a physical lid switch, sets logind to ignore the lid
  for suspend (Noctalia locks on close), even when docked. With a battery,
  enables `upower.service` and `power-profiles-daemon.service`.
- Networking: enables `bluetooth.service` and, when a cellular modem is present,
  `ModemManager.service`. Existing radio state is preserved — no forced rfkill
  unblock, power-on, or cellular connection setup.
- Audio: enables the PipeWire sockets and WirePlumber for all users so audio
  starts with the first login.
- Storage: enables `fstrim.timer` for periodic TRIM when discard is supported.
- Graphics: Intel and AMD use the native kernel + Mesa stack. For NVIDIA
  (Turing and newer), provisions the official NVIDIA repository and installs the
  signed open kernel-module driver (Secure Boot works without MOK enrollment).
  Native Zypper recommendations select the compatible signed open driver for
  all visible NVIDIA GPUs; unsupported GPUs or unreliable evidence leave the
  native stack unchanged. This NVIDIA automation is not yet verified on NVIDIA
  hardware.
- Biometrics: with a reported fingerprint reader, installs fprintd and verifies
  the reader through fprintd D-Bus; if supported, wires `pam_fprintd.so` as
  `sufficient` (password always falls back) into per-service PAM overrides for
  `sudo`, `sudo-i`, and `polkit-1`, with a real-TTY gate for sudo. It refuses
  unexpected local PAM state and keeps ownership/mode checks and recovery
  backups. It never edits common-auth or the greetd stack: Noctalia drives
  unlock natively, and the greeter stays password-only so the login keyring
  auto-unlocks. Enrollment (`fprintd-enroll`) is a manual per-user step.
- Virtualization: enables guest integration service units shipped by the
  hypervisor packages when present; optional SPICE integration activates only
  when a SPICE channel is exposed.
- Storage: enables `fstrim.timer` only when the root mounted filesystem and its
  complete block stack report end-to-end discard support.
- Brightness and convertibles: installs `brightnessctl` when a backlight is
  present and `iio-sensor-proxy` for accelerometers; Niri rotation/tablet-mode
  handling remains a separate, documented limitation.

The hardware packages (bluez, PipeWire, power management, etc.) are installed by
the automatic hardware profiles, not `desktop`. Missing packages skip the
affected module with a warning; verification problems are reported as warnings.
Detector diagnostics and structured module results are shown in the installer
summary; reboot and new-login requirements are reported separately. Snapper
post-snapshots are attempted on completion, controlled failure and interruption
when a pre-snapshot was opened.

## Troubleshooting and recovery

### Undo system tuning

Remove the nlzOS drop-ins in `/etc/systemd/zram-generator.conf.d/` and
`/etc/zypp/zypp.conf.d/`, and unmask `packagekit.service` if it was masked
by nlzOS.

For systemd-boot or GRUB2-BLS, remove
`/etc/kernel/cmdline.d/90-nlzos-plymouth.conf`, run
`sudo sdbootutil update-all-entries`, and restore your old timeout with
`sudo sdbootutil set-timeout SECONDS`. For classic GRUB, remove the marked
nlzOS block from `/etc/default/grub` and run
`sudo grub2-mkconfig -o /boot/grub2/grub.cfg`.

Original classic GRUB and Snapper settings are available in the
corresponding `.before-nlzos` backups; restore only the changed settings if
you have made other edits since.

### Validate manually

Login and keyring unlock, screen casting, hardware shortcuts, KDE Connect
pairing and firewall behavior, and Flatpak installation require end-to-end
validation on a suitable system; they are not established by static checks.

## Notes for existing setups

On an existing Dux installation, stop DMS and remove its startup wiring
(such as a Niri or systemd autostart entry) before applying the new Niri
configuration. Chezmoi does not disable services or delete existing Dux
files or state; those are left for manual cleanup.

Custom greeter configurations need manual migration rather than automatic
rewriting. Back up `/etc/greetd/config.toml` and keep a recovery TTY
available; see [Desktop session](#desktop-session).