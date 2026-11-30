# Initial package research

## Cached Tumbleweed OSS metadata, 2026-11-30

The local `download.opensuse.org-oss` cache identifies the repository snapshot as Tumbleweed `20261127`. Its cached `repomd.xml` signature verified with the openSUSE Project Signing Key present in the base system, fingerprint `AD485664E901B867051AB15F35A2F86E29B700A4`; the cached primary metadata's SHA-512 matched the checksum recorded in that signed file. This is historical cache evidence, not a current Zypper resolver plan or verification of a downloaded RPM. No package or repository was changed.

Some names used for applications or commands differ from the RPM names in this cache:

| Requirement | Cached OSS candidate | Evidence still needed |
|---|---|---|
| Firefox | `MozillaFirefox` | Resolver and Firefox integration |
| KDE file chooser portal | `xdg-desktop-portal-kde6` | Resolver and portal routing |
| ShellCheck | `ShellCheck` | Resolver |
| KDE system monitor | `plasma6-systemmonitor` | Resolver |
| GPU Screen Recorder interface | `gpu-screen-recorder` and `gpu-screen-recorder-gtk` | Resolver and required recording workflow |
| Snapper graphical frontend | `qsnapper` | Resolver and suitability of its Snapper/Polkit integration |

The cache also lists `kitty`, `niri`, `greetd`, `xdg-desktop-portal-gnome`, `xdg-desktop-portal-gtk`, `chezmoi`, `zed`, and the other ordinary RPM candidates examined during the initial scan. The cache does not list packages named `quickshell` or `matugen`; this is not proof they are unavailable in all official repositories or on the current target. SRC-05's approved Dux fallback applies only after the official sources have been checked. The earlier OSS cache scan did not contain literal names `firefox`, `shellcheck`, `xdg-desktop-portal-kde`, `qemu-kvm`, `steam`, `snapper-gui` or `snapper-gui-qt`. The subsequent host resolver did find `steam` in Main Repository (OSS). The remaining variants require separate review before deciding they are unavailable.

## Historical Proton Pass CLI feed research, 2026-11-30

This investigation described an earlier mandatory-package proposal. That proposal is superseded: Proton Pass CLI is now an optional personal tool installed only by explicit user action from `noeltz/dotfiles`; the feed pin below is no longer part of the nlzOS manifest or installer.

