# nlzOS

nlzOS turns a prepared openSUSE Tumbleweed x86-64 minimal install into a Niri desktop with DMS, Dux Greeter, the base applications and the project's user configuration.

## Install

From the nlzOS checkout, run this in a terminal as the desktop user:

```bash
./install/install.sh
```

The installer checks the Tumbleweed UEFI, Btrfs/Snapper and unencrypted-storage baseline, refreshes the confirmed Dux repositories, previews one Zypper transaction, then continues through ONLYOFFICE, dotfiles, DMS session binding and greetd setup. Zypper and Flatpak show their normal confirmation prompts. The final prompt can start greetd immediately; declining leaves it enabled for the next boot.

Secure Boot may be enabled or disabled. Do not run as root.

## Resume a step

Use `--module packages`, `--module user-config`, `--module session`, or `--module system` to repeat an individual step. The installer preserves existing user configuration before applying managed files, and preserves original greetd files alongside their nlzOS replacements.

Proton Pass CLI is an optional personal tool, not part of the Base installation. A normal user-configuration bootstrap does not deploy its installer wrapper. To opt in, run `./install/install.sh --module user-config --include-personal-tools`; this only applies the backed-up chezmoi wrapper at `~/.local/bin/install-proton-pass-cli` and does not install Proton Pass. Run the wrapper yourself when you want Proton's official installer to install into `~/.local/bin`.

Brave Origin is in the shared Base package list. Edit `packages/manifest.toml` to change the desired package set. Review Zypper's native signing-key prompt and complete dependency plan in the terminal.

Dux Search is enabled for Niri after the owner confirmed it works.
