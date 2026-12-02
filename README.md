# nlzOS V2

nlzOS is a post-installation tool for a minimal openSUSE Tumbleweed system.
nlzOS prepares the system, reconciles repositories, installs missing profile
packages, and runs configured shell scripts. Version 1 remains on `main` for
reference.

## Run and validate

From an interactive terminal on Tumbleweed, run the current `v2` archive
without cloning the repository:

```bash
( work=$(mktemp -d) && trap 'rm -rf -- "$work"' EXIT && curl -fsSL https://codeload.github.com/noeltz/nlzOS/tar.gz/refs/heads/v2 -o "$work/nlzos.tar.gz" && tar -xzf "$work/nlzos.tar.gz" -C "$work" --strip-components=1 && sudo bash "$work/install/install.sh" )
```

This performs a real system upgrade and runs the downloaded code as root. To
inspect the files before running them, use a checkout instead.

If you already have the `v2` branch checked out:

```bash
./install/install.sh       # As a regular user: expect an error before Zypper runs.
sudo ./install/install.sh  # As root: refresh and perform a real snapshot upgrade.
sudo ./install/install.sh --config /path/to/config.toml
```

Review Zypper's proposal before confirming: an upgrade can replace or remove
packages. Verify unfamiliar signing-key fingerprints independently.

For a VM smoke check, run the bundled configuration and look for `Installation
complete`, the active `base` profile, no configured repositories, and no
scripts. Verify the base packages with `rpm -q jq ripgrep rsync`. Run again to
confirm refresh and upgrade still run, but no profile package install is needed.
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

The bundled configuration adds no repositories. In a copy of `config.toml`,
remove `repositories = []` and append an entry like this, replacing the example
URL with a signed repository you trust:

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

The bundled `base` profile installs three command-line tools from V1: `jq`,
`ripgrep`, and `rsync`. Desktop setup, third-party repositories, dotfiles, and
gaming tools are not migrated.

The opt-in `development` profile requests `git`, `neovim`, and `ShellCheck`.
To enable it, copy `config.toml`, set `default_profiles = ["base", "development"]`,
and run the installer with `--config` pointing to the copy. Create the `scripts`
directory next to the copied config if it does not exist. Verify the packages
with `rpm -q git neovim ShellCheck` and rerun to confirm no profile install is
needed. Docker and Zed are not included.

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
readers do not activate the profile. The bundled config opts into neither
automatic profiles nor fingerprint IDs.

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
