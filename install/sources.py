"""Validate the approved repository alias and URL list."""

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
    base_url: str
    key_url: str | None = None
    priority: int | None = None


_FIELDS = frozenset({"operator", "project", "base_url"})
_OPTIONAL_FIELDS = frozenset({"key_url", "priority"})


def valid_https_url(value: object) -> bool:
    """Accept HTTPS repository URLs without credentials, fragments or invalid ports."""
    if not isinstance(value, str) or not value or any(c.isspace() or ord(c) < 32 for c in value):
        return False
    try:
        url = urlsplit(value)
        return (url.scheme == "https" and bool(url.hostname) and not url.username
                and not url.password and not url.fragment and url.port != 0)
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
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", name) or not isinstance(item, dict)
                or not _FIELDS <= set(item) or set(item) - _FIELDS - _OPTIONAL_FIELDS):
            raise SourceManifestError(f"Invalid source definition: {name}.")
        if any(not isinstance(item[key], str) or not item[key].strip() for key in ("operator", "project")):
            raise SourceManifestError(f"Missing source identity: {name}.")
        if not valid_https_url(item["base_url"]):
            raise SourceManifestError(f"Invalid repository HTTPS URL: {name}.")
        if "key_url" in item and not valid_https_url(item["key_url"]):
            raise SourceManifestError(f"Invalid key HTTPS URL: {name}.")
        priority = item.get("priority")
        if "priority" in item and (type(priority) is not int or not 1 <= priority <= 2**31 - 1):
            raise SourceManifestError(f"Invalid repository priority: {name}.")
        if item["base_url"].endswith("/") or urlsplit(item["base_url"]).query:
            raise SourceManifestError(f"Base URL must not end with a slash or contain a query: {name}.")
        if item["project"] in projects or item["base_url"] in urls:
            raise SourceManifestError(f"Duplicate project or base URL: {name}.")
        projects.add(item["project"])
        urls.add(item["base_url"])
        result.append(Source(name, item["base_url"],
                             item.get("key_url"), priority))
    return tuple(result)
