# Acceptance and development evidence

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
| Source-key fingerprint extraction | Passed | Tested with installed public keys; a single primary key is accepted and multiple or malformed keys are rejected. The evidence script now compares the OBS and repository fingerprints explicitly. |
| Installer operation | Package path connected; host run pending | With no module selected, the entry point runs the Base RPM module. It reconciles the approved Dux repositories, resolves an exact source-routed package set, displays a combined Zypper dry run and lets Zypper request confirmation for installation. No real installation was run in this development session. |

## AP-02: partial preflight evidence

| Check | Status | Evidence or limitation |
|---|---|---|
| Block-device ancestry and discovery helpers | Passed | Isolated tests cover direct and encrypted devices, incomplete or unsupported ancestry, single-device Btrfs membership, active/fstab and systemd swap inventories, swap files and ambiguous identifiers. The partial preflight resolves all observed swap sources before attempting ancestry classification. Multi-device Btrfs and unsupported block topologies remain unknown. A host run and full preflight verification remain open. |
| Read-only host evidence | Passed | Isolated tests cover active bootloader versus merely installed files, optional Secure Boot, malformed or ambiguous native output, missing commands and container detection. A local container run reported its namespace and withheld host firmware claims. |
| Partial preflight entry | Passed | `--module preflight` reports only the available preliminary evidence and deliberately returns exit 3 because the full preflight is incomplete. No sudo or installer changes occur. |

## AP-02: snapshot evidence

| Check | Status | Evidence or limitation |
|---|---|---|
| Snapshot layout and integration observations | Passed | Isolated tests cover Btrfs root/default matching, the Snapper root configuration and active snapshot, exact systemd-boot entry matching, missing permissions and container behavior. The recorded host `bootctl` and Btrfs default outputs were parsed successfully. |
| Native package snapshot integration | Not executable (evidence incomplete) | Host checks confirmed the installed integration packages, existing Zypper pre/post snapshot pairs and the active boot entry. Package presence and existing history do not prove that a future transaction or rollback will succeed; the actual rollback remains untested. |

## AP-02: source bindings and network evidence

| Check | Status | Evidence or limitation |
|---|---|---|
| Confirmed Dux source manifest | Passed | The versioned source manifest contains only the owner-confirmed fingerprint and SRC-05 package assignments. Tests reject malformed URLs, duplicate assignments and invalid fingerprints. It is separate from the not-yet-complete application manifest. |
| Network and source-verification logic | Passed | Isolated tests distinguish NetworkManager and HTTPS reachability from trust, reject changed, expired and ambiguous keys and invalid metadata signatures, and parse actual local GnuPG public-key output. Signature and network responses in these tests were simulated. |
| Integrated host source verification | Passed | The owner ran the partial preflight on the laptop: both Dux endpoints were reachable, both keys matched the confirmed fingerprint and both metadata signatures verified. Package resolution and transaction-time RPM signature verification remain open. The preflight still stops before installation. |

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
| Provisional Proton Pass CLI artifact record | Incomplete | The official version feed named 2.7.1, its Linux x86-64 URL and SHA-256. The planner's guard against omitting detailed artifacts has isolated coverage, but the binary bytes, independent attestation review and install/recovery path remain open. |
| Read-only host resolver helper | Passed for initial target candidates | `scripts/ap-03-package-resolver.py` checked the official repository aliases and URLs and found no official `matugen` package. Follow-up per-source checks confirmed official `niri` and `xwayland-satellite`; stable Quickshell and Matugen fallback choices are covered by the combined plan below. |
| Detailed approved-source resolver helper | Blocked by plan findings | The host rerun verified all three external metadata signatures and matched the refreshed cache to the signed metadata. Individual dry-runs resolved Dux and Brave packages, but DMS and Greeter selected excluded `quickshell-git` and unassigned Dux `cpptrace`; Brave selected unassigned `brave-keyring`. The updated helper flagged these findings on the subsequent host run. Official `quickshell` resolved through `noctalia-qs`; see the combined research below. RPM signatures were not checked. |
| Combined DMS and Greeter research | Stable package route resolved | The first Dux plans chose excluded `quickshell-git` and unassigned Dux `cpptrace`; the official `noctalia-qs` capability was unsuitable for DMS. A later combined plan explicitly selected stable Dux `quickshell` 0.3.2 and Matugen 4.2.0 with official `libcpptrace1`. It resolved 192 new packages without `quickshell-git` or Dux `cpptrace`; only the assigned Dux packages appeared. This is a solver result, not RPM-signature or runtime verification. |
| Stable Dux runtime plan | Passed as research | A combined host dry-run explicitly selected stable Dux `quickshell` 0.3.2, `matugen` 4.2.0, DMS and Greeter, plus official `libcpptrace1`. It resolved 192 new packages without `quickshell-git` or Dux `cpptrace`; the four Dux packages listed are assigned to those sources. RPM signature verification and functional operation remain open. |
| Brave in partial preflight | Passed on laptop | The owner ran the partial preflight: the Brave metadata endpoint was reachable, the confirmed key was present, and the metadata signature verified. Isolated checks also cover an unapproved signer, expired and duplicated keys, and the target URL. The full preflight and package transaction remain incomplete. |
| Brave Origin source evidence | Passed | On the laptop, the official repo file and key file matched Brave's published Release configuration and key fingerprints. The current `repomd.xml` signature verified with published fingerprint `DBF1A116C220B8C7164F98230686B78420038257`; the owner confirmed this first binding on 2026-11-30. The approved source and `brave-origin`-only assignment are recorded in `packages/sources.toml`. No repo or system key was added; package resolution and RPM signature verification remain open. |
| Complete package plan | Not executable (manifest remains draft) | The stable Dux dependency route and ordinary profile dry-runs are recorded. The base application audit, ONLYOFFICE delivery and provenance, Brave's `brave-keyring` dependency, Pass CLI verification/install recovery, and final package/vendor checks remain open. |

