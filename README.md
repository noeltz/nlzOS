# nlzOS

nlzOS is a **post-setup installer**, not an operating system image. Install
minimal openSUSE Tumbleweed x86-64 manually, boot into it, then use nlzOS to
set up Niri, DMS, Dux Greeter, and the base applications.

## Install

After booting into your minimal Tumbleweed installation, run this in an
interactive terminal as your normal user, in a directory without a file named `i`:

```bash
curl -fO https://noeltz.github.io/nlzOS/i && bash i
```

The launcher downloads the current `main` branch on each run. It prints a
command to rerun the same downloaded snapshot locally.

If you prefer to work from a checkout, run this from the repository root:

```bash
./install/install.sh
```

## User settings

The installer initializes chezmoi from the latest `main` of the separate
[dotfiles repository](https://github.com/noeltz/dotfiles) and applies selected
defaults once. Later updates are managed with chezmoi. The same dotfiles can
be used independently on other distributions; their README shows how to
connect an existing chezmoi installation without applying anything.

Run as your normal user, not as root. Review Zypper's repository keys and
proposed changes before approving. The final prompt to start greetd defaults
to no, leaving it enabled for the next boot.

The short launcher lives at the root of `gh-pages` alongside `.nojekyll`.
Installer updates only need a push to `main`; the launcher doesn't need to be
republished unless the launcher itself changes.

## Resume a step

For everyday updates and recovery, see the [short runbook](docs/runbook.md).

The intended individual steps are `--module packages`, `--module user-config`, `--module session`, and `--module system`. User dotfiles are applied once; subsequent normal runs leave them alone. To deliberately apply them again, use `--module user-config --reapply-user-config`; differing files must be backed up before replacement. A personal-tools opt-in after initial application likewise needs explicit reapplication. System-file conflicts and greetd backups remain subject to their own checks. These paths need verification on a real VM or host.

Proton Pass CLI is an optional personal tool, not part of the Base installation. A normal user-configuration bootstrap does not deploy its installer wrapper. To opt in, run `./install/install.sh --module user-config --include-personal-tools --reapply-user-config`; this is intended only to apply the backed-up chezmoi wrapper at `~/.local/bin/install-proton-pass-cli` and does not install Proton Pass. Run the wrapper yourself when you want Proton's official installer to install into `~/.local/bin`.

Brave Origin is in the shared Base package list. Edit `packages/manifest.toml` to change package lists. Optional profiles can be selected with `--config PATH`, for example:

```toml
schema_version = 1
profiles = ["development", "gaming"]
```

Base is always included; `virtualization` is another optional profile. Review Zypper's native signing-key prompt and complete transaction plan in the terminal. The installer does not impose a separate custom dependency-origin or removal policy; source routing and repository checks are separate.

If an existing `brave-origin` repository was created without its key URL, the installer stops rather than changing it. Inspect `/etc/zypp/repos.d/brave-origin.repo` and add `gpgkey=https://brave-browser-rpm-release.s3.brave.com/brave-core.asc` to its `[brave-origin]` section using `sudoedit`, after confirming its existing URL and GPG settings. This specifies where to find the key; it does not establish trust. Check the full key fingerprint against an independently trusted Brave source at Zypper's prompt before accepting it. Do not ignore signature failures.

Dux Search is enabled for Niri after the owner confirmed it works.

## QtEngine repository

Base requests `qtengine` from the `nlzOS-packages` OBS repository for Tumbleweed x86_64 at priority `120`. Verify the full OBS project signing-key fingerprint independently before accepting Zypper's key prompt, and review the native Zypper transaction before approving it. The managed user environment selects `QT_QPA_PLATFORMTHEME=qtengine` for the nlzOS Niri desktop. This setting also reaches systemd user services in any other desktop session under the same account. Existing setups are not automatically reapplied. Log out and back in after applying the environment file so new apps and services pick up the setting.

## Verify DMS after login

After the first Niri login, run `dms doctor -jv` in a terminal in that graphical session. Review errors and warnings; informational results include optional features and do not by themselves require installation. The command checks its own process environment, so to verify what the running DMS service received, also inspect `systemctl --user show-environment` and, if necessary, the environment of the DMS service process. Check the DMS system-check screen and application menus as well.

Base includes `plasma6-workspace`, which supplies `/etc/xdg/menus/plasma-applications.menu` on Tumbleweed. The managed user environment sets `XDG_MENU_PREFIX=plasma-` for systemd user services. Existing installations are not automatically reconfigured: use the explicit backed-up user-config reapply if desired, or update only the environment file after preserving local changes. Log out and back in for the new environment to reach services, or reload the user manager and restart DMS from an existing session. Review the Zypper transaction before installing any newly added Base package.

## Interactive shell

After the first bootstrap, a fresh chezmoi checkout tracks `origin/main`
starting at the latest fetched commit. To sync later, run `chezmoi update --apply=false`,
review `chezmoi diff`, then run `chezmoi apply` (or name only the files you want).
Review local changes before applying: ordinary chezmoi sync does not use the
installer's backup mechanism. Installer reapplies fetch the latest `main` into an isolated checkout and do
not move your sync branch. The bootstrap journal records the applied commit;
a retry of an interrupted apply uses the original commit and backups. For older detached checkouts,
reattach `main` only after checking that the checkout is clean and that the
branch and detached commit agree.

The Proton Pass wrapper is excluded from default chezmoi sync. To manage it
explicitly outside the installer, set `NLZOS_PERSONAL_TOOLS=1` for the targeted
chezmoi apply command.

Kitty starts Zsh with Starship. The installer deploys the shell files and
Sheldon RPM but does not fetch plugins. Run `~/.local/bin/nlzos-zsh-setup`
explicitly after applying the dotfiles to enable the pinned autosuggestions
and syntax-highlighting plugins. Open a new shell afterward. The account's
login shell is unchanged.
