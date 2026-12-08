# nlzOS V2

nlzOS is a post-installation tool for a minimal openSUSE Tumbleweed system.
nlzOS prepares the system, reconciles repositories, installs missing profile
packages, and runs configured shell scripts. The current release is on `main`.
The desktop defaults target fresh minimal installations; existing systems need
manual review and migration, not an automatic cleanup or migration.

## Install

From an interactive terminal on Tumbleweed, run as your normal user:

```bash
curl -fO https://noeltz.github.io/nlzOS/i && bash i
```

The launcher downloads the current `main` archive as your normal user, then
uses `sudo` to run the installer. This performs a real `zypper dup` and runs
downloaded code as root. To inspect the files first, use a checkout instead.

If you already have `main` checked out:

```bash
sudo ./install/install.sh
sudo ./install/install.sh --config /path/to/config.toml
```

Review Zypper's proposal before confirming: an upgrade can replace or remove
packages. Verify unfamiliar signing-key fingerprints independently.

### System tuning

The installer runs Bash modules in filename order: `01_optimize.sh`,
`03_desktop.sh`, `04_xdg_user_dirs.sh`, and `05_opencode.sh`.
`04_xdg_user_dirs.sh` initializes standard user folders for the non-root sudo
caller before chezmoi, even if chezmoi is already connected. It leaves
existing mappings alone.
For a custom config directory, pass it explicitly as
`sudo NLZOS_XDG_CONFIG_HOME="$XDG_CONFIG_HOME" ./install/install.sh` (absolute paths
only), since sudo can strip it from the caller's environment.

The installer runs `scripts/01_optimize.sh` on every default installation. It
configures a visible two-second boot menu and disables Plymouth on supported
installations (systemd-boot, GRUB2-BLS, and classic GRUB2). It configures zram
for the next boot unless zswap or custom zram is already in use, and leaves
disk swap intact. It masks PackageKit when present and idle, sets Zypper's
download concurrency to 10 for future operations, and configures Snapper root
retention (10 ordinary, 4 important, 30-minute minimum age). It does not
delete snapshots or change vendor or recommendation policy.

To undo tuning, remove the nlzOS drop-ins in
`/etc/systemd/zram-generator.conf.d/` and `/etc/zypp/zypp.conf.d/`, and unmask
`packagekit.service` if it was masked by nlzOS. For systemd-boot or GRUB2-BLS,
remove `/etc/kernel/cmdline.d/90-nlzos-plymouth.conf`, run
`sudo sdbootutil update-all-entries`, and restore your old timeout with
`sudo sdbootutil set-timeout SECONDS`. For classic GRUB, remove the marked
nlzOS block from `/etc/default/grub` and run
`sudo grub2-mkconfig -o /boot/grub2/grub.cfg`. Original classic GRUB and
Snapper settings are available in the corresponding `.before-nlzos` backups;
restore only the changed settings if you have made other edits since.

### User dotfiles

After system setup, the installer applies dotfiles from the latest default
branch of the repository selected by `dotfiles_repo` in `config.toml`:

```toml
dotfiles_repo = "https://github.com/noeltz/dotfiles.git"
```

Set your own URL in a custom config and use `--config` to select it. Omit
the key or leave it empty to disable the stage. An unreachable repository or
one without recognizable chezmoi source entries and usable targets is skipped.
The default dotfiles source deploys all public CLI and desktop configuration,
including Noctalia's left bar and QtEngine template, even on CLI-only runs.
Package profiles still control which packages the installer installs; deploying
configuration does not install or activate desktop apps. The old `NLZOS_CLI`,
`NLZOS_DESKTOP`, and `NLZOS_DESKTOP_SHELL` selectors are no longer passed;
`NLZOS_DOTFILES_PROFILE=bootstrap` excludes private targets. Only use a
repository you trust: chezmoi templates and scripts can run as your user.

The installer fetches the latest default branch, not a local sibling checkout.
Installer and dotfiles changes must therefore be released together; changes in
one local checkout alone do not update what the installer fetches.

