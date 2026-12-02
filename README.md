# nlzOS V2

nlzOS is a post-installation tool for a minimal openSUSE Tumbleweed system.
Iteration 2 prepares the system and validates its configuration. Version 1
remains on `main` for reference.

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

1. Verify that the repository refresh runs before the distribution upgrade.
   If a refresh fails, the script should exit without attempting the upgrade.
2. Read Zypper's proposed transaction before confirming. A snapshot upgrade can
   replace or remove packages. Abort if the proposal is unexpected, and do not
   accept unknown signing keys without independently verifying the fingerprint.
3. If the upgrade succeeds, confirm that only missing runtime packages are
   installed. Check for the reboot status, purple banner, and configuration
   path. Rerun to confirm refresh and upgrade still run but runtime installation
   is skipped once both packages are present.
4. Try an alternate TOML file in another directory. Check that `script_directory`
   is resolved relative to that TOML file. Try malformed TOML and confirm that
   nlzOS reports the error and exits nonzero.

The bootstrap uses the machine's enabled repositories and existing signature
settings. It does not import arbitrary keys automatically, force conflict
resolution, or reconcile repository settings. For missing `python313-base` and
`python313-rich`, it uses only enabled, GPG-checked repositories at the standard
Tumbleweed OSS and Update URLs on `download.opensuse.org`. Custom repository
URLs are not recognized for runtime installation. Configuration is validated
after system preparation and is not applied in this iteration.
