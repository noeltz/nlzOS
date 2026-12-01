# nlzOS – Projektstatus und Vorarbeiten

**Stand vom 30. November 2026 · Bezugsfassung des Entwicklungsauftrags 1.60**

Der [Entwicklungsauftrag](openSUSE-Desktop-Entwicklungsauftrag.md) definiert den Umfang. Ein früherer Hostlauf installierte Base-RPMs und ONLYOFFICE und erreichte laut Projektinhaber Greeter, Niri, DMS und Dux Search. Dies ist historische Evidenz, keine Abnahme der neuen Policy oder des aktuellen Arbeitsstands. Realer VM-/Hostlauf und Prüfung der Änderungen stehen aus.

## Neue verbindliche Policy und aktueller Befund

- Ein funktionierendes Tumbleweed wird vorausgesetzt; Firmware-, Verschlüsselungs-, Btrfs-/Snapper- und Speicherlayout sind keine Installer-Baseline-Sperre. Ein Backup-/Rollback-Konzept bleibt Aufgabe des Nutzers.
- Einfache TOML-Konfiguration mit optionaler `profiles`-Liste; Base ist immer enthalten. Zypper zeigt den nativen interaktiven Plan; keine eigene Durchsetzung von Herkunft transitiver Pakete oder Entfernungsverbot. GPG-Prüfungen und Konfliktprüfungen bleiben bestehen.
- Dotfiles einmalig anwenden; erneute Übernahme nur explizit mit `--reapply-user-config`, vorher abweichende Dateien sichern. greetd-Start nur nach Bestätigung, Vorgabe Nein.
- Nach Rückmeldung des Projektinhabers vom 1. Dezember 2026 funktioniert der Stand auf dem Entwicklungslaptop. Eine saubere VM-Neuinstallation und die Wiederherstellung sind damit nicht abgenommen. Der Installer verwendet für neue Dotfile-Anwendungen den aktuellen Stand von `main` und protokolliert den verwendeten Commit.

Die folgenden früheren Entscheidungen und Arbeitsschritte gelten bei Widerspruch als **historisch/überholt**, insbesondere Baseline-Gates, automatische Dotfile-Neuanwendung und eigene Transaktionsbeschränkungen.

## Historische Entscheidungen (soweit nicht oben ersetzt)

- Am 30. November 2026 hat der Projektinhaber Secure Boot für optional erklärt (E-27). Der Laptop meldet Secure Boot deaktiviert; dies ist kein Preflight-Abbruchgrund. Firmwareänderungen bleiben unter seiner Kontrolle.

- Abschnitt 15a ist verabschiedet. Codex entwickelt lokal, führt isolierte Tests aus und wertet Befunde aus. Der Projektinhaber startet reale Installer- und erforderliche sudo-Aufrufe, bestätigt den Zypper-Plan und übernimmt GitHub-Pushes sowie Pages.
- Codex nutzt vorhandene automatische Prüfwege. Abschnitt 15 ordnet sie den Arbeitspaketen zu. Der lokale Übergabestand hält Arbeitsschritt, Gerätebefund, Sicherungen und Entscheidungen für die Fortsetzung fest.
- `zed` wird aus Tumbleweed bezogen und nur auf realer Hardware geprüft. Benutzer-Umgebungsvariablen liegen in `~/.config/environment.d/60-nlzos.conf`.
- Vor eigenen OBS-Paketen stehen freigegebene Dritt-OBS-RPMs. Quellen, erste Fingerabdrücke und Änderungen an der Vertrauensgrundlage werden vom Projektinhaber bestätigt. Packman bleibt standardmäßig deaktiviert. Brave Origin steht im gemeinsamen Base-Paketplan; Abhängigkeiten löst Zypper. Fehlende App-Theme-Vorlagen werden vermerkt.
- Dux-Integration folgt der stabilen Tumbleweed-RPM-Basis, dem Niri-gebundenen systemd-Start für DMS und Dux Search, dem paketierten Dux Greeter und der bestehenden Konfigurationshoheit von chezmoi. Duxinstall dient als Herstellerreferenz.
- Boot- und Idle-Werte sind Orientierung. Ein möglicher Idle-Lauf endet vor der regulären Sperre. Bei Messungen Host und Gast getrennt betrachten.

## Erhaltene Vorarbeiten

| Bereich | Befund |
|---|---|
| Umgebung | Der bisherige Arbeitsbereich war ein Spezifikationsarbeitsbereich ohne Tumbleweed-Zielinstallation. Ein früher isolierter Bash-Versuch auf Debian belegte den vorgesehenen Python-/`tomllib`-Fehlerpfad. |
| NET-ISO | Das in INST-01 bezeichnete versionierte Medium war mit SHA-256 und Signatur öffentlich gelistet. Der praktische Einsatz bleibt bis zu einer gegebenenfalls eingerichteten VM offen. |
| Paketquellen | Zypper installierte 561 neue RPMs (1,55 GiB, keine Entfernungen) aus den aktivierten Tumbleweed- und bestätigten Dux-Quellen. DMS 2.1.2, Dux Greeter 2.1.2, Dux Search 2.1.1, Niri 26.04, Quickshell 0.3.2 und Matugen 4.2.0 sind installiert. ONLYOFFICE ist als Flathub-Flatpak installiert. |
| DMS-Betrieb | Die DMS-Unit ist an Niri gebunden. greetd, Anmeldung, Niri, dunkler Greeter und DMS-Shell wurden praktisch bestätigt. Dux Search funktioniert laut Projektinhaber. Die DMS-Warnungen zu Power-Profiles-API, Drucker-Polkit-Helfer, cava und `XDG_MENU_PREFIX` werden mit Tumbleweed-Paketen bzw. Niri-Umgebungskonfiguration behoben. |
| Qt und Zed | DMS dokumentiert qtengine zur Übernahme der Palette in Qt-Anwendungen. Ein bereits freigegebener vorgefertigter Bezug für qtengine war in der Recherche nicht belegt. Für Zed ist eine vorhandene Matugen-JSON-Vorlage dokumentiert. Die konkrete DMS-Paketversion und die Live-Wirkung wurden bisher nicht praktisch geprüft. |
| Proton Pass CLI | Optionales persönliches Werkzeug. Nicht Teil des nlzOS-Basisumfangs; die Installation erfolgt auf ausdrücklichen Aufruf mit dem Proton-Installationsskript aus dem chezmoi-Dotfiles-Repository nach `~/.local/bin`. |

## Historische Vorarbeiten vor dem ersten Installerlauf

