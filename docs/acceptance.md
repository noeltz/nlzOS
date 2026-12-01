# Acceptance and development evidence

## AP-06: default wallpaper and live theming

The owner selected `assets/start-dark.webp`, the graphite/teal variant with the flat nlzOS wordmark, as the fresh-install default. The indigo/violet variant is available for contrasting palette tests.

**Live theming: passed (owner-verified on the development laptop).** Kitty, Niri, DMS, Dolphin, and Kate all update their colors live, without a restart.

**First-login wallpaper: passed (owner-verified).** DMS displayed the installer-seeded wallpaper on a fresh graphical login.

**GTK app theming: passed (owner-verified).** GTK apps were tested and followed the desktop theme.

## AP-07: closed without hardware testing

Skipped by owner decision to keep the project focused on daily use. This is not hardware acceptance.

## Simplified installer: laptop run, 2026-12-01

The owner reports that the simplified installer ran through after recreating the Brave repository with its configured key URL. A subsequent RPM query confirmed `brave-origin-1.100.59-1`, `brave-keyring-1.19-1`, and `liberation-fonts-2.1.5-1.12` installed; the Brave repository definition has `gpgcheck=1` and the configured key URL. This records the laptop run, not verification of other profile combinations or machines.

## Current policy and acceptance status

The agreed target assumes a working Tumbleweed system, with no UEFI, encryption, Btrfs/Snapper or storage-layout baseline gate. Simple TOML selects optional profiles; Base is always included. The user reviews and confirms Zypper's native interactive plan, including removals and dependency origins, without custom origin/removal enforcement. GPG checks and repository and file conflict checks remain. Dotfiles apply once; an explicit `--reapply-user-config` requests a new backed-up application. Starting greetd is a separate confirmation defaulting to no.

**Owner-reported working on the development laptop (December 1, 2026).** This is not a clean VM acceptance run or independent verification of every package prompt, recovery path, or optional profile. The installer now resolves dotfiles from `main` for new applies; branch advancement, checkout isolation, and interrupted bootstrap state are covered by automated tests. DMS startup latency remains an open performance issue. Historical baseline gates, transaction-validator restrictions and automatic reapplication claims below are superseded wherever they conflict with current policy.

## Historical evidence (superseded where inconsistent with current policy)

## AP-01: host inventory, 2026-11-30

Status: **in progress**. The owner ran the read-only host inventory on the development laptop. No project installer, package transaction or system configuration change has been performed.

| Check | Status | Evidence or limitation |
|---|---|---|
| Device and distribution | Passed | FUJITSU LIFEBOOK U727, BIOS version 1.20 dated 2022-08-04; openSUSE Tumbleweed snapshot 20261127, x86-64. `systemd-detect-virt` reports `none`. |
| Bash and Python TOML prerequisite | Passed | Bash available; Python 3.13.18 imports `tomllib`. The other explicitly checked command prerequisites are available in the host PATH. |
| UEFI and active bootloader | Passed | UEFI x64; `bootctl status` identifies the active bootloader as systemd-boot 262.2. |
| Secure Boot (INST-01, E-27) | Passed | `bootctl status` reports `Secure Boot: disabled`. The owner made Secure Boot optional on 2026-11-30; both enabled and disabled are permitted. nlzOS does not change the firmware setting. |
| Root, home and swap | Passed | Root is Btrfs on a direct NVMe partition; home is a separate Btrfs subvolume on that partition, and swap is a separate 2 GiB partition. `lsblk` shows no encrypted parent in these device paths. The mounted root is the Btrfs default subvolume, snapshot 1. |
| Snapper and boot entries | Passed | Root Snapper configuration targets `/`. Snapper lists existing pre/post Zypper pairs and `sdbootutil list-entries` includes the active root snapshot and other snapshots. This inventory does not test an actual rollback. |
| NetworkManager and source reachability | Passed | NetworkManager is active; HTTPS HEAD requests to both specified Dux Tumbleweed metadata endpoints returned HTTP 200. |
| Dux source verification (SRC-02, SRC-05) | Not executable (evidence incomplete) | Both metadata signatures verify with the same repository-published key. Its full fingerprint `0AB8 4258 D654 8122 BBE6 231F 4691 CFF5 A73F 311C` matches the separately fetched OBS signing-key reference for `home:duxlabs-dev`; the key expires 2029-01-08. The owner confirmed this first binding on 2026-11-30; see `docs/sources.md`. Package resolution, vendor and architecture checks and transaction-time signature verification remain open. No repositories or keys were installed by the evidence check. |
| Full installer preflight and source resolver | Not executable | Partial evidence collection is connected; storage ancestry needs host validation and unsupported layouts remain unknown. Snapshot and privilege checks require host validation; package-resolution checks remain unimplemented. |

