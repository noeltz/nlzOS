"""Validate the official Tumbleweed repository identities."""

from repository_manager import RepositoryError, RepositoryRecord


OFFICIAL_REPOSITORIES = {
    "download.opensuse.org-oss": "http://download.opensuse.org/tumbleweed/repo/oss/",
    "download.opensuse.org-non-oss": "http://download.opensuse.org/tumbleweed/repo/non-oss/",
    "download.opensuse.org-tumbleweed": "http://download.opensuse.org/update/tumbleweed/",
}


def official_aliases(records: tuple[RepositoryRecord, ...]) -> tuple[str, ...]:
    mapping = {record.alias: record for record in records}
    aliases = []
    for alias, uri in OFFICIAL_REPOSITORIES.items():
        record = mapping.get(alias)
        if record is None or record.uri != uri or not record.enabled or not record.gpg_checked:
            raise RepositoryError(f"Expected enabled GPG-checked Tumbleweed repository is missing or changed: {alias}.")
        aliases.append(alias)
    official_uris = set(OFFICIAL_REPOSITORIES.values())
    aliases.extend(sorted(record.alias for record in records
                          if record.alias not in aliases and record.uri in official_uris
                          and record.enabled and record.gpg_checked))
    return tuple(aliases)