## AP-03: initial portable desktop configuration

| Check | Status | Evidence or limitation |
|---|---|---|
| Initial chezmoi source | In progress | The local `dotfiles` repository contains initial Niri, environment, Dux Search, Kitty and Zsh configuration, with draft file ownership in `config/components.toml`. Kitty selects Zsh without changing the account login shell and includes DMS-generated theme files when present. Project shortcuts use Niri actions and DMS IPC; DMS-generated color, layout and Alt-Tab files are optional includes. The files have not been applied to the user account. Zsh autosuggestions and highlighting remain open. |
| Configuration parsing | Partial | The owner installed `niri` 26.04 and `chezmoi` 2.74.1. Niri validated the base configuration, and chezmoi rendered the source into a temporary destination; the search TOML parsed and README was excluded. DMS-generated includes were absent during validation; include conflicts and live key behavior remain unverified. |
| Filename-only search | Not executable (installed behavior unverified) | The template limits the index to the target home, excludes hidden entries, disables HTTP and supplies an empty text-extension list. The `dsearch` service must not be enabled until the installed package is verified to interpret that list as disabling content indexing. |
| Niri session service links | Isolated checks passed; not integrated | `install/session_links.py` prepares packaged DMS and, only after filename-only behavior is confirmed, Dux Search wants links without starting services. Repeated runs preserve matching links and conflicting existing targets stop before changes. Tests use temporary files. Package ownership validation, conflict backups, Search stop binding and the installer session module are still required. |
| First-run dotfile bootstrap | Connected; blocked by prerequisites | `--module user-config` loads `config/components.toml` and `config/dotfiles.toml`, then calls the bootstrap orchestration. The package module cannot yet supply verified completion, the component manifest is draft, and no reviewed dotfiles revision is bound; the entry point therefore stops before changes. The bootstrap checks the clean Git revision, renders and compares targets, backs up conflicts, applies selected files and verifies content, ownership and modes. Its locked journal preserves the backup ID on retry. Tests use real Git and chezmoi with temporary homes. Custom `XDG_CONFIG_HOME` and subsequent reconciliation remain open. |
| Package module | Connected; host run pending | `--module packages` or the default entry now queries the Base RPM inventory, resolves exact providers from the approved Tumbleweed and confirmed Dux sources, checks installed providers, isolates optional packages and reports direct artifacts still open. Brave remains optional and is deferred unless its source is already approved for this run. |
| Native RPM transaction | Connected; host run pending | The installer previews one combined XML plan, rejects removals, upgrades, architecture changes, excluded Dux packages and unassigned external dependencies, then uses Zypper's native confirmation. Afterward it checks each requested RPM. This path has not yet been run on the host. |
| Repository reconciliation | Connected; host run pending | The installer reuses exact enabled aliases/URLs with GPG checks, adds missing confirmed Dux URLs with Zypper's native signature handling, refreshes selected sources and verifies the resulting alias/URL/check state. Conflicts stop the run; it never disables GPG checks, imports keys automatically or removes repositories. |