The host inventory was produced with `bash scripts/ap-01-inventory.sh`. Its local output is outside the repositories and may contain device identifiers; the public report above contains only the evidence needed for the project.

## AP-02: installer configuration foundation, 2026-11-30

| Check | Status | Evidence or limitation |
|---|---|---|
| Configuration validation (INST-02) | Passed | Four standard-library unit tests cover defaults, valid configuration, malformed TOML, duplicate and unknown keys, invalid types and versions, root, a different target user, missing account and missing file. Validation is an isolated building block; the installer entry point and mutation guards are not implemented yet. |
| Baseline decision logic (INST-01, E-27) | Isolated checks passed; host rerun pending | The partial preflight now evaluates its collected boot, storage and snapshot observations, printing actual and expected values for unmet or unknown mandatory conditions. Isolated checks cover optional Secure Boot and propagation of failed and unknown snapshot facts. The full installer preflight still has incomplete checks and deliberately stops. |
| Installer entry and prerequisite gate | Passed | Isolated tests check the Bash Python prerequisite gate, help from another directory, invalid configuration, and the explicit stop before module execution. Python unavailability returns exit 3 before configuration parsing. |
| Source-key fingerprint extraction | Historical research tooling | Initial source-binding evidence remains recorded in `docs/sources.md`; routine installation uses Zypper native signature verification rather than custom GPG parsing. |
| Installer operation | Passed on host; desktop transaction completed | The owner ran the default installer. Preflight passed; Zypper installed the 561-package Base RPM plan (1.55 GiB, no removals), and the user-level ONLYOFFICE Flathub app was verified. |

## AP-02: partial preflight evidence

| Check | Status | Evidence or limitation |
|---|---|---|
| Block-device ancestry and discovery helpers | Passed | Isolated tests cover direct and encrypted devices, incomplete or unsupported ancestry, single-device Btrfs membership, active/fstab and systemd swap inventories, swap files and ambiguous identifiers. The partial preflight resolves all observed swap sources before attempting ancestry classification. Multi-device Btrfs and unsupported block topologies remain unknown. A host run and full preflight verification remain open. |
| Read-only host evidence | Passed | Isolated tests cover active bootloader versus merely installed files, optional Secure Boot, malformed or ambiguous native output, missing commands and container detection. A local container run reported its namespace and withheld host firmware claims. |
| Preflight baseline and source reachability | Isolated checks passed; host rerun pending | `--module preflight` collects baseline evidence and checks HTTPS reachability for required sources. It does not duplicate Zypper key/signature validation. General package-manager readiness and package-resolution integration remain incomplete. |

## AP-02: native repository signature policy

The installer retains the approved source URL/alias and package-assignment allowlist. It no longer fetches source keys or performs a second custom metadata-signature check at runtime. Existing approved repositories are rejected if disabled or if Zypper reports GPG checking disabled. New repositories are added with Zypper `--gpgcheck`; repository addition requires a terminal so Zypper's native signing-key prompt is visible. The installer does not request automatic key import or bypass signature failures. Focused tests cover these policy boundaries. A key prompt must be reviewed by the project owner; the code does not infer that a key is trusted merely because it signs metadata.

## Shared profile package lists

Historical note, superseded: Base contains `brave-origin` without a separate keyring entry. The former custom transaction-validator dependency-origin restriction is no longer policy. Review Zypper's native plan; a proposed Brave keyring dependency may run its upstream post-install updater. This simplification has not been verified by a real package transaction.

## AP-02: snapshot evidence

| Check | Status | Evidence or limitation |
|---|---|---|
| Snapshot layout and integration observations | Passed | Isolated tests cover Btrfs root/default matching, the Snapper root configuration and active snapshot, exact systemd-boot entry matching, missing permissions and container behavior. The recorded host `bootctl` and Btrfs default outputs were parsed successfully. |
| Native package snapshot integration | Not executable (evidence incomplete) | Host checks confirmed the installed integration packages, existing Zypper pre/post snapshot pairs and the active boot entry. Package presence and existing history do not prove that a future transaction or rollback will succeed; the actual rollback remains untested. |

## AP-02: source bindings and network evidence

| Check | Status | Evidence or limitation |
|---|---|---|
| Approved source manifest | Passed | The versioned source manifest contains exact approved repository URLs and SRC-05 package assignments. Tests reject malformed URLs, duplicate assignments and malformed package mappings. Runtime key/signature decisions are handled by Zypper, not a copied fingerprint pin. |
| Network reachability | Passed | Isolated tests cover NetworkManager state and HTTPS reachability. Reachability is diagnostic only; Zypper owns repository metadata and RPM signature checks during repository refresh and package transactions. |
| Historical initial source-binding evidence | Passed | The owner previously checked Dux fingerprints/signatures and confirmed the first binding. Runtime package resolution and an interactive Zypper trust/transaction path remain separate and open. |

