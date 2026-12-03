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
`02_cli.sh`, `03_desktop.sh`, and `04_xdg_user_dirs.sh`. The last module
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
The bundled repository selects CLI and/or desktop defaults using the nlzOS
bootstrap profile. Other repositories follow their own configuration. Only
use a repository you trust: chezmoi templates and scripts can run as your user.

The installer runs this stage as the user who invoked `sudo`.
It skips this step if that user already has a chezmoi source directory or if
the installer is run directly as root. Otherwise it overwrites the selected
files without prompting. The checkout and chezmoi state are temporary; the
binary stays installed. To connect later and apply your personal profile, run
`chezmoi init https://github.com/noeltz/dotfiles.git`, review `chezmoi diff`,
then run `chezmoi apply` as your regular user.

Bootstrap installs the latest Nerdwand Mono Nerd Font TTFs into the user's
font directory before applying the standard configs. Alacritty uses that
family. This is a user install, not a system-wide font change.
Desktop bootstrap also uses it for the user's GSettings, GTK, QtEngine, and
DMS defaults. Reopen applications and restart DMS to pick up the changes.

For QEMU/KVM validation, enable 3D acceleration for the VM's Virtio video
device (and OpenGL on the display backend if required). Without it, Niri may
start without a usable output and leave the console black.

On a minimal Tumbleweed VM, run the bundled configuration and look for
`Installation complete` with `base`, `desktop`, and `cli` active, plus `kvm` on a
detected KVM guest. Verify the new packages on KVM with
`rpm -q dolphin qemu-guest-agent`. Reboot manually,
select **Niri** in Dux Greeter, and run
`systemctl --user is-active niri.service dms.service` in the session. Both should
report `active`. In a stock Niri session, press **Super+T** to verify Alacritty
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

Run `dms doctor` from Alacritty opened in Niri, not from SSH or a text console.
It checks the calling shell's environment: `XDG_SESSION_TYPE=tty` is expected
outside the graphical session. Inside Niri, check with
`printenv XDG_SESSION_TYPE WAYLAND_DISPLAY`; expect `wayland` and a Wayland socket
name. Do not set `XDG_SESSION_TYPE` globally to silence the warning.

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

The bundled configuration adds the stable `dux-dms` and `dux-repo` community
OBS repositories for DMS and Dux Greeter, and `nlzOS-packages` for
`adw-gtk3-theme` and `qtengine`. Official repositories have preference at the
standard Zypper priority of 99; the three community sources use 120. Review
signing-key prompts before trusting a key. Legacy AvengeMedia repositories are
not migrated automatically.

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

The default profiles are `base` (`jq`, `ripgrep`, and `rsync`), `cli` (below), and `desktop`
(`adw-gtk3-theme`, `alacritty`, `audacious`, `cava`, `cups-pk-helper`, `dejavu-fonts`, `dms`,
`dolphin`, `dux-greeter`, `greetd`, `kf6-kimageformats`, `libwayland-server0`, `matugen`,
`mpv`, `niri`, `power-profiles-daemon`, `qtengine`, `quickshell`, `xdg-desktop-portal`, and
`xdg-desktop-portal-gtk`). Matugen comes from the existing `dux-repo` source.
The nlzOS theme packages are installed without applying a theme or changing
Qt environment variables. Verify them with `rpm -q adw-gtk3-theme qtengine`.
The explicit `quickshell` request selects the
stable package available from `dux-repo`, rather than leaving the runtime
provider choice to DMS dependencies. Review any conflicts in Zypper; the
installer does not force replacements. The desktop
script installs V1's greetd and greeter-specific Niri configuration, including
its German keyboard layout. It enables greetd for the next graphical boot
without starting it, and wires DMS to the packaged Niri user session. It stops
if it finds a conflicting display manager or an unexpected greeter command or
account. It updates the stock Dux Greeter RPM's Niri command in place without
changing other greetd settings. If a previous run stopped after installing the
RPMs, rerun the installer with this version before rebooting.
The desktop bootstrap applies Niri and nlzOS environment defaults but installs
no gaming tools. If your own Niri config already starts DMS, avoid combining
that autostart with the packaged DMS user service.

The bootstrap **Super+T** binding launches Alacritty. The desktop profile includes
DejaVu fonts so a minimal installation has a system monospace font. nlzOS does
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

Dux Search and additional PolicyKit agents are deferred: this release does
not migrate the V1 search configuration or assume another agent is needed.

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
Use DMS's application-theme settings for QtEngine, GTK and Alacritty. KWrite's
editor color scheme is separate from its window theme and can be selected in
KWrite. No theme preferences are changed by the installer.

The default `cli` profile adds Zsh, Sheldon, Starship, Micro and daily CLI
tools. The bootstrap applies `.zshrc` and the Zsh, Starship, and Sheldon
defaults without changing your login shell or fetching plugins. Run `zsh`
to try the configuration.

### Opt-in DMS colors for Starship and Micro

Do this as your regular user in the Niri session, without `sudo`. No installer
rerun or reboot is needed. First check that the static prompt works by opening
`zsh -f` and sourcing `/usr/local/share/nlzos/cli/zshrc`.

1. In DMS Settings, open **Wallpaper & colors → App theming** and make sure
   Matugen theme generation is enabled. If your DMS session was started with
   `DMS_DISABLE_MATUGEN`, leave the setup disabled until you intentionally
   remove that override. Applying GTK or Qt colors is not required for this check.
2. Add the entries below to your Matugen config (`~/.config/matugen/config.toml`
   by default). Replace `/home/username/.config` with your absolute config
   directory. Keep existing entries and add `[config]` only for a new file.
   If either template name already exists, review it rather than duplicating it.

```toml
[templates.nlzos_starship]
input_path = "/usr/local/share/nlzos/cli/starship.toml.template"
output_path = "/home/username/.config/nlzos/starship.toml"

[templates.nlzos_micro]
input_path = "/usr/local/share/nlzos/cli/nlzos-dms.micro.template"
output_path = "/home/username/.config/micro/colorschemes/nlzos-dms.micro"
```

3. Switch DMS between dark and light mode to regenerate the files. Reopen Zsh
   with the nlzOS configuration loaded and reopen Micro. In Micro, press
   `Ctrl+E` and enter `set colorscheme nlzos-dms` to select the generated scheme.
   The Starship layout should stay the same while its colors change. If the
   generated files do not appear, check that Matugen is enabled and that both
   template paths are absolute and readable.

The generated Starship prompt is used only when you haven't set
`STARSHIP_CONFIG` or supplied your own `starship.toml`. Without generated
colors, the static prompt and Micro's existing scheme work without DMS.
Greeter theme synchronization is separate and is not needed for this setup.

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
