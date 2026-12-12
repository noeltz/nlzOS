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
- 2026-12-12: Vivaldi's `color.json` preparation was removed from
  `02_vivaldi.sh` the same day it shipped: the Noctalia community template
  README (tested on Vivaldi 8.2) confirms Vivaldi ignores Chromium's
  `BrowserThemeColor` policy, so the file was inert. Dead code shipped by
  commit `c1e8203` is deleted, not kept.
- 2026-12-12: Live palette sync runs as an injected Vivaldi UI mod
  (dotfiles-managed source). `07_vivaldi_mods.sh` installs the root-side
  injector and a systemd **path unit** with `PathModified` on both
  `window.html` (update wipes the injection) and the dotfiles staging JS
  (chezmoi deploy/update triggers injection). A libzypp commit plugin would
  also fit (`/usr/lib/zypp/plugins/commit/` exists with snapper), but its
  invocation contract is unverified here; rejected in favor of known
  systemd semantics.
- 2026-12-12: The two settings the palette mod needs are seeded by
  `07_vivaldi_mods.sh` instead of manual UI steps: the CSS-mods experiment
  is `enabled_labs_experiments: ["vivaldi-css-mods@1"]` in
  `~/.config/vivaldi/Local State`, and the folder is
  `vivaldi.appearance.css_ui_mods_directory` in each profile's
  `Preferences`. A clean profile seeded with only these two values serves
  the CSS-mods file and live-themes on first start (verified on 8.3.1).
  Seeding merges JSON and is idempotent; it is skipped while Vivaldi runs
  because the browser rewrites Preferences on exit.
- 2026-12-12: Start Page presets (search-only NTP, Google default) follow
  the same seeding block, written only when the key is absent so reruns
  preserve user changes. The speed dial grid has no pref and is hidden by
  the dotfiles CSS mod (`nlzos-ntp.css`). Google is seeded by the mod at
  first start (engine GUIDs are per profile; the prefs default data was
  measured ineffective). Verified end-to-end on a fresh seeded profile:
  Start Page shows only the search field, `vivaldi.searchEngines` reports
  Google for the browser and the Start Page field.
- 2026-12-12: The injector bakes the calling user's home path in at install
  time (single desktop user by design) and backs up `window.html` once to
  `window.html.nlzos-backup`.

## Risks

- repo.vivaldi.com has documented outages and key-rotation failures. The
  installer's `zypper refresh` stage runs with `check=True`, so a broken
  `vivaldi` repository can stop later installer runs. Workaround: rerun
  later, or `zypper mr -d vivaldi` temporarily.
- The mod depends on Vivaldi-private mechanics, all measured live on
  8.3.1 during debugging: `themePrivate.import` repaints, the CSS-mods
  link transport is fresh, `chrome.storage` and `prefs.set` do not repaint.
  A future major can still change these; the mod fails safe (no imports on
  any error) and exposes `window.__nlzosTheme` for diagnosis.
- The staged JS is user-writable and root copies it into a privileged
  browser-UI context: any process running as the desktop user can change
  what every Vivaldi window executes. This equals the trust already placed
  in the user account; documented, not hardened.
- `07_vivaldi_mods.sh` runs before the dotfiles stage on first install, so
  the staging JS is absent then; the path unit covers it when chezmoi lands
  the file. If dotfiles are never applied, the injector no-ops forever.
- Existing systems keep Edge until removed manually
  (`zypper removerepo microsoft-edge; zypper rm microsoft-edge-stable`);
  the installer never cleans foreign state by design.

## Deferred

- Remove the one-time manual setup by pre-seeding
  `vivaldi.appearance.css_ui_mods_directory` (key observed on this install)
  and the experiments flag (key still unidentified) in `Preferences` while
  Vivaldi is closed.
- If Vivaldi's built-in blocker proves insufficient, revisit managed
  policies (Chromium privacy subset, extension force-install) in
  `02_vivaldi.sh`.
- Re-validate injector anchors and storage keys after each Vivaldi major
  release.