The official [`versions.json`](https://proton.me/download/pass-cli/versions.json) currently identifies stable version `2.7.1` for Linux x86-64, at `https://proton.me/download/pass-cli/2.7.1/pass-cli-linux-x86_64`, with SHA-256 `3e9520fe79ab4698e03905c8bf0fff4889b3028975e832a5f801a9c82008b612`. The [installation guide](https://protonpass.github.io/pass-cli/get-started/installation/) identifies the feed as the manual download listing, recommends checking its published hash, and names `pass-cli --version` as the installation check.

This is a version-feed observation, not verification of downloaded bytes. The fetched JSON record exposes a URL and hash but no separate signature or attestation reference. Proton's [published installer](https://github.com/protonpass/pass-cli/blob/main/install.sh) downloads the same manifest and compares the binary's SHA-256 with its listed value; that check still trusts the same feed and does not establish an independent signature. No separate attestation was exposed in the official feed schema, installation guide or installer source reviewed here, but a signature sidecar or other artifact-specific provenance source has not yet been conclusively ruled out. The provisional record was removed from `packages/manifest.toml`. For optional personal installation, the dotfiles wrapper invokes Proton's [official installation script](https://github.com/protonpass/pass-cli/blob/main/install.sh), which resolves the current stable release and verifies the checksum published in Proton's version feed.

The current application manifest is maintained at `packages/manifest.toml`; Proton Pass CLI is deliberately excluded from its Base package set.

## Host resolver results, 2026-11-30

The owner ran `scripts/ap-03-host-research.sh` on the Tumbleweed laptop and saved its output outside the repositories. The cached-metadata Zypper dry-run resolved all ordinary candidate package IDs in the four requested profile plans using the three enabled, GPG-checked Tumbleweed OSS, non-OSS and update repositories. The plans proposed 756 packages for Base, 769 for Base + Development, 1,012 for Base + Gaming, and 879 for Base + Virtualization. This includes dependencies, not just the manifest IDs. The output identifies `steam`, `zed`, `docker`, `libvirt` and `virt-manager` from the Main Repository (OSS). Zypper completed each `--dry-run`; no packages were installed, downloaded, or repositories changed. These are target-state observations for the recorded 20261127 repository snapshot, not a future installation plan.

The separate official-first probe for `niri`, `quickshell`, `matugen` and `xwayland-satellite` returned no provider for `matugen`; Zypper also said `quickshell` was not found by package name and would try capabilities. Because these four names were queried together, the result is not sufficient to record a distinct result for every candidate. The approved Dux fallback applies to these packages, but each source and dependency still needs a targeted resolver result. `scripts/ap-03-package-resolver.py` checked the expected repository aliases and exact URLs, used cached metadata without refresh, and excluded the separately configured Open H.264 repository and all third-party sources. Zypper documents `--dry-run` as a simulation without package installation and `--no-recommends` as excluding recommended packages ([Tumbleweed Zypper documentation](https://doc.opensuse.org/documentation/tumbleweed/zypper/), [Tumbleweed Zypper man page](https://manpages.opensuse.org/Tumbleweed/zypper/zypper.8.en.html)).

## Brave Origin source research, 2026-11-30

Brave's [openSUSE installation instructions](https://brave.com/origin/linux/) specify the RPM repository file and package `brave-origin`. The [official repo file](https://brave-browser-rpm-release.s3.brave.com/brave-browser.repo) enables package GPG checks and points to `brave-core.asc`; the authenticated [Brave signing-key page](https://brave.com/signing-keys/) publishes three Release-channel key blocks. GPG fingerprints calculated from those page blocks are:

| Fingerprint | Key UID |
|---|---|
| `DBF1A116C220B8C7164F98230686B78420038257` | `brave-linux-release@brave.com` |
| `47D32A74E9A9E013A4B4926C68D513D36A73CD96` | `linux-release@brave.com` |
| `B2A3DCA350E67256740DF904DE4EC67BE4B0DCA0` | `linux-release@brave.com` |

The owner ran the read-only Brave evidence helper on the laptop. The official repo file matched the expected `brave-browser` configuration and required GPG checking. The fetched key file matched all three Release-channel fingerprints published on Brave's signing page. The current `x86_64/repodata/repomd.xml` detached signature verified with `DBF1A116C220B8C7164F98230686B78420038257`, which matches the published `brave-linux-release@brave.com` key. The owner confirmed this first binding on 2026-11-30; the source and `brave-origin`-only package assignment are recorded in `packages/sources.toml`. No repository or system key was added. `brave-origin` package resolution and its RPM signature remain to be checked before installation.

The helper `scripts/ap-03-source-research.sh` runs individual fallback probes and resolves Dux-primary packages and Brave Origin with their assigned repositories. It first verifies external metadata signatures, then checks that Zypper's cached `repomd.xml` bytes match those signed files before resolving. Its temporary external repo definitions disable Zypper GPG checks for this research and are removed after the run. Dry-runs do not verify RPM signatures; those must be checked before installation. Repository metadata may be added to the normal Zypper cache. The first run stopped at metadata refresh because Zypper rejected unknown keys in noninteractive mode; the adjusted configuration subsequently completed on the host.

## Detailed source resolver findings, 2026-11-30

The rerun verified all three external metadata signatures and matched their signed hashes to the refreshed cache. Individual dry-runs resolved `niri` and `xwayland-satellite` from official repositories. Official `matugen` had no provider; the approved Dux repository resolved `matugen` 4.2.0. Official `quickshell` resolved by capability to `noctalia-qs` 0.0.12 rather than a package named `quickshell`; its suitability for DMS requires investigation.

The individual `dms` and `dux-greeter` plans both selected `quickshell-git` and `cpptrace` from Dux. `quickshell-git` is explicitly excluded by SRC-05; `cpptrace` needs an explicit dependency assignment. The `dux-search` plan resolved from Dux. The Brave plan included a `brave-keyring` dependency alongside `brave-origin`; the simplified package flow delegates transitive dependency choice to the combined Zypper preview and permits dependencies only from official repos or repositories used by listed packages. These historical solver successes do not approve their proposed transactions. Source assignment and RPM signature checks remain enforced through the profile lists and native Zypper path.

Historical note: Brave's [published RPM specification for `brave-keyring`](https://github.com/brave/brave-release/blob/master/rpm/brave-keyring.spec) installs signing-key files and launches a key updater from its post-install script. The simplified manifest does not list this dependency separately; inspect the native Zypper proposal before accepting a future transaction.

## DMS bundled components and combined solver, 2026-11-30

The owner accepts components bundled with the DMS installation as a possible source. Dux's [installation documentation](https://duxlabs.dev/docs/dms/installation) states that the DMS Quickshell UI is embedded in the `dms` binary, while Quickshell is a required framework and Matugen is a separate optional integration. Dux's [packaging documentation](https://github.com/duxlabs-dev/dux-repo) lists `quickshell`, `dux-qt-base` and `matugen` as separate packages. Matugen is required for the nlzOS theme design even though upstream describes it as optional. The observed Dux `matugen` package is already covered by the confirmed fallback assignment. These sources do not establish that the Quickshell runtime or Matugen is bundled inside the particular target RPM; no RPM contents were inspected.

The combined host dry-run for `dms`, `dux-greeter` and the official `noctalia-qs` provider completed without selecting `quickshell-git`, but selected `cpptrace` from Dux, whose package assignment remains open. This only establishes dependency resolution. The [Noctalia project](https://github.com/noctalia-dev/noctalia/issues/2016) describes `noctalia-qs` as its own Quickshell fork, and a [Dux maintainer](https://github.com/duxlabs-dev/dux-shell/issues/3110) reports that DMS does not support that variant. Therefore the successful combined dry-run does not establish a suitable runtime. The Dux `quickshell-git` provider observed in separate dry-runs conflicts with the current SRC-05 exclusion; accepting bundled components alone does not establish that this separate development package is included or approved. Investigate a suitable stable Dux Quickshell or `dux-qt-base` package and the actual RPM dependency requirements before proposing a change.

The cached primary metadata for both Dux repositories was checked against the SHA-512 checksums in the `repomd.xml` files whose signatures and hashes were verified in the latest host run. The x86-64 `dms` 2.1.2 RPM requires `(quickshell or quickshell-git)` and `dux-greeter` 2.1.2 requires `(quickshell-git or quickshell)`. The Dux repository lists stable `quickshell` 0.3.2 as an x86-64 RPM, providing `quickshell` and requiring `libcpptrace.so.1()(64bit)`; its `cpptrace` 1.0.4 package appeared in earlier plans. The cached metadata also lists `matugen` 4.2.0 separately. This is package metadata, not an inspection of RPM contents or a functional test.

The subsequent combined dry-run explicitly selected stable Dux `quickshell` and `matugen` with DMS and Greeter. It completed with 192 new packages and no `quickshell-git`; it selected Dux `cpptrace` 1.0.4. The previously verified Tumbleweed OSS primary metadata also lists `libcpptrace1` 1.0.4 as providing `libcpptrace.so.1()(64bit)`. A further host dry-run explicitly requested this official provider and resolved the same 192 packages with official `libcpptrace1` and without Dux `cpptrace` or `quickshell-git`. The only Dux packages listed in that plan were assigned `dms`, `dux-greeter`, `quickshell` and `matugen`. The individual diagnostic runs still report the excluded automatic choice, the unsupported official provider and Brave's unassigned dependency; their nonzero summary is not a failure of the separately pinned combined plan. The complete installation plan, fresh metadata checks, RPM signature verification and runtime checks remain open.

The draft Base RPM list explicitly includes the official `libcpptrace1` provider required by the observed stable Dux Quickshell RPM. The installer must also explicitly select the approved stable `quickshell` RPM from its chosen source; listing `libcpptrace1` alone does not prevent a solver from choosing a different Quickshell provider.
