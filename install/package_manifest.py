"""Validate the application manifest and prevent use of incomplete drafts."""

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib
from urllib.parse import urlsplit


PROFILES = frozenset({"base", "development", "gaming", "virtualization"})
RPM_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9+_.-]*")


class ManifestError(ValueError):
    pass


@dataclass(frozen=True)
class DetailedPackage:
    name: str
    source_order: tuple[str, ...]
    profiles: tuple[str, ...]
    activation: str
    condition: str | None
    required: bool


@dataclass(frozen=True)
class DirectArtifact:
    name: str
    version: str
    architecture: str
    profiles: tuple[str, ...]
    url: str
    sha256: str
    verification: str
    attestation_status: str


@dataclass(frozen=True)
class PackageManifest:
    status: str
    unresolved: tuple[str, ...]
    profiles: dict[str, tuple[str, ...]]
    packages: tuple[DetailedPackage, ...]
    artifacts: tuple[DirectArtifact, ...] = ()


def inspect_manifest(path: Path, sources: tuple) -> PackageManifest:
    """Validate structure for review; inspection does not approve a plan."""
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ManifestError(f"Cannot read package manifest: {exc}") from exc
    if set(data) != {"manifest", "profiles", "packages", "artifacts"}:
        raise ManifestError("Invalid package manifest sections.")
    meta, profiles, packages, artifacts = (
        data["manifest"], data["profiles"], data["packages"], data["artifacts"]
    )
    if not isinstance(meta, dict) or set(meta) != {"schema_version", "status", "unresolved"}:
        raise ManifestError("Invalid package manifest metadata.")
    if type(meta["schema_version"]) is not int or meta["schema_version"] != 1 or meta["status"] not in ("draft", "ready"):
        raise ManifestError("Unsupported package manifest version or status.")
    unresolved = meta["unresolved"]
    if not isinstance(unresolved, list) or any(not isinstance(item, str) or not item.strip() for item in unresolved):
        raise ManifestError("Invalid unresolved package findings.")
    if meta["status"] == "ready" and unresolved:
        raise ManifestError("A ready manifest cannot have unresolved findings.")
    if not isinstance(profiles, dict) or set(profiles) != PROFILES:
        raise ManifestError("Package profiles are incomplete or unknown.")
    simple = {}
    simple_names = set()
    for name, profile in profiles.items():
        if not isinstance(profile, dict) or set(profile) != {"rpm"} or not isinstance(profile["rpm"], list):
            raise ManifestError(f"Invalid RPM profile: {name}.")
        names = profile["rpm"]
        if any(not isinstance(item, str) or not RPM_NAME.fullmatch(item) for item in names) or len(set(names)) != len(names):
            raise ManifestError(f"Invalid or duplicate RPM in profile: {name}.")
        simple[name] = tuple(names)
        simple_names.update(names)
    if not isinstance(packages, dict):
        raise ManifestError("Invalid detailed package definitions.")
    source_map = {source.name: source for source in sources}
    if len(source_map) != len(sources):
        raise ManifestError("Duplicate source definitions.")
    details = []
    for name, item in packages.items():
        required = {"type", "source_order", "profiles", "verification", "activation"}
        if (not RPM_NAME.fullmatch(name) or name in simple_names or not isinstance(item, dict) or
            not required.issubset(item) or set(item) - required - {"condition", "required"}):
            raise ManifestError(f"Invalid or duplicate package definition: {name}.")
        if item["type"] != "rpm" or item["verification"] != "rpm" or item["activation"] not in ("session", "dependency", "none"):
            raise ManifestError(f"Unsupported package attributes: {name}.")
        order, selected = item["source_order"], item["profiles"]
        if not isinstance(order, list) or not order or any(not isinstance(source, str) for source in order) or len(order) != len(set(order)):
            raise ManifestError(f"Invalid source order: {name}.")
        if not isinstance(selected, list) or not selected or any(not isinstance(profile, str) or profile not in PROFILES for profile in selected) or len(selected) != len(set(selected)):
            raise ManifestError(f"Invalid package profiles: {name}.")
        condition = item.get("condition")
        if condition is not None and (not isinstance(condition, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", condition)):
            raise ManifestError(f"Invalid package condition: {name}.")
        required_package = item.get("required", True)
        if type(required_package) is not bool:
            raise ManifestError(f"Package requirement flag must be a boolean: {name}.")
        for index, source_name in enumerate(order):
            if source_name == "tumbleweed":
                continue
            source = source_map.get(source_name)
            if source is None:
                raise ManifestError(f"Unknown package source: {source_name}.")
            if name in source.conditional_packages:
                if name != "dux-qt-base" or condition != "greeter_requires_dux_qt_base":
                    raise ManifestError(f"Conditional package lacks its required condition: {name}.")
            elif name in source.fallback_packages:
                if "tumbleweed" not in order[:index]:
                    raise ManifestError(f"Official source must precede fallback: {name}.")
            elif name not in source.primary_packages:
                raise ManifestError(f"Package is not assigned to source: {name}.")
        details.append(DetailedPackage(
            name, tuple(order), tuple(selected), item["activation"], condition,
            required_package,
        ))

    if not isinstance(artifacts, dict):
        raise ManifestError("Invalid direct artifact definitions.")
    direct = []
    for name, item in artifacts.items():
        required = {
            "version", "architecture", "profiles", "url", "sha256",
            "verification", "attestation_status",
        }
        if (not RPM_NAME.fullmatch(name) or name in simple_names or name in packages or
            not isinstance(item, dict) or set(item) != required):
            raise ManifestError(f"Invalid or duplicate direct artifact: {name}.")
        version, architecture, selected = item["version"], item["architecture"], item["profiles"]
        url, digest = item["url"], item["sha256"]
        if (not isinstance(version, str) or
            not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]+)?", version) or
            architecture not in ("x86_64", "aarch64") or
            not isinstance(selected, list) or not selected or
            any(not isinstance(profile, str) or profile not in PROFILES for profile in selected) or
            len(selected) != len(set(selected))):
            raise ManifestError(f"Invalid direct artifact target: {name}.")
        if (not isinstance(url, str) or not isinstance(digest, str) or
            not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ManifestError(f"Invalid direct artifact URL or SHA-256: {name}.")
        try:
            parsed_url = urlsplit(url)
        except ValueError as exc:
            raise ManifestError(f"Invalid direct artifact URL: {name}.") from exc
        if (parsed_url.scheme != "https" or parsed_url.netloc != "proton.me" or
            parsed_url.username is not None or parsed_url.password is not None or
            parsed_url.path != f"/download/pass-cli/{version}/pass-cli-linux-{architecture}" or
            parsed_url.query or parsed_url.fragment):
            raise ManifestError(f"Unapproved direct artifact URL: {name}.")
        if item["verification"] != "sha256" or item["attestation_status"] not in (
            "unverified", "unavailable-reviewed", "verified"
        ):
            raise ManifestError(f"Invalid direct artifact verification state: {name}.")
        direct.append(DirectArtifact(
            name, version, architecture, tuple(selected), url, digest,
            item["verification"], item["attestation_status"],
        ))
    return PackageManifest(meta["status"], tuple(unresolved), simple, tuple(details), tuple(direct))
