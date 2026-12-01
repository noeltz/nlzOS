# Update and recover nlzOS

## Update

- **System packages:** Run `sudo zypper dup` interactively on Tumbleweed. Read the proposed changes before approving; stop if there are unexpected removals or unresolved repository or signature problems.
- **New nlzOS Base packages:** From your nlzOS checkout, use `./install/install.sh --module packages`. This is separate from the system upgrade and does not reapply desktop settings.
- **Dotfiles:** Run `chezmoi update --apply=false`, then `chezmoi diff`. Apply only the changes you want with `chezmoi apply PATH`. Back up local edits first; ordinary chezmoi apply does not make installer backups.

## Recover

- **A desktop setting broke:** Restore the affected file from your backup. If it was changed by the installer, look under `${XDG_STATE_HOME:-$HOME/.local/state}/nlz/backups`. Don't rerun the full installer just to restore one file.
- **An update broke the system:** If your machine already supports booting Snapper root snapshots, identify a pre-update snapshot (`sudo snapper list`), boot it from the boot menu, and verify it works before following your system's Snapper rollback procedure. Otherwise use your system backup or recovery media. Root snapshots are not a substitute for a separate backup of your home directory.
- **The desktop is slow or fails to start:** From a terminal or text console, inspect `journalctl --user -b -u niri.service -u dms.service`. For greeter issues, inspect `sudo journalctl -b -u greetd.service`.