# nlzOS V2

nlzOS is a post-installation tool for a minimal openSUSE Tumbleweed system.
nlzOS prepares the system, reconciles repositories, installs missing profile
packages, and runs configured shell scripts. V2 is the current release on
`main`. Version 1 is preserved on the `legacy` branch.

## Run and validate

From an interactive terminal on Tumbleweed, run as your normal user:

```bash
curl -fO https://noeltz.github.io/nlzOS/i && bash i
```

The launcher downloads the current `main` archive as your normal user, then
uses `sudo` to run the installer. This performs a real `zypper dup` and runs
downloaded code as root. To inspect the files first, use a checkout instead.

If you already have `main` checked out:

```bash
./install/install.sh       # As a regular user: expect an error before Zypper runs.
sudo ./install/install.sh  # As root: refresh and perform a real snapshot upgrade.
sudo ./install/install.sh --config /path/to/config.toml
```

Review Zypper's proposal before confirming: an upgrade can replace or remove
packages. Verify unfamiliar signing-key fingerprints independently.

### System tuning

The installer runs Bash modules in filename order: `01_optimize.sh`,
`03_desktop.sh`, and `04_xdg_user_dirs.sh`. The last module
initializes standard user folders for the non-root sudo caller before chezmoi,
even if chezmoi is already connected. It leaves existing mappings alone.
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

After reboot, check `systemd-analyze time`, `cat /proc/swaps`, and
`sudo snapper -c root get-config`. To undo, remove the nlzOS drop-ins in
`/etc/systemd/zram-generator.conf.d/` and `/etc/zypp/zypp.conf.d/`, and unmask
`packagekit.service` if it was masked by nlzOS. For systemd-boot or GRUB2-BLS,
remove `/etc/kernel/cmdline.d/90-nlzos-plymouth.conf`, run
`sudo sdbootutil update-all-entries`, and restore your old timeout with
`sudo sdbootutil set-timeout SECONDS`. For classic GRUB, remove the marked
nlzOS block from `/etc/default/grub` and run
`sudo grub2-mkconfig -o /boot/grub2/grub.cfg`. Original classic GRUB and
Snapper settings are available in the corresponding `.before-nlzos` backups;
restore only the changed settings if you have made other edits since.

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
configuration does not install or activate desktop apps. The installer retains
`NLZOS_CLI`, `NLZOS_DESKTOP`, and `NLZOS_DESKTOP_SHELL` for older or custom
dotfiles sources. The current default source ignores those selectors and uses
`NLZOS_DOTFILES_PROFILE=bootstrap` to exclude private targets. Only use a
repository you trust: chezmoi templates and scripts can run as your user.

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

