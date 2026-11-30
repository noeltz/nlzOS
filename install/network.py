"""Read-only network observations; reachability is not package-source trust."""

from dataclasses import dataclass
from typing import Callable, Iterable


@dataclass(frozen=True)
class NetworkEvidence:
    networkmanager_active: bool | None
    source_reachability: dict[str, bool | None]


def collect_network(runner: Callable, sources: Iterable, *, host_confirmed: bool) -> NetworkEvidence:
    """Check service state and HTTPS metadata endpoints without changing sources."""
    sources = tuple(sources)
    if not host_confirmed:
        return NetworkEvidence(None, {source.name: None for source in sources})
    result = runner(("systemctl", "is-active", "--quiet", "NetworkManager.service"))
    if result is None or result.returncode not in (0, 3):
        manager = None
    else:
        manager = result.returncode == 0
    reachable = {}
    for source in sources:
        base_url = source.base_url.replace("$basearch", "x86_64") if source.name == "brave-origin" else source.base_url
        url = base_url + "/repodata/repomd.xml"
        response = runner(("curl", "--fail", "--silent", "--show-error", "--head", "--location",
                           "--proto", "=https", "--proto-redir", "=https",
                           "--connect-timeout", "4", "--max-time", "8", "--", url))
        reachable[source.name] = None if response is None else response.returncode == 0
    return NetworkEvidence(manager, reachable)