## AP-02: privileged read-only preflight path

| Check | Status | Evidence or limitation |
|---|---|---|
| Sudo authorization and command restriction | Passed | Isolated tests verify that noninteractive runs never request credentials, authorization occurs in the invoking terminal, and only explicitly allowed read-only commands can be retried with absolute executable paths. |
| Privileged host collection | Passed | The owner ran the partial preflight on the laptop. Sudo authorization succeeded; active systemd-boot, root/default subvolume agreement, active Snapper snapshot, matching boot entry, and the observed root/home/swap ancestry were confirmed. Secure Boot is disabled and optional. No packages or configuration were changed. |

## AP-02/AP-03: installed RPM and package research

| Check | Status | Evidence or limitation |
|---|---|---|
| Installed RPM query | Passed | Isolated tests distinguish an installed RPM from a specifically reported absence and from RPM database errors. A read-only local query reported Git installed and Kitty absent. |
| Cached Tumbleweed package research | Passed | The cached Tumbleweed 20261127 OSS repository metadata signature and primary checksum were verified using the installed openSUSE key. Candidate names and limitations are recorded in `docs/package-research.md`. |
| Native Tumbleweed profile resolver (AP-03) | Passed for draft candidates | On 2026-11-30 the owner ran the read-only helper on the laptop. Base, Base + Development, Base + Gaming and Base + Virtualization each completed a Zypper `--dry-run` against the enabled Tumbleweed OSS, non-OSS and update repos. Plans contained 756, 769, 1,012 and 879 proposed packages including dependencies. This confirms ordinary candidate resolution for the repository snapshot, including `steam`, `zed`, `docker`, `libvirt` and `virt-manager`; it is not an install plan. No packages were downloaded or installed. Follow-up source-specific checks and the stable Dux runtime plan are recorded below. |

## AP-02: draft application manifest and planning guard

| Check | Status | Evidence or limitation |
|---|---|---|
| Draft application manifest | Not verified after schema changes | Earlier isolated checks passed for the initial RPM-only manifest. The parser now accepts direct artifacts and optional RPM flags; those changes have not been tested. The manifest remains draft with unresolved requirements. |
| Reconciliation and draft safety | Isolated checks passed | Draft blocking, RPM re-query, unknown inventory, detailed-package and artifact guards, and source selection are covered by isolated checks. Source selection requires explicit suitability for an available provider; unknown suitability blocks and an explicitly unsuitable provider can fall back. The installer still has no complete package resolver or transaction path. |
| Proton Pass CLI | Out of Base scope | It is an optional personal tool installed only by explicitly running the dotfiles wrapper for Proton's official installer. |
| Read-only host resolver helper | Passed for initial target candidates | `scripts/ap-03-package-resolver.py` checked the official repository aliases and URLs and found no official `matugen` package. Follow-up per-source checks confirmed official `niri` and `xwayland-satellite`; stable Quickshell and Matugen fallback choices are covered by the combined plan below. |
| Historical detailed approved-source research | Findings recorded | Earlier isolated probes documented provider choices and package dependencies, including the Brave keyring dependency. Runtime installation now uses simple profile package lists and one native Zypper package plan; historical custom research checks are not part of the installer path. |
| Combined DMS and Greeter research | Stable package route resolved | The first Dux plans chose excluded `quickshell-git` and unassigned Dux `cpptrace`; the official `noctalia-qs` capability was unsuitable for DMS. A later combined plan explicitly selected stable Dux `quickshell` 0.3.2 and Matugen 4.2.0 with official `libcpptrace1`. It resolved 192 new packages without `quickshell-git` or Dux `cpptrace`; only the assigned Dux packages appeared. This is a solver result, not RPM-signature or runtime verification. |
| Stable Dux runtime plan | Passed as research | A combined host dry-run explicitly selected stable Dux `quickshell` 0.3.2, `matugen` 4.2.0, DMS and Greeter, plus official `libcpptrace1`. It resolved 192 new packages without `quickshell-git` or Dux `cpptrace`; the four Dux packages listed are assigned to those sources. RPM signature verification and functional operation remain open. |
| Brave in partial preflight | Passed on laptop | The owner ran the partial preflight: the Brave metadata endpoint was reachable, the confirmed key was present, and the metadata signature verified. Isolated checks also cover an unapproved signer, expired and duplicated keys, and the target URL. The full preflight and package transaction remain incomplete. |
| Brave Origin source evidence | Passed | On the laptop, the official repo file and key file matched Brave's published Release configuration and key fingerprints. The current `repomd.xml` signature verified with published fingerprint `DBF1A116C220B8C7164F98230686B78420038257`; the owner confirmed this first binding on 2026-11-30. The approved source and `brave-origin`-only assignment are recorded in `packages/sources.toml`. No repo or system key was added; package resolution and RPM signature verification remain open. |
| Complete package plan | Base install passed; remainder scoped | The Base RPM transaction completed with stable Quickshell and Matugen. ONLYOFFICE is installed from Flathub. Proton Pass CLI remains optional. Brave Origin is in the shared Base manifest but its RPM transaction remains unverified. |