On Linux, applicable dotfiles hooks install Nerdwand Mono in the user's font
directory and set per-user toolkit font defaults where prerequisites are met.
Noctalia starts through the user's Niri autostart, not a system-wide service.
If chezmoi is skipped, review your own Niri configuration for that autostart.
On an existing Dux installation, stop DMS and remove its startup wiring before
applying the new Niri configuration. The retired DMS targets are no longer
deployed; existing files and state are left for manual cleanup. See the
[dotfiles README](https://github.com/noeltz/dotfiles#noctalia-desktop-defaults)
for `bar.toml` and GUI override precedence.

For QEMU/KVM validation, enable 3D acceleration for the VM's Virtio video
device (and OpenGL on the display backend if required). Without it, Niri may
start without a usable output and leave the console black.

On a minimal Tumbleweed VM, run the bundled configuration and look for
`Installation complete` with `base`, `desktop`, and `cli` active, plus `kvm` on a
detected KVM guest. Verify the new packages on KVM with
`rpm -q dolphin qemu-guest-agent`. Before reboot, check that
`systemctl is-enabled greetd.service` reports `enabled` and `systemctl get-default`
reports `graphical.target`. On a fresh install greetd should not yet be active.
Reboot manually, select **Niri** via **F3** in tuigreet, then log out and
test the default login path as well. With the Noctalia dotfiles applied,
check that the shell appears and `pgrep -x noctalia` reports one process.
Run the session checks below from inside Niri. Press **Super+T** to verify Alacritty
opens. From Alacritty, run `dolphin "$HOME"` and confirm your home folder opens.

From Alacritty in the Niri session, verify that the Settings portal responds:

```bash
busctl --user --timeout=10s call \
  org.freedesktop.portal.Desktop /org/freedesktop/portal/desktop \
  org.freedesktop.portal.Settings ReadOne ss \
  org.freedesktop.appearance color-scheme
```

A reply such as `v u 0` confirms the portal is reachable; `0` means no color
preference is set.

From Alacritty inside Niri, run `printenv XDG_SESSION_TYPE WAYLAND_DISPLAY`;
expect `wayland` and a Wayland socket name. A text console can report `tty`.

For a failure check, use a custom config with a script that exits
nonzero, followed by one that prints a message. Expect `Run stopped: Script
execution`, no output from the later script, and a nonzero installer exit.
The summary reports confirmed work only; bootstrap failures are reported by
Bash before Rich is available. The reboot row reflects Zypper's checks, not
changes made by arbitrary shell scripts.

The bootstrap uses the machine's enabled repositories and existing signature
settings. It does not import arbitrary keys automatically or force conflict
resolution. For missing `python313-base` and
`python313-rich`, it uses only enabled, GPG-checked repositories at the standard
Tumbleweed OSS and Update URLs on `download.opensuse.org`. Custom repository
URLs are not recognized for runtime installation.

## Additional repositories

The bundled configuration adds the `nlzOS-packages` community OBS repository for
`adw-gtk3-theme` and `qtengine`. Official repositories have preference at the
standard Zypper priority of 99; `nlzOS-packages` uses 120. Review signing-key
prompts before trusting a key. Existing Dux and AvengeMedia repositories and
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

On a disposable VM, run with `--config` and verify the repository is added and
refreshed. Rerun to confirm no repository changes, then change `priority` and
verify a single update. Change the configured URL for the same alias and verify
nlzOS reports a conflict without changing the source. Remember that previously
enabled repositories can participate in the initial `zypper dup` on later runs.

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
Qt environment variables. Verify them with `rpm -q adw-gtk3-theme qtengine`.
Review Zypper conflicts; the installer does not force replacements.

With `desktop` active, a read-only preflight accepts only a missing greetd
config, the stock Tumbleweed config (`vt = 1`, `agreety --cmd /bin/sh`, user
`greeter`), or the exact current or previous tuigreet config written by nlzOS. It refuses
custom or Dux configs, additional settings (including an initial session),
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
On a minimal fresh install without the GNOME Polkit agent, it also attaches the
packaged KDE agent to Niri for future logins. If `polkit-gnome` is already
installed, nlzOS retains it and skips enabling the KDE agent; switching agents
requires a deliberate manual migration. It does not change the current session.

#### Switch an existing Noctalia Greeter manually

Installer reruns do not convert a custom greeter configuration. With a
working recovery TTY, install `tuigreet` using `sudo zypper install tuigreet`.
Keep `noctalia-greeter` installed until you have tested the replacement. Back
up `/etc/greetd/config.toml` to a separate file with `sudo cp -a`, then use
`sudoedit /etc/greetd/config.toml` to replace only the `[default_session]`
command:

```toml
command = "/usr/bin/tuigreet --time --remember --remember-session --cmd /usr/bin/niri-session --env XDG_SESSION_TYPE=wayland --env XDG_CURRENT_DESKTOP=niri --env XDG_SESSION_DESKTOP=niri"
```

Reboot manually rather than restarting greetd from within Niri. Test
**F3 → Niri**, logout, and login with the default command. From a terminal
inside each graphical session, check:

```sh
systemctl --user is-active niri.service graphical-session.target
busctl --user list
loginctl show-session "$XDG_SESSION_ID" -p Type -p Desktop -p State
printf '%s\n' "$XDG_SESSION_TYPE" "$XDG_CURRENT_DESKTOP" "$WAYLAND_DISPLAY"
pgrep -ax noctalia
```

Expect active units, a working user bus, a Wayland session and one Noctalia
shell process. If the default command fails but F3 works, use F3 while
diagnosing the login handoff. To roll back, restore the backed-up greetd
config from the recovery TTY and reboot. No PAM or Polkit changes are needed.

The bootstrap **Super+T** binding launches Alacritty. The desktop profile includes
DejaVu fonts so a minimal installation has a system monospace font. nlzOS
also ships Kitty as an alternative terminal and does not overwrite unmanaged
Niri `custom/` fragments.

For a base-only run, use a custom config with `default_profiles = ["base"]`
and remove the `kvm` profile if it would otherwise match. Remove the community
repository tables if you don't want them added. This does
not undo previously installed packages, enabled services, or repositories.

The opt-in `development` profile requests `git` and `ShellCheck`.
To enable it, copy `config.toml`, add `"development"` to `default_profiles`,
and run the installer with `--config` pointing to the copy. Create the `scripts`
directory next to the copied config if it does not exist. Verify the packages
with `rpm -q git ShellCheck` and rerun to confirm no profile install is
needed. Docker and Zed are not included.

The opt-in `gaming` profile requests `steam` from the official Tumbleweed
Non-OSS repository. It must already be enabled; nlzOS does not add it or
install Proton tools separately. The opt-in `virtualization` profile is for
the **host**: it requests libvirt, its QEMU driver, and virt-manager without
installer-managed service, network, or group changes. Add the desired profile
name to `default_profiles` in a custom config to activate it.

The installer does not migrate the old search configuration or configure an
additional PolicyKit agent.

To validate package deduplication on a VM, edit a copy of `config.toml`:
replace `default_profiles` and the profile
tables with the following, keeping the other top-level settings above the tables.

```toml
default_profiles = ["base", "tools"]

[profiles.base]
packages = ["tree"]

[profiles.tools]
packages = ["tree", "jq"]

[profiles.unselected]
packages = ["git"]
```

Run with `--config`. Expect `base` and `tools` to be active and only missing
packages among `tree` and `jq` to be requested, each once. Review Zypper's
proposal, including dependencies, before confirming. Rerun and confirm that no
profile install is needed. Remove `tools` from `default_profiles` and verify
`jq` remains installed. An unknown profile name or a package URL should be
rejected before repository reconciliation. Create the configured script
directory first when running with a custom TOML file (`mkdir -p scripts` in
the directory containing that TOML for the default relative path).

## Desktop apps and CLI

The default desktop also includes Firefox, Ark, Gwenview, KWrite, and Okular.
KWrite's editor color scheme is separate from its window theme and can be
selected in KWrite. The installer does not synchronize application or greeter
appearance with Noctalia.

The `base` profile installs Micro. The `cli` profile installs Zsh, Sheldon,
Starship, and daily CLI tools. Chezmoi supplies all user CLI defaults, sets
Micro as `EDITOR` if unset, and does not change the account login shell.
Run `nlzos-zsh-setup` to build the optional Sheldon bundle.

If chezmoi is skipped, no user defaults are applied. The old
`/usr/local/share/nlzos/cli` directory is no longer maintained. You can remove
it manually once your configuration no longer references it.

## Automatic profiles

Add `detection` to any profile to activate it when the hardware matches. The
supported identifiers are `virtualbox`, `vmware`, `kvm`, `hyperv`, `laptop`, and
`fingerprint`. Matches are combined with `default_profiles`.

```toml
[profiles.virtual-machine]
detection = "kvm"
packages = []
```

Use empty package lists to check profile selection without installing profile
packages. Plain QEMU is not treated as KVM. Laptop detection uses SMBIOS chassis
type. Fingerprint detection is independent: set the top-level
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

Scripts run on every execution and must handle repeat runs themselves. A
nonzero exit stops the installer before the next script. An empty directory
does nothing. The bundled config also allows its default `scripts` directory
to be absent; custom configurations require the directory to exist.
