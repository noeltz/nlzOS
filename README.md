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

Proton Pass CLI is an optional personal tool, not part of the Base installation. The installer binds dotfiles commit `d476acebff07621155bcf8172353c3b9adc662b6`, which provides `~/.local/bin/install-proton-pass-cli`; run it explicitly to invoke Proton's official installer into `~/.local/bin`. Dux Search stays unstarted until its filename-only indexing behavior is confirmed.
