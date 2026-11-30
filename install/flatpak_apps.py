"""Install the approved Flathub fallback application for ONLYOFFICE."""

import shutil
import subprocess
from typing import Callable


ONLYOFFICE_REF = "org.onlyoffice.desktopeditors"
FLATHUB_FILE = "https://dl.flathub.org/repo/flathub.flatpakrepo"
FLATHUB_REPO = "https://dl.flathub.org/repo/"


def install_onlyoffice(*, run: Callable = subprocess.run) -> tuple[bool, str]:
    flatpak = shutil.which("flatpak")
    if not flatpak:
        return False, "Flatpak is unavailable; ONLYOFFICE was not installed."

    def capture(*args: str):
        return run((flatpak, *args), capture_output=True, text=True, check=False)

    listed = capture("list", "--user", "--app", "--columns=application")
    if listed.returncode == 0 and ONLYOFFICE_REF in set(listed.stdout.splitlines()):
        return True, "ONLYOFFICE is already installed for this user."

    remotes = capture("remotes", "--user", "--columns=name,url")
    if remotes.returncode != 0:
        return False, "Could not inspect the user's Flatpak remotes."
    matching = [line.split() for line in remotes.stdout.splitlines()
                if line.split() and line.split()[0] == "flathub"]
    if matching and (len(matching) != 1 or len(matching[0]) != 2 or matching[0][1] != FLATHUB_REPO):
        return False, "The existing Flathub remote has a different URL; review it manually."
    if not matching:
        added = run((flatpak, "remote-add", "--user", "--if-not-exists", "flathub", FLATHUB_FILE),
                    check=False)
        if added.returncode != 0:
            return False, "Could not add the approved Flathub remote."

    installed = run((flatpak, "install", "--user", "flathub", ONLYOFFICE_REF), check=False)
    if installed.returncode != 0:
        return False, "Flathub did not install ONLYOFFICE."
    verified = capture("list", "--user", "--app", "--columns=application")
    if verified.returncode != 0 or ONLYOFFICE_REF not in set(verified.stdout.splitlines()):
        return False, "ONLYOFFICE did not verify after Flatpak installation."
    return True, "ONLYOFFICE installed and verified from Flathub."