- Den Installer und seine isolierten Prüfungen entwickeln; den ersten realen Lauf startet der Projektinhaber.
- Die drei lokalen GitHub-Arbeitskopien und die vorhandene Noreply-Identität sind festgestellt. Zur Veröffentlichung richtet der Projektinhaber Pages aus `gh-pages` und `/(root)` ein. Das Paket-Repository und ein eigener OBS-Namensraum werden erst bei Paketbedarf für eigene Rezepte genutzt.
- Die Dux- und Brave-Schlüsselbindungen sind bestätigt und in `docs/sources.md` dokumentiert. Für Brave folgen die Paketauflösung und RPM-Signatur von `brave-origin`. Den Herkunftsnachweis für das direkt bezogene ONLYOFFICE-RPM prüfen.
- Der vorläufige Proton-Pass-CLI-Pin ist noch nicht installierbar. Nächster Schritt: Bezug und Prüfsumme des konkreten Binaries belegen, unabhängige Herstellerattestierung prüfen und den atomaren Austausch-/Wiederanlaufvertrag entwickeln. Die Manifest-Schemaerweiterung wurde in diesem Arbeitsschritt nicht erneut getestet.
- Die am 30. November 2026 ausgeführte Paketrecherche ergab erfolgreiche Dry-Runs für alle vier Profile. `scripts/ap-03-source-research.sh` wurde danach für die einzelnen Quellen ausgeführt. Es prüfte signierte Metadaten und nutzte temporäre Repo-Definitionen; der vollständige Bericht liegt außerhalb des Git-Repositories als `../ap-03-source-resolution.local.txt`. Die neueste Änderung zur Erkennung der unten genannten Konflikte ist noch nicht auf dem Host ausgeführt.
- Die detaillierten Dry-Runs wurden danach ausgeführt: DMS und Greeter ziehen das nach SRC-05 ausgeschlossene `quickshell-git` sowie das noch nicht zugeordnete Dux-Paket `cpptrace` nach. Das offizielle Quickshell-Capability wird durch `noctalia-qs` erfüllt und ist auf Eignung zu prüfen. Brave benötigt zusätzlich das nicht zugeordnete `brave-keyring`. Vor einer Installation sind diese Konflikte und Paketzuordnungen zu klären; RPM-Signaturen wurden nicht geprüft.
- Ein weiterer kombinierter Dry-Run mit ausdrücklich gewähltem stabilem Dux-`quickshell`, Dux-`matugen` und Tumbleweed-`libcpptrace1` löste DMS und Greeter ohne `quickshell-git` oder Dux-`cpptrace` auf. Der vollständige Installationsplan und die praktische Sitzung bleiben offen. Der Laptoplauf des partiellen Preflights bestätigte anschließend die Brave-Metadatensignatur. Die neu verbundene Auswertung der Boot-, Speicher- und Snapshot-Baseline ist isoliert geprüft; der vollständige Installer bleibt in Entwicklung.
- Der lokale chezmoi-Quellstand enthält erste Vorgaben für Niri, Sitzungsvariablen und Dux Search; `config/components.toml` erfasst diese Dateien vorläufig. Die Ziele wurden nicht angewendet. Dux Search darf erst nach Prüfung der Dateinamenindizierung aktiviert werden.
- `install/session_links.py` bereitet die Niri-Wants-Verknüpfungen für paketierte Benutzer-Units vor; Search setzt den Nachweis der reinen Dateinamenindizierung voraus. Der isolierte Baustein überschreibt keine Konflikte und startet keine Dienste. Paketbesitzprüfung, Sicherungsregel und Einbindung in das Sitzungsmodul stehen aus.
- Der Projektinhaber installierte `niri` 26.04 und `chezmoi` 2.74.1 für die Entwicklung. Die Niri-Grundkonfiguration wurde ohne die noch fehlenden DMS-Includes erfolgreich validiert; chezmoi renderte die Dateien in ein temporäres Ziel. `--module packages` zeigt jetzt den RPM-Istbestand und offene Anforderungen, führt aber noch keine Paketinstallation aus.
- Der Paketplaner erfasst Basis, gewählte Profile, detaillierte Quellen und direkte Artefakte gemeinsam. Die Integration in das Paketmodul ist vorbereitet; Quellauflösung und Transaktion sind noch nicht angeschlossen, das Manifest bleibt Entwurf. Für die erste Dotfile-Übernahme gibt es einen isoliert geprüften Sicherungsbaustein; Bootstrap-ID, Stapelablauf und Anwendung stehen noch aus.
- `install/zypper_transaction.py` ergänzt jetzt den nativen RPM-Schritt für bereits vollständig aufgelöste und quellengeprüfte Paketgruppen: nur fehlende, eindeutig geroutete Namen, Zypper-eigene Transaktionsbestätigung und anschließende RPM-Abfrage. Der CLI-Aufruf ist absichtlich noch gesperrt, bis Quell-/Abhängigkeitsauflösung, Manifestfreigabe und Laufstatus gekoppelt sind.
- `install/repository_manager.py` ergänzt die fehlende Quellenabgleichlogik: passende signaturgeprüfte Quellen werden aktualisiert, fehlende Quellen über Zypper hinzugefügt und Konflikte gesperrt. Es wurde noch nicht in den Modulablauf eingebunden.
- `install/package_resolver.py` liest exakte RPM-Anbieter aus der Zypper-XML-Schnittstelle und beschränkt gewöhnliche RPMs auf die festgelegten Tumbleweed-Repositories. `install/package_module.py` verbindet diesen Abgleich mit Quellzuordnung, verifiziertem Istbestand, isolierten optionalen Paketen und dem kombinierten Zypper-Plan. Die Manifest-Entwurfsmarkierung und fehlende Laufstatus-/Modulvoraussetzungen sperren den echten CLI-Aufruf weiterhin.
- Kitty startet per portablem Quellstand Zsh und bindet die von DMS erzeugten Theme-Dateien ein; ein erster Zsh-Start nutzt Completion und Starship. Vorschläge und Syntaxhervorhebung benötigen noch geprüfte Paketquellen. `--module user-config` ist mit dem Dotfile-Erstlauf verbunden: Er prüft den gebundenen sauberen Checkout, rendert paketabhängig ausgewählte Dateien, sichert Konflikte, wendet sie per chezmoi an und verifiziert den Zielzustand. Ein gesperrtes Journal hält die Bootstrap-ID für Wiederholungen fest. Der Ablauf wurde nur in temporären Testverzeichnissen ausgeführt. Das Paketmodul kann den Pflichtstand noch nicht bestätigen, das Komponentenmanifest ist Entwurf und eine Dotfile-Revision ist noch nicht gebunden; der echte Modulaufruf stoppt daher vor Änderungen. Eine abweichende `XDG_CONFIG_HOME` wird bis zur implementierten Zielzuordnung mit Diagnose gestoppt.

