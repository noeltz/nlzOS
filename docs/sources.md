# Package source and trust evidence

## Stable Dux OBS repositories

The machine-readable repository URLs and explicit package assignments are in `packages/sources.toml`. The project owner confirmed the initial Dux key binding on 2026-11-30. That historical confirmation documents the source decision; normal installation delegates current metadata and RPM signatures to Zypper and does not pin a key fingerprint in the runtime manifest.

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

**Routine installation policy:** these historical checks record how the owner initially approved the Dux binding. The installer now delegates routine metadata and RPM signature checks to Zypper. Adding an approved repository requires the visible native Zypper key prompt; signature failures are not bypassed and new keys are not auto-imported. The exact URL, alias, and package assignments remain allowlisted. Package/dependency resolution, vendor/architecture checks and a real interactive transaction remain separate checks.

## Brave Origin repository — confirmed first binding

The owner ran `scripts/ap-03-brave-source-evidence.sh` on the Tumbleweed laptop on 2026-11-30. The downloaded `brave-browser.repo` matched the expected `brave-browser` repository ID, official HTTPS base URL, `gpgcheck=1`, and the `brave-core.asc` key URL. The fetched key file contained exactly the three Release-channel primary fingerprints published on Brave's signing-key page. The detached signature for the current x86-64 `repomd.xml` verified in a temporary GnuPG home with `DBF1A116C220B8C7164F98230686B78420038257` (`brave-linux-release@brave.com`), one of those published keys.

**Confirmed binding:** the project owner explicitly approved operator Brave Software, base URL `https://brave-browser-rpm-release.s3.brave.com/$basearch`, metadata signer fingerprint `DBF1A116C220B8C7164F98230686B78420038257`, and the `brave-origin` package assignment only on 2026-11-30. It is recorded in `packages/sources.toml`. These are historical first-binding facts; routine metadata and RPM signature checks use Zypper's native GPG enforcement and visible key prompt. Brave remains optional. Brave RPM resolution and a real package-signature path remain open.

The profile package list assigns `brave-origin` to the approved Brave repository in the shared Base profile. Transitive packages such as the historically observed `brave-keyring` are not listed separately; Zypper's plan and GPG prompt show the actual package set and origins. There is no auto-import or per-install package condition.
