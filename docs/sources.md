# Package source and trust evidence

## Stable Dux OBS repositories

The machine-readable bindings and explicit package assignments are in `packages/sources.toml`. The project owner confirmed the first binding of the shared signing-key fingerprint below on 2026-11-30. This confirmation applies to the two Dux OBS projects already identified in E-10 and to their package assignments under SRC-05. It does not add repositories or approve other sources or packages.

| Item | Evidence |
|---|---|
| Operator and project key | openSUSE Build Service, `home:duxlabs-dev` signing key |
| Authenticated reference | [OBS project signing-key download](https://build.opensuse.org/projects/home:duxlabs-dev/signing_keys/download?kind=gpg), retrieved over HTTPS separately from the repository files |
| Fingerprint | `0AB8 4258 D654 8122 BBE6 231F 4691 CFF5 A73F 311C` |
| Key expiry observed | 2029-01-08 |
| Binding approval | Project owner explicitly confirmed the fingerprint in the project conversation on 2026-11-30. |

| OBS project | Tumbleweed HTTPS base | Intended package assignment |
|---|---|---|
| `home:duxlabs-dev:dms` | `https://download.opensuse.org/repositories/home:/duxlabs-dev:/dms/openSUSE_Tumbleweed` | `dms` and explicitly assigned required dependencies under SRC-05. |
| `home:duxlabs-dev:dux-repo` | `https://download.opensuse.org/repositories/home:/duxlabs-dev:/dux-repo/openSUSE_Tumbleweed` | `dux-greeter`, `dux-search`, `dux-qt-base` when required by the Greeter, and `niri`, `quickshell`, `matugen` or `xwayland-satellite` only under the fallback conditions in SRC-05; explicitly assigned required dependencies remain subject to the same contract. |

On 2026-11-30, the owner ran `scripts/ap-01-source-evidence.sh` on the Tumbleweed 20261127 x86-64 development laptop. Both repository-published key fingerprints matched the separately downloaded OBS reference. The detached signature of each `repomd.xml` verified with its downloaded repository key in a temporary GnuPG home. GnuPG did not independently assign owner trust; the OBS HTTPS reference and owner's explicit binding provide the documented trust decision. An initial attempted OBS API reference returned HTTP 404 and was replaced by the OBS signing-key download; it was not used as evidence.

**Still open:** Target-system package and dependency resolution, vendor and architecture checks, and verification of signatures during the actual transaction. No source was added, system key imported, or package installed by these checks. Future first bindings, source changes, expanded package assignments and key changes require the relevant decision under SRC-02 and section 15a.10.

## Brave Origin repository — confirmed first binding

The owner ran `scripts/ap-03-brave-source-evidence.sh` on the Tumbleweed laptop on 2026-11-30. The downloaded `brave-browser.repo` matched the expected `brave-browser` repository ID, official HTTPS base URL, `gpgcheck=1`, and the `brave-core.asc` key URL. The fetched key file contained exactly the three Release-channel primary fingerprints published on Brave's signing-key page. The detached signature for the current x86-64 `repomd.xml` verified in a temporary GnuPG home with `DBF1A116C220B8C7164F98230686B78420038257` (`brave-linux-release@brave.com`), one of those published keys.

**Confirmed binding:** the project owner explicitly approved operator Brave Software, base URL `https://brave-browser-rpm-release.s3.brave.com/$basearch`, metadata signer fingerprint `DBF1A116C220B8C7164F98230686B78420038257`, and the `brave-origin` package assignment only on 2026-11-30. It is recorded in `packages/sources.toml`. The evidence run and approval did not add a system repository, import a system key, or install a package. Brave RPM resolution and package-signature verification remain open.