## Profile package lists

Historical duplicate, superseded by the current policy above: the native interactive Zypper plan, not a custom dependency-origin validator, is reviewed by the user. Brave Origin is in Base; a proposed keyring dependency may invoke its upstream updater. Real transaction verification of this revision is pending.

## AP-03: initial portable desktop configuration

| Check | Status | Evidence or limitation |
|---|---|---|
| chezmoi source and revision updates | Applied | Commit `cdd84c1` was used for initial bootstrap. Commit `d476ace` added the opt-in Proton Pass CLI installer. Commit `3bd1b8e` sets the DMS-recommended Niri menu prefix. The installer now starts a fresh backed-up apply for a new bound revision. |
| Configuration parsing | Partial | The owner installed `niri` 26.04 and `chezmoi` 2.74.1. Niri validated the base configuration, and chezmoi rendered the source into a temporary destination; the search TOML parsed and README was excluded. DMS-generated includes were absent during validation; include conflicts and live key behavior remain unverified. |
| Filename-only search | Owner confirmed working | The owner reports Dux Search works in the live desktop. The checked-in template limits the index to the target home, excludes hidden entries, disables HTTP and supplies an empty text-extension list. |
| Niri session service links | Pending rerun | DMS is linked to its packaged user unit. The installed openSUSE `dux-search` RPM provides `/usr/bin/dsearch` but no user unit; the installer now manages a `dsearch.service` in dotfiles and binds it to Niri. |
| First-run dotfile bootstrap | Passed | The bootstrap rendered in a temporary directory, created missing target parents, applied and verified files, and retained its locked completion journal. |
| Package module | Passed on host | The default flow reconciled the approved Dux repositories, resolved and previewed the Base RPM set, then completed the user-confirmed Zypper transaction. Existing openSUSE-vendored RPMs were retained. |
| Native RPM transaction | Passed on host | The 561 new RPMs installed; the reviewed plan showed no removals. DMS, Greeter, Dux Search, Niri, Quickshell, Matugen and Flatpak are present. |
| Repository reconciliation | Passed on host | Both approved Dux repositories were already configured, enabled and GPG-checked; Zypper refreshed both successfully. |
| greetd system setup and first login | Passed by owner report | The installer installed `/etc/greetd/config.toml` and `/etc/greetd/niri.kdl`, verified the packaged PAM policy at `/usr/lib/pam.d/greetd`, and enabled `greetd.service`. The owner started greetd, logged in, and confirmed the dark Greeter, Niri, DMS shell and working Dux Search. A later installer run verified `power-profiles-daemon`, `cups-pk-helper`, and `cava` installed; the session step stopped because the RPM has no `dsearch.service`. |

## AP-04: first real desktop installation, 2026-11-30

The owner ran the installer on the prepared Tumbleweed laptop. The complete package transaction, ONLYOFFICE install, first chezmoi bootstrap, DMS session link and greetd enablement completed. The initial package attempt exposed two resolver issues (multi-repository search and installed-package origin labels); both were corrected before the successful transaction. A temporary render failure from missing parent directories and an incorrect greetd PAM path were also corrected and resumed. The owner later started greetd and confirmed the dark Greeter, Niri, DMS shell and working Dux Search. The DMS system check reported missing power-profile, printer-helper, and audio-visualizer integrations, plus unset `XDG_MENU_PREFIX`. The project now includes `power-profiles-daemon`, `cups-pk-helper`, and `cava` in the Tumbleweed Base package plan and sets `XDG_MENU_PREFIX=plasma-` in Niri; the owner confirmed the three RPMs installed. The subsequent installer run applied user configuration but exposed that the openSUSE Dux Search RPM lacks the documented user service unit. A project-managed unit is now in dotfiles and awaits session-module reapplication. Proton Pass CLI remains optional and outside the Base package plan.

## Personal dotfile activation

The Proton Pass CLI installer wrapper is a personal component, not a Base target. By default, `--module user-config` does not select or deploy it. `--include-personal-tools` explicitly includes the wrapper in the ordinary backed-up chezmoi application and updates the bootstrap selection fingerprint; it never runs Proton's installer. The user must separately invoke `~/.local/bin/install-proton-pass-cli`. Isolated tests cover default exclusion, explicit application, and selection-state changes. A real user opt-in has not been performed as part of this implementation.