The installer runs this stage as the user who invoked `sudo`.
It skips this step if that user already has a chezmoi source directory or if
the installer is run directly as root. Otherwise it overwrites the selected
files without prompting. The checkout and chezmoi state are temporary; the
binary stays installed. To connect later, run
`chezmoi init https://github.com/noeltz/dotfiles.git` as your regular user.
Private `nlzos-personal` targets require ordinary, non-bootstrap chezmoi use
and explicit opt-in: run `chezmoi edit-config` and set `nlzosPersonal = true`
in the `[data]` table. Bootstrap excludes those targets even if the setting
is present. Review `chezmoi diff` before running `chezmoi apply`.

The desktop profile supplies DejaVu fonts. Bootstrap does not install Nerdwand
Mono; dotfiles that request it may use a fallback unless it is installed separately.
Applicable font-settings hooks only run where their prerequisites are met.
Noctalia starts through the user's Niri autostart, not a system-wide service.
If chezmoi is skipped, review your own Niri configuration for that autostart.
On an existing Dux installation, stop DMS and remove its startup wiring before
applying the new Niri configuration. The retired DMS targets are no longer
deployed; existing files and state are left for manual cleanup. See the
[dotfiles README](https://github.com/noeltz/dotfiles#noctalia-desktop-defaults)
for `bar.toml` and GUI override precedence.

For QEMU/KVM guests, enable 3D acceleration for the VM's Virtio video
device (and OpenGL on the display backend if required). Without it, Niri may
start without a usable output and leave the console black.

The summary reports confirmed work only; the bootstrap runs inside Rich and
uses the same failure panel as setup. The reboot row reflects Zypper's checks,
not changes made by arbitrary shell scripts.

### Bootstrap packages

A short Bash prelude installs Python and Rich when they are missing, then hands
off to the Rich installer. The prelude uses the machine's enabled repositories
and existing signature settings. The Python bootstrap then installs the
remaining runtime and dotfiles/module dependencies. Nothing imports arbitrary
keys automatically or forces conflict resolution. All missing bootstrap
packages are installed only from enabled, GPG-checked repositories at the
standard Tumbleweed OSS and Update URLs on `download.opensuse.org`. Custom
repository URLs are not recognized for this step.

## Additional repositories

The bundled configuration adds the `nlzOS-packages` community OBS repository for
`adw-gtk3-theme` and `qtengine`. Official repositories have preference at the
standard Zypper priority of 99; `nlzOS-packages` uses 120. Review signing-key
prompts before trusting a key. It also adds the official Brave release repository
for `brave-origin`, alongside Firefox. Existing third-party repositories and
packages are not removed automatically.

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
existing repositories and use Zypper defaults on new ones. nlzOS will not change
the URL of an existing alias, disable GPG checks, or remove unlisted repositories.
After reconciliation it refreshes only enabled repositories that changed.

Previously enabled repositories can participate in the initial `zypper dup`
on later runs.

## Package profiles

The default profiles are `base` (`jq`, `micro-editor`, `ripgrep`, and `rsync`),
`cli` (below), and `desktop` (see `config.toml` for the full list). Desktop
installs Niri, Noctalia, tuigreet, the KDE Polkit authentication agent, and
greetd with `greetd-branding-upstream` to ensure the stock config on fresh
installs. It explicitly includes `xwayland-satellite` for X11 applications.
When `desktop` is active, the combined profile package transaction uses
`--no-recommends`, including for packages from other active profiles. CLI-only
transactions, Zypper's global configuration, and the initial distribution
upgrade are unchanged. This does not remove existing packages or guarantee they
will remain absent after unrelated package-manager operations.
The nlzOS theme packages are installed without applying a theme or changing
Qt environment variables. Review Zypper conflicts; the installer does not
force replacements.

### Desktop session

With `desktop` active, a read-only preflight accepts only a missing greetd
config, the stock Tumbleweed config (`vt = 1`, `agreety --cmd /bin/sh`, user
`greeter`), or the exact current tuigreet config written by nlzOS. Older
tuigreet configurations require manual handling.
It refuses custom or Dux configs, additional settings (including an initial session),
invalid TOML, symlinks, non-regular files, and the legacy system-level DMS
dependency at `/etc/systemd/user/niri.service.wants/dms.service`. It does not
remove that dependency or migrate custom configs. The earliest refusal is after
the `install.sh` snapshot upgrade, but before profile package installation;
bootstrap and repository reconciliation may already have made changes.

The desktop script repeats the guard before writing, checks for conflicting
display managers, and configures tuigreet to run as `greeter`. The default
login runs the packaged `niri-session` with Wayland and Niri session metadata.
Tuigreet remembers the last successful username and selected session in
`/var/cache/tuigreet`; an F3 session selection overrides the default command on
subsequent logins. The installer creates the cache for `greeter` if missing and
refuses an existing cache that is a symlink, incorrectly owned, or not writable.
`niri-session` uses the normal user bus, imports the activation environment,
and manages `niri.service`; no extra `dbus-run-session` wrapper is needed.
The installer enables greetd for the next graphical boot without starting it.
On a minimal fresh install it also attaches the packaged KDE Polkit agent to
Niri for future logins. An installed conflicting `polkit-gnome` agent is
rejected rather than removed or retained as the chosen agent. This is not an
exhaustive check for every possible conflicting daemon. The installer does not
change the current session.

Custom greeter setups require manual migration. Keep a working recovery TTY
and back up `/etc/greetd/config.toml` before editing it. Reboot manually rather
than restarting greetd within Niri. If login fails, restore the backup from
the recovery TTY and reboot.

The desktop setup configures greetd's PAM stack for GNOME Keyring unlocking
by default, preserving the stock authentication controls and packaged common
PAM handling. It refuses unexpected local PAM configurations rather than
overwriting them. The root-owned backup `/var/lib/nlzos/pam-greetd.original`
contains `local` or `vendor` on its first line, followed by the recognized
original PAM configuration. It is published before the local override is written.
From a recovery TTY, check that first line. For `local`, restore the original
as root with `tail -n +2 /var/lib/nlzos/pam-greetd.original > /etc/pam.d/greetd`
and `chmod 644 /etc/pam.d/greetd`. For `vendor`, remove the installer-created
`/etc/pam.d/greetd` override instead. An originless or conflicting backup needs
manual review and is never overwritten. This does not undo package
scriptlets or other earlier installation work, and greetd is not restarted.

Unlocking requires a password login and matching login and keyring passwords;
passwordless login does not guarantee unlocking. The installer does not create
or reset keyrings, migrate wallets, or add lock-on-screen-lock policy.

The bootstrap **Super+T** binding launches Alacritty. The desktop profile includes
DejaVu fonts so a minimal installation has a system monospace font. nlzOS
also ships Kitty as an alternative terminal and does not overwrite unmanaged
Niri `custom/` fragments.

For a base-only run, use a custom config with `default_profiles = ["base"]`
and remove the `kvm` profile if it would otherwise match. Remove any repository
tables you don't want added. This does not undo previously installed packages,
enabled services, or repositories.

The opt-in `development` profile requests `git` and `ShellCheck`.
To enable it, copy `config.toml`, add `"development"` to `default_profiles`,
and run the installer with `--config` pointing to the copy. Create the `scripts`
directory next to the copied config if it does not exist. Docker and Zed are
not included.

The opt-in `gaming` profile requests `steam` from the official Tumbleweed
Non-OSS repository. It must already be enabled; nlzOS does not add it or
install Proton tools separately. The opt-in `virtualization` profile is for
the **host**: it requests libvirt, its QEMU driver, and virt-manager without
installer-managed service, network, or group changes. Add the desired profile
name to `default_profiles` in a custom config to activate it.

## Desktop apps and CLI

The default desktop includes Brave Origin and Firefox; Dolphin, Ark, Gwenview,
KWrite, Okular, PDF Arranger, Filelight, Partition Manager, KFind, and Plasma
System Monitor; Haruna, mpv, Audacious, yt-dlp, MediaInfo, and pavucontrol-qt;
KDE Connect, Print Manager, Skanpage, and firewall-config. The dotfiles prefer
Brave Origin for web links and Haruna for video, retaining Firefox and mpv as
alternatives. KWrite and Okular remain the text and PDF defaults.
KDE Connect pairing and plugins are manual. Its package can enable its firewall
service in the default and home zones and persist runtime firewall settings;
nlzOS adds no other rules or zone reassignment. Printing and scanning use
package service defaults and require device configuration.

QtEngine and the Noctalia palette remain selected. qt6ct, Kvantum, Papirus,
and nwg-look are installed as inactive alternatives, not applied automatically.
The desktop includes PipeWire, WirePlumber, PulseAudio compatibility and
available multimedia codecs. No extra codec repository or vendor migration is
added; existing enabled sources still participate in Zypper resolution, and
codec coverage is not guaranteed.
KWrite's editor color scheme is separate from its window theme and can be
selected in KWrite. The installer does not synchronize application or greeter
appearance with Noctalia.

The `base` profile installs Micro. The `cli` profile installs Zsh, Sheldon,
Starship, and daily CLI tools. Chezmoi supplies all user CLI defaults, sets
Micro as `EDITOR` if unset, and does not change the account login shell.
Run `nlzos-zsh-setup` to build the optional Sheldon bundle.

If chezmoi is skipped, no dotfiles defaults are applied. Standard user-folder
initialization still runs independently.

### User applications

The desktop profile installs Flatpak. The `[flatpak]` app list defaults to
`com.github.tchx84.Flatseal`; an empty or absent list requests no apps. The
user-applications stage uses the invoking non-root sudo user's official
user-scoped Flathub remote and installs missing requested apps interactively.
It does not provision system remotes or apps, grant permissions, or launch apps.
It skips when desktop, requested apps, or a valid non-root sudo user are
missing. Remote or installation failures warn in the final summary and allow
dotfiles to continue; malformed configuration and mandatory-stage failures
remain fatal. Confirmed earlier work is not rolled back.

Login and keyring unlock, screen casting, hardware shortcuts, KDE Connect
pairing and firewall behavior, and Flatpak installation require end-to-end
validation on a suitable system; they are not established by static checks.

## Automatic profiles

Add `detection` to any profile to activate it when the hardware matches. The
supported identifiers are `virtualbox`, `vmware`, `kvm`, `hyperv`, `laptop`, and
`fingerprint`. Matches are combined with `default_profiles`.

```toml
[profiles.virtual-machine]
detection = "kvm"
packages = []
```

Profiles may have empty package lists. Plain QEMU is not treated as KVM.
Laptop detection uses SMBIOS chassis type. Fingerprint detection is independent:
set the top-level
`fingerprint_usb_ids` list to known USB IDs in `vendor:product` hexadecimal
format. A match indicates presence, not driver support. Unlisted and non-USB
readers do not activate the profile. The bundled `kvm` profile installs
`qemu-guest-agent` in KVM guests; the host must expose the guest-agent channel
for it to be useful. No laptop or fingerprint packages are selected by default.

## Shell scripts

After package setup, nlzOS runs the `.sh` files directly inside `script_directory`
in filename order with Bash. Subdirectories are ignored. Scripts run as root
with the installer's working directory unchanged; use only trusted scripts.
`INSTALLER_ACTIVE_PROFILES` contains the selected names separated by spaces
(for example, `base kvm`). Profile names cannot contain whitespace.

The bundled `05_opencode.sh` installs the OpenCode CLI for the non-root sudo
caller when the `cli` profile is active. It skips the download when the
installed version is current, runs the official installer without modifying
shell configuration, and links the binary into `~/.local/bin`.

Scripts run on every execution and must handle repeat runs themselves. A
nonzero exit stops the installer before the next script. The configured
directory must exist for both bundled and custom configurations; an empty
directory does nothing. Missing directories stop the installer rather than
silently skipping system setup. Relative paths are resolved beside the TOML file.
