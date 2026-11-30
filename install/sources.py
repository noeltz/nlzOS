"""Validate confirmed source bindings; this does not approve a transaction."""

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib
from urllib.parse import urlsplit


class SourceManifestError(ValueError):
    pass


@dataclass(frozen=True)
class Source:
    name: str
    operator: str
    project: str
    base_url: str
    reference_url: str
    fingerprint: str
    primary_packages: tuple[str, ...]
    conditional_packages: tuple[str, ...]
    fallback_packages: tuple[str, ...]


_FIELDS = frozenset({"operator", "project", "base_url", "reference_url", "fingerprint",
                     "primary_packages", "conditional_packages", "fallback_packages"})
_PACKAGE_FIELDS = ("primary_packages", "conditional_packages", "fallback_packages")


def _https_url(value: object) -> bool:
    if not isinstance(value, str) or not value or any(char.isspace() for char in value):
        return False
    try:
        url = urlsplit(value)
        return url.scheme == "https" and bool(url.hostname) and not url.username and not url.password and not url.fragment
    except ValueError:
        return False


def load_sources(path: Path) -> tuple[Source, ...]:
    """Parse source definitions and reject malformed or contradictory entries."""
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise SourceManifestError(f"Cannot read source manifest: {exc}") from exc
    if set(data) != {"schema_version", "sources"} or type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise SourceManifestError("Invalid source manifest schema.")
    records = data["sources"]
    if not isinstance(records, dict) or not records:
        raise SourceManifestError("No source definitions found.")
    result = []
    projects, urls = set(), set()
    for name, item in records.items():
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or not isinstance(item, dict) or set(item) != _FIELDS:
            raise SourceManifestError(f"Invalid source definition: {name}.")
        if any(not isinstance(item[key], str) or not item[key].strip() for key in ("operator", "project")):
            raise SourceManifestError(f"Missing source identity: {name}.")
        if not _https_url(item["base_url"]) or not _https_url(item["reference_url"]):
            raise SourceManifestError(f"Invalid HTTPS URL: {name}.")
        if item["base_url"].endswith("/") or urlsplit(item["base_url"]).query:
            raise SourceManifestError(f"Base URL must not end with a slash or contain a query: {name}.")
        if not isinstance(item["fingerprint"], str) or not re.fullmatch(r"[0-9A-F]{40}", item["fingerprint"]):
            raise SourceManifestError(f"Invalid full fingerprint: {name}.")
        if item["project"] in projects or item["base_url"] in urls:
            raise SourceManifestError(f"Duplicate project or base URL: {name}.")
        projects.add(item["project"])
        urls.add(item["base_url"])
        seen = set()
        packages = {}
        for key in _PACKAGE_FIELDS:
            value = item[key]
            if not isinstance(value, list) or any(not isinstance(pkg, str) or not re.fullmatch(r"[a-z0-9][a-z0-9+_.-]*", pkg) for pkg in value):
                raise SourceManifestError(f"Invalid package assignment {key}: {name}.")
            if len(set(value)) != len(value) or seen.intersection(value):
                raise SourceManifestError(f"Duplicate package assignment: {name}.")
            seen.update(value)
            packages[key] = tuple(value)
        if not seen:
            raise SourceManifestError(f"No packages assigned: {name}.")
        result.append(Source(name, item["operator"], item["project"], item["base_url"],
                             item["reference_url"], item["fingerprint"], **packages))
    return tuple(result)
