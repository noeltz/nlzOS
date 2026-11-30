# nlzOS – Projektstatus und Vorarbeiten

**Stand vom 30. November 2026 · Bezugsfassung des Entwicklungsauftrags 1.59**

Der [Entwicklungsauftrag](openSUSE-Desktop-Entwicklungsauftrag.md) definiert den aktuellen Umfang. Die Umsetzung hat noch nicht begonnen. Der Projektinhaber stellt den minimal installierten Laptop bereit und startet Codex dort lokal. Codex entwickelt auf dem Laptop und kann später bei Bedarf eine VM für die Weiterentwicklung einrichten. Das separate Convertible ist für die spätere Alltagsnutzung vorgesehen.

## Geltende Entscheidungen

- Abschnitt 15a ist verabschiedet. Codex entwickelt lokal, führt isolierte Tests aus und wertet Befunde aus. Der Projektinhaber startet reale Installer- und erforderliche sudo-Aufrufe, bestätigt den Zypper-Plan und übernimmt GitHub-Pushes sowie Pages.
- Codex nutzt vorhandene automatische Prüfwege. Abschnitt 15 ordnet sie den Arbeitspaketen zu. Der lokale Übergabestand hält Arbeitsschritt, Gerätebefund, Sicherungen und Entscheidungen für die Fortsetzung fest.
- `zed` wird aus Tumbleweed bezogen und nur auf realer Hardware geprüft. Benutzer-Umgebungsvariablen liegen in `~/.config/environment.d/60-nlzos.conf`.
- Vor eigenen OBS-Paketen stehen freigegebene Dritt-OBS-RPMs. Quellen, erste Fingerabdrücke und Änderungen an der Vertrauensgrundlage werden vom Projektinhaber bestätigt. Packman bleibt standardmäßig deaktiviert. Brave Origin wird automatisch versucht und bei einem isolierten Fehler beim nächsten Paketabgleich erneut versucht. Fehlende App-Theme-Vorlagen werden vermerkt.
- Dux-Integration folgt der stabilen Tumbleweed-RPM-Basis, dem Niri-gebundenen systemd-Start für DMS und Dux Search, dem paketierten Dux Greeter und der bestehenden Konfigurationshoheit von chezmoi. Duxinstall dient als Herstellerreferenz.
- Boot- und Idle-Werte sind Orientierung. Ein möglicher Idle-Lauf endet vor der regulären Sperre. Bei Messungen Host und Gast getrennt betrachten.

## Erhaltene Vorarbeiten

| Bereich | Befund |
|---|---|
| Umgebung | Der bisherige Arbeitsbereich war ein Spezifikationsarbeitsbereich ohne Tumbleweed-Zielinstallation. Ein früher isolierter Bash-Versuch auf Debian belegte den vorgesehenen Python-/`tomllib`-Fehlerpfad. |
| NET-ISO | Das in INST-01 bezeichnete versionierte Medium war mit SHA-256 und Signatur öffentlich gelistet. Der praktische Einsatz bleibt bis zu einer gegebenenfalls eingerichteten VM offen. |
| Paketquellen | Die vier Dux-Dokumentationen wurden für Tumbleweed abgeglichen. Sie bestätigen die beiden stabilen OBS-Pfade und die dokumentierten Paket- und Dienstnamen. Der direkte Metadatenabruf in der Recherche war für die OBS-Repositories nicht durchgängig möglich. Vollständige Fingerabdrücke und der Resolver-Plan stehen für den Laptop nach SRC-02 und SRC-05 aus. Die Produktseite für `zed` war beim Abruf nicht zugänglich. Der öffentliche Tumbleweed-x86-64-Paketindex führt `zed` als RPM. Brave dokumentiert das Paket `brave-origin` im offiziellen RPM-Release-Repository für openSUSE. Die tatsächlichen Resolver- und Installationsbefunde am Zielsystem stehen aus. |
| DMS-Betrieb | Paketierte Units, Niri-Sitzungsbindung, DMS-Drop-ins, der feste Greeter und Zypper-Wartung sind spezifiziert. Der wirkliche Paketinhalt und der Sitzungsstart bleiben auf Tumbleweed zu prüfen. |
| Qt und Zed | DMS dokumentiert qtengine zur Übernahme der Palette in Qt-Anwendungen. Ein bereits freigegebener vorgefertigter Bezug für qtengine war in der Recherche nicht belegt. Für Zed ist eine vorhandene Matugen-JSON-Vorlage dokumentiert. Die konkrete DMS-Paketversion und die Live-Wirkung wurden bisher nicht praktisch geprüft. |
| Proton Pass CLI | Die frühere Herstellerliste führte Version 2.7.1 für Linux x86-64. Der damalige Hash war `3e9520fe79ab4698e03905c8bf0fff4889b3028975e832a5f801a9c82008b612`. Das war ein Metadatenbefund. Für die tatsächliche Auslieferung gilt die Vertrauensregel nach SRC-02. |

## Vor dem Start

- Den vorhandenen Tumbleweed-Laptop bereitstellen und Codex lokal starten.
- Den Bestand von `noeltz/nlzOS` und `noeltz/dotfiles` mit dem Projektinhaber abgleichen und die GitHub-Noreply-Identität lokal konfigurieren. Zur Veröffentlichung richtet der Projektinhaber Pages aus `gh-pages` und `/(root)` ein. Das dritte Repository und ein eigener OBS-Namensraum werden erst bei Paketbedarf benötigt.
- Vor Nutzung der Dux- und Brave-Repositories die vollständigen Fingerabdrücke am Zielstand prüfen und bestätigen lassen. Den Herkunftsnachweis für das direkt bezogene ONLYOFFICE-RPM prüfen. Die Paketauflösung und der Sitzungsstart stehen auf dem Entwicklungs-Laptop aus.

[Hersteller-Installation für openSUSE](https://duxlabs.dev/docs/dms/installation?distro=opensuse#opensuse--derivatives) · [DMS-Betrieb](https://duxlabs.dev/docs/dms/managing) · [Dux-Repo für openSUSE](https://duxlabs.dev/docs/repo/#opensuse) · [Dux Installer](https://duxlabs.dev/docs/duxinstall)
