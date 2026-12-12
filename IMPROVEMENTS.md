# nlzOS Improvements

## Decisions

- 2026-12-12: Replace Microsoft Edge with Vivaldi as the Brave Origin
  alternative. Edge is removed entirely (repository table, profile package,
  `02_edge.sh`, docs). No compatibility path is kept because the installer
  targets fresh systems only.
- 2026-12-12: Vivaldi installs from the official signed RPM discovered on
  vivaldi.com/download (x86_64/aarch64), not from a configured
  `[[repositories]]` entry: the release URL embeds the version, so the
  download page is the authoritative source for "current stable".
- 2026-12-12: The update repository that the RPM's post-install script adds
  stays enabled so `zypper dup` keeps the browser current between installer
  runs. Rejected: removing it after each install for fully deterministic
  installer runs (cost: no browser updates between runs).
- 2026-12-12: No managed Vivaldi policies; the browser is configured in its
  own settings and relies on its built-in ad and tracker blocker. Rejected:
  porting the Edge privacy policy set and force-installing uBlock Origin
  Lite from the Chrome Web Store.
- 2026-12-12: `02_vivaldi.sh` prepares Vivaldi's `color.json` itself because
  it runs after `02_browser_theme.sh`, which only sees already-installed
  browsers; `02_browser_theme.sh` gained no Vivaldi line so a single module
  owns the policy directory.
- 2026-12-12: The signing key is imported from repo.vivaldi.com on every
  run because Vivaldi rotates keys and old imported keys expire.

## Risks

- repo.vivaldi.com has documented outages and key-rotation failures. The
  installer's `zypper refresh` stage runs with `check=True`, so a broken
  `vivaldi` repository can stop later installer runs. Workaround: rerun
  later, or `zypper mr -d vivaldi` temporarily.
- Unverified before VM test: that Vivaldi reads
  `/etc/opt/vivaldi/policies/managed` on openSUSE (third-party reports
  conflict with `/etc/chromium`), the auto-added repository's exact alias,
  RPM dependency resolution on Tumbleweed, and whether Vivaldi honors
  `--refresh-platform-policy` or applies `BrowserThemeColor` at all.
  Settled by `vivaldi://policy` on the disposable VM.
- Existing systems keep Edge until removed manually
  (`zypper removerepo microsoft-edge; zypper rm microsoft-edge-stable`);
  the installer never cleans foreign state by design.

## Deferred

- If Vivaldi's built-in blocker proves insufficient, revisit managed
  policies (Chromium privacy subset, extension force-install) in
  `02_vivaldi.sh`.
- Verify the policy directory and `BrowserThemeColor` behavior on the
  disposable VM and correct README wording in both repos if Vivaldi
  ignores the palette color.