[Hersteller-Installation für openSUSE](https://duxlabs.dev/docs/dms/installation?distro=opensuse#opensuse--derivatives) · [DMS-Betrieb](https://duxlabs.dev/docs/dms/managing) · [Dux-Repo für openSUSE](https://duxlabs.dev/docs/repo/#opensuse) · [Dux Installer](https://duxlabs.dev/docs/duxinstall)

## Historisch notierte nächste Schritte (soweit nicht oben ersetzt)

- Vollständige AP-02-Preflight-Prüfung abschließen und auf dem Laptop erneut ausführen. Routine-Metadaten- und RPM-Signaturen prüft Zypper; der Installer setzt auf die Owner-bestätigte Quellenliste, GPG-aktivierte Repos und den sichtbaren nativen Key-Prompt. Host-Rerun und weitere Voraussetzungen bleiben ausstehend.
- Bestehende Testfehler triagieren und beheben, insbesondere veraltete Erwartungen zum Manifeststatus, Preflight-Meldungen und Installer-Grenzen, bevor die nächste systemändernde Modulstrecke erweitert wird.
- Paketlistenmodell wurde auf direkte Profileinträge vereinfacht; Brave Origin steht in Base. Als nächster Host-Schritt den tatsächlichen Zypper-Plan einschließlich transitive Abhängigkeiten und Scriptlets interaktiv prüfen und bestätigen.
- Bis zur expliziten Paketplan-Prüfung keine Repository-Key-Prompts bestätigen und keine Pakete installieren.
- Proton Pass CLI bleibt ein persönliches Opt-in: normaler Dotfile-Bootstrap schließt den Wrapper aus; `--include-personal-tools` legt nur den Wrapper ab und führt Proton-Installation nicht aus.
- Desktop-/Theme-Abdeckung, optionale Softwareprofile und AP-10-Update-/Wiederherstellungsabläufe nach AP-02 priorisiert fortsetzen; die bestätigten DMS-Integrationen und `XDG_MENU_PREFIX` sind bereits umgesetzt und nicht erneut als offen zu behandeln.
