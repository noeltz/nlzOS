# nlzOS V2

nlzOS is a post-installation tool for a minimal openSUSE Tumbleweed system.
Iteration 1 only prepares the system. Version 1 remains on `main` for reference.

## Run and validate

From an interactive terminal in the `v2` checkout on a separate Tumbleweed
machine or VM:

```bash
./install/install.sh       # As a regular user: expect an error before Zypper runs.
sudo ./install/install.sh  # As root: refresh and perform a real snapshot upgrade.
```

1. Verify that the repository refresh runs before the distribution upgrade.
   If a refresh fails, the script should exit without attempting the upgrade.
2. Read Zypper's proposed transaction before confirming. A snapshot upgrade can
   replace or remove packages. Abort if the proposal is unexpected, and do not
   accept unknown signing keys without independently verifying the fingerprint.
3. If the upgrade succeeds, verify that nlzOS reports whether Zypper flagged a
   reboot and does not reboot the machine. Run the installer again to confirm
   that it still refreshes and runs the upgrade check on an up-to-date system.

The bootstrap uses the machine's enabled repositories and existing signature
settings. It does not import arbitrary keys automatically, force conflict
resolution, or reconcile repository settings. Start from a standard Tumbleweed
repository setup for manual validation. No runtime dependencies are installed
in this iteration. Python, Rich, TOML configuration, and purple branding are
deferred to iteration 2; runtime package selection is not part of this commit.
