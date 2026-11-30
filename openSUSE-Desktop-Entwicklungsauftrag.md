# nlzOS – Entwicklungs- und Betriebsauftrag für den openSUSE-Tumbleweed-Desktop

**Fassung 1.60 · 30. November 2026 · Entwicklungsauftrag für Projektinhaber und Codex**

**Projektstatus · Umsetzungsphase.** Codex arbeitet lokal auf dem vorhandenen Tumbleweed-Laptop. Sobald dort ein brauchbarer Stand läuft, kann Codex auf demselben Gerät das KVM-Labor für die Weiterentwicklung einrichten. Der Projektinhaber erprobt das separate Convertible später im Alltag. Codex arbeitet nach Abschnitt 15a. Der Projektinhaber führt die interaktiven Installerläufe aus. Codex prüft die Ergebnisse mit den vorhandenen Mitteln nach Abschnitt 16. Der bisherige Stand steht im [Projektstatus](nlzOS-Projektstatus.md).

nlzOS richtet auf einem vorhandenen openSUSE Tumbleweed x86-64 einen schlanken Wayland-Desktop für den täglichen Einsatz ein. Primärer Nutzer ist der Projektinhaber, der dieselbe Arbeitsumgebung auf seinem Convertible und weiteren Geräten verwenden möchte. Die Einrichtung ist erfolgreich, wenn vom Terminal aus ein reproduzierbar installierter Niri/DMS-Desktop mit Maus und Tastatur bedienbar ist, die Basis-Apps startet, vorhandene Theme-Integrationen bei einem Wallpaper-Wechsel live nutzt und sich nach einem fehlerhaften Systemupdate aus einem Btrfs-Snapshot wiederherstellen lässt. Zielwerte zur Orientierung und der reduzierte Prüfumfang stehen in Abschnitt 2, 6 und 16.

## 1. Geltungsbereich und Verbindlichkeit

Codex nennt in der Übergabe die tatsächlich verwendete Geräte-, Firmware- und Treiberkombination. Beobachtungen auf anderer Hardware können später ergänzt werden.

- **Pflicht** bezeichnet den vorgesehenen Funktionsumfang. **Bedingt** gilt bei der jeweiligen technischen Voraussetzung oder Profilwahl. **Optional** ist eine Ergänzung. Ob eine Funktion automatisch geprüft werden konnte, hält Codex getrennt fest.
- Entwicklung auf dem vorhandenen Tumbleweed-Laptop in einer lokalen Codex-Sitzung. Codex kann später eine VM auf diesem Gerät anlegen. Das separate Intel-Core-i7-Convertible mit Touch und Fingerabdrucksensor dient der späteren praktischen Nutzung durch den Projektinhaber. Zusätzliche Prüfgeräte, Prüfdaten und Messmittel werden nicht bereitgestellt.
- Zielprofile sind Desktop, Laptop, Convertible und VM. Der unterstützte Bootpfad folgt INST-01. Angaben zu Intel, AMD, NVIDIA und Hybridgrafik gelten jeweils für das tatsächlich beobachtete System gemäß HW-06.
- Codex behebt reproduzierbare Fehler im vorgesehenen Funktionsumfang. Fehlt eine geeignete App-Theme-Vorlage, erfasst Codex den Befund gemäß Abschnitt 8. Brave Origin wird gemäß SRC-01 automatisch versucht und bleibt bei einem isolierten Fehler nachholbar. Wesentliche Änderungen nach Abschnitt 15a.9 entscheidet der Projektinhaber.
- Vorgesehener GitHub-Namensraum ist `noeltz`. [`noeltz/nlzOS`](https://github.com/noeltz/nlzOS) enthält Installer und Integration. [`noeltz/dotfiles`](https://github.com/noeltz/dotfiles) enthält den zentralen chezmoi-Quellstand. [`noeltz/nlzOS-packages`](https://github.com/noeltz/nlzOS-packages) bleibt für eigene Paketrezepte reserviert, falls der gezielte Dritt-OBS-Bezug nach SRC-04 fehlt.
- **Außerhalb des Auftrags** liegen ein eigenes Installations-ISO, automatische Partitionierung oder Bootloader-Migration, automatische Bare-Metal-Wiederherstellung, ein eigener Desktop-Shell-Fork sowie automatische Veröffentlichung persönlicher Dotfiles. Die Repositories liefern Installer, Konfiguration, erforderliche Skripte, eine Betriebsanleitung und eine kurze Liste der durchgeführten Prüfungen.

## 2. Nutzung, Sprache und messbare Zielwerte

Sprache, Tastatur und Reaktionsfähigkeit folgen den folgenden Vorgaben. Leistungsmessungen sind freiwillige automatische Orientierungswerte gemäß Abschnitt 6.

### Sprache und Tastatur

Systemdefault ist `LANG=en_US.UTF-8`. Installer stellt die Locale bereit und entfernt widersprechende projektverwaltete Sprachvorgaben. Systemdienste, Sitzung und mitgelieferte grafische Anwendungen verwenden Englisch, einschließlich benötigter englischer Sprachressourcen. Zeitzone bleibt die des Zielgeräts. Grafische Eingabe verwendet das XKB-Layout `de` mit Variante `nodeadkeys` im Greeter, in Niri und bei gesperrter Sitzung. Die Linux-Textkonsole erhält die auf dem installierten Tumbleweed verfügbare äquivalente Belegung, bevorzugt `de-latin1-nodeadkeys`. Codex prüft, ob die Belegung auf dem Zielsystem vorhanden ist, und hält den tatsächlich gesetzten Namen fest. Die praktische Bedienung beobachtet der Projektinhaber im Alltag. Z/Y, ä/ö/ü, ß und AltGr+Q müssen die erwarteten Zeichen erzeugen. Die Zirkumflex-Taste gefolgt von a muss sofort das Zirkumflexzeichen und anschließend ein separates a ergeben.

### Startzeit und Interaktivität

Lokaler Login und Terminal sollen auch bei getrenntem Netzwerk verfügbar sein. Orientierungswerte sind 20 Sekunden vom Kernelstart bis zur bedienbaren Anmeldung und 5 Sekunden von der Anmeldebestätigung bis zum bedienbaren Terminal. Codex dokumentiert diese Intervalle nur, wenn beide Endpunkte mit bereits vorhandenen Zeitmarken zuverlässig erfassbar sind. `systemd-analyze` liefert gegebenenfalls diagnostische Bootwerte. Diese ersetzen die beiden Endpunkte nicht. Video, Stoppuhr, externe Stempel und eine feste Messserie sind nicht vorgesehen.

### Geräteerkennung und Profiltests

Priorität hat ein gültiger expliziter Profil-Override, danach gilt HW-01. Overrides können das gewünschte Profil setzen. Das Vorhandensein physischer Fähigkeiten wird getrennt geprüft. Codex kann für die Profilwahl selbst kleine synthetische Eingaben erzeugen.

| Eingang | Erwartete Einstufung | Vorgesehenes Verhalten |
|---|---|---|
| Workstation ohne Deckel, mit externer USB-Stromversorgung oder UPS | Desktop | Kein Notebook-Deckelmenü. Externe Ausgänge werden normal erkannt. |
| Notebook mit integriertem Display und Deckel ohne Tabletmodus | Laptop | Netz-/Akkuprofile gemäß D07. Native Deckelaktion gemäß Abschnitt 7 beobachten. |
| Convertible mit Touchscreen und Convertible-Gehäusetyp oder Tabletmodus-Ereignis | Convertible | Touch, Lage, Tabletmodus und Fingerabdruck je nach nativer Fähigkeit anbieten. Nichterkannter Fingerabdruckscanner darf Touch nicht beeinflussen. |
| Erkannter Hypervisor mit virtuellem Display und weitergereichtem USB-Gerät | VM | Passende Gastintegration bereitstellen. Bildschirmauflösung nach Größenänderung übernehmen, sofern vom virtuellen Grafikgerät unterstützt. USB-Fähigkeit separat erkennen. |
| Unbekannter Gehäusetyp, ohne Deckel, Akku oder Virtualisierungsmerkmal | Desktop als Fallback | Warnung mit Auswahlgrund, bedienbare Grundsitzung, Datei-Override wirksam. |

Das Bootinventar folgt den tatsächlich vorhandenen Geräteereignissen. Ein während ausgeschalteter Maschine entferntes Gerät darf nach dem nächsten Start keine veraltete Bedienaktion hinterlassen. Doppelte Hotplug-Ereignisse ergeben nur einen aktiven Eintrag. Fehler eines einzelnen Geräts lassen die übrigen erkannten Geräte bedienbar. Physische Treiber-, Sensor- und Resume-Freigaben gelten nur für die tatsächlich getesteten Geräte.

### Live-Theming im Alltag

Eine vorhandene, passende Integration übernimmt zwei verschiedene Wallpaper-Paletten im gleichen Hell-/Dunkelmodus in der laufenden Oberfläche. Inhalte und offene Benutzereingaben bleiben erhalten. Codex prüft erzeugte Dateien und nachweisbare Reloads automatisch, soweit möglich. Der Projektinhaber beurteilt die sichtbare Wirkung und Allround-Funktionen später bei der Nutzung. Fehlende App-Vorlagen werden nach Abschnitt 8 erfasst.

## 3. Architektur und Repository

Öffentliche Projektnamen sind `nlzOS` für den Desktop und `nlz` für die installierte Kommandozeile. Benutzer rufen eigene Werkzeuge über `nlz <subcommand>` auf. `nlz --help` listet die verfügbaren Unterbefehle. Der Bootstrap läuft bereits vor Installation der CLI. Distributionsspezifische Paket- und Systemaktionen liegen in `nlzOS`. Das öffentliche Repository `dotfiles` enthält portable Benutzerkonfiguration und verwendet bei plattformspezifischen Einstellungen bedingte Templates. Auf anderen Distributionen kann es unabhängig mit `chezmoi init noeltz` initialisiert werden. Der nlzOS-Bootstrap wendet die vereinbarten Prüf- und Sicherungsregeln vor der ersten Übernahme an. [chezmoi – init](https://www.chezmoi.io/reference/commands/init/)


Das Komponentenmanifest ordnet jeder verwalteten Datei ihren Schreiber, Geltungsbereich (System oder Nutzer), Installationsmodus (vollständige Projektdatei, initialer Standardwert oder native Integration) und Laufzeitbesitzer zu. Diese Zuordnung steuert auch Konfliktbehandlung und Wiederanlauf.

| Bereich | Verantwortlicher Prozess oder Komponente | Schnittstellen und Besitz |
|---|---|---|
| Grafische Sitzung | Niri, DMS, XWayland bei Bedarf | Start über `niri-session` mit systemd-Benutzerumgebung. Paketiertes `dms.service` an Niri binden, siehe DESK-06. DMS ist einziger Shell-Anbieter für Panel, Benachrichtigungen, Zwischenablage, OSD und Controls. |
| Hardware | Distribution, udev, UPower, logind, NetworkManager, PipeWire/WirePlumber, BlueZ | Native Events und APIs. Kleine Benutzerdienste nur für fehlende Koordination. |
| Theme | DMS, Matugen und App-Adapter | Registry, Templates und Adapter im Repo. Pro Datei genau ein aktiver Schreiber. DMS-eigene und projektseitige Theme-Pfade haben einen eindeutig dokumentierten Besitzer. |
| Anmeldung und Sperre | greetd, Dux Greeter, DMS-Sperre, PAM, GNOME Keyring | Passwort-Fallback. Feste dunkle Login-Palette aus einer root-eigenen Projektkonfiguration gemäß SEC-03. |
| Portale | XDG-Portale für Niri | GNOME für ScreenCast, KDE für FileChooser, GTK als allgemeines Fallback, GNOME Keyring für den Secret-Dienst. Je Schnittstelle genau ein Standardanbieter. |
| Wartung | Zypper, Snapper, systemd-boot mit sdbootutil, Flatpak, rsync | Native Pakettransaktionen und Dateisystemverfahren, zentraler manueller Update-Aufruf. |
| Benutzereinstellungen | Zentrales TOML, native Konfigurationen, manueller Git-Sync | Native Einstellungen bleiben im jeweiligen Format. TOML steuert eigene Komponenten. |

Repository-Struktur:

```text
install/              Entry point, modules, install configuration schema
packages/             Package manifest, source definitions, evidence
config/               User defaults, schema, ownership and sync allowlists
hardware/profiles/     Desktop, laptop and convertible profiles
compositor/ shell/     Niri and DMS defaults and native integration
themes/templates/     Matugen templates
themes/adapters/      Bash application adapters and their registry
applications/         Managed application defaults
services/system/      System integration and narrowly scoped privileges
services/user/        Session-bound user services
scripts/              Config, updates and maintenance entry points
docs/                 Installation, operation, architecture and acceptance
assets/               Wallpaper, licenses and checksums
```

Sämtliche nlzOS-Eigenentwicklungen laufen direkt als interpretierte Skripte. Bash für Bootstrap, CLI und Theme-Adapter, Python 3 mit Standardbibliothek für strukturierte Daten und komplexere Validierung. Installation und Ausführung müssen ohne Compiler, Build-Schritt oder Installation zusätzlicher Sprachpakete auskommen. Eine bereits vorhandene geeignete Schnittstelle oder ein ohnehin benötigtes Programm hat Vorrang vor einer zusätzlichen Laufzeitabhängigkeit. Das Paketmanifest nennt für jede direkte Abhängigkeit den benötigenden Bestandteil. Externe Komponenten als Abhängigkeiten installieren. Upstream-DMS unverändert konfigurieren. Eine kleine Integration ist zulässig, wenn native Schnittstellen nachweislich fehlen und der konkrete Ansatz freigegeben wurde. Systemd-Benutzerdienste an die grafische Sitzung binden, projektseitig ohne automatischen Neustart. Eigene Integrationen reagieren auf native Ereignisse, bestätigte Aktionen und einmalige Initialisierung. Upstream-eigene Abfragen und automatische Reloads im Betriebsbericht erfassen. Projektseitige Protokollierung ins Journal, Installationsausgabe im Terminal. Keine zweite Debug-Oberfläche. Originalcode MIT, Drittanbieter behalten ihre Lizenz, Start-Wallpaper CC0 1.0. Für benötigte Upstream-Komponenten ist der Paketbuild im OBS nach SRC-04 vorgesehen. Installation und Betrieb beziehen fertige RPMs. Entwicklungsrepository mit `main`, ohne Git-Submodule und ohne Pflicht zu Release-Tags.

### Umgebungsvariablen der Sitzung

**CONF-06 · Pflicht.** Projektverwaltete Benutzer-Umgebungsvariablen stehen im chezmoi-Quellstand für `~/.config/environment.d/60-nlzos.conf` beziehungsweise den entsprechenden Pfad unter `$XDG_CONFIG_HOME`. Das Format ist je Zeile `NAME=WERT` gemäß systemd `environment.d`. Als Wayland-Standard gilt `QT_QPA_PLATFORM=wayland`. Für Electron-Versionen, die den dokumentierten Hinweis auswerten, gilt `ELECTRON_OZONE_PLATFORM_HINT=auto`. Den Qt-Theme-Wert nach THEME-05 setzen. Eine von duxinstall erzeugte `90-dms.conf` mit kollidierenden Werten beim ersten Bootstrap nach der Sicherungsregel behandeln. Ausschließlich die überlappenden Definitionen aus der alten Datei entfernen. Sonstige Einträge erhalten. Niri-KDL, Anwendungsstarter und Benutzer-Units führen dafür keine parallelen projektverwalteten Definitionen. Die üblichen systemweiten Distributionswerte und durch die laufende Sitzung erzeugte Werte wie `WAYLAND_DISPLAY` bleiben an ihren nativen Stellen. Eine neue Sitzung übernimmt die geänderten Werte. Codex kann mit `systemctl --user show-environment` und dem Startpfad der betroffenen Anwendung prüfen, ob die Werte ankommen. [systemd – environment.d](https://www.freedesktop.org/software/systemd/man/latest/environment.d.html) · [Niri – Sitzungsstart](https://github.com/niri-wm/niri/blob/main/resources/niri-session)

## 4. Installation und Paketmanifest

Das Installationsjournal für abgeschlossene Schritte im Installationsstate enthält Zielbenutzer, Projektrevision und ausgewählte Module. Bei geänderter Revision sind die Prüfmerkmale des neu aufgerufenen Stands maßgeblich. Der erste Start benötigt vor dem Basisupdate eine funktionierende native Paket-Snapshot-Integration gemäß Abschnitt 14. Fehlt sie, meldet der Preflight die fehlende Voraussetzung vor der bestätigungspflichtigen Transaktion. Eine unterbrochene Pakettransaktion gilt erst nach erfolgreicher Zustandsprüfung als abgeschlossen.

1. Einstieg ist die Anmeldung als vorhandener normaler Benutzer auf einer bereits bootfähigen openSUSE-Tumbleweed-Minimalinstallation für x86-64. Der Projektinhaber stellt die vorhandene Tumbleweed-Minimalinstallation gemäß INST-01 bereit. Der Projektinstaller beginnt im laufenden System. Vorbedingungen sind Internetzugang und die Möglichkeit, die benötigten Systemaktionen zu autorisieren. Firmware und Hardware nach tatsächlich erkannten Fähigkeiten behandeln. Das Bootprofil und die native Snapshot-Integration nach Abschnitt 12 erfassen.
2. Der Preflight prüft Firmware, aktiven Bootloader und den Speicherzustand gemäß INST-01 und erfasst den optionalen Secure-Boot-Status. Abweichungen von den Pflichtmerkmalen ergeben Exit `3` vor schreibenden Installationsschritten. Die englische Meldung enthält das Merkmal, Istwert und Sollwert sowie den Hinweis auf die vorgelagerte Basisinstallation.
3. Der öffentliche Einstieg per `i` lädt den geprüften Projektstand und startet den lokalen Installer. Im Repository `nlzOS` richtet `bash install/install.sh` die vollständige Allround-Basis mit den ausgelieferten Standardwerten für den aufrufenden normalen Benutzer ein. Mit `--config PATH` kann eine Eingabedatei übergeben werden. `--module NAME` wiederholt genau das angegebene Modul nach Prüfung seiner Voraussetzungen. Zielbenutzer ist der aufrufende normale Benutzer. Privilegierte Teilschritte laufen über `sudo`. Auf dem Entwicklungs-Laptop startet der Projektinhaber den realen Lauf im eigenen Terminal gemäß Abschnitt 15a. Eingabedatei vollständig validieren, bevor Änderungen erfolgen. Shell der grafischen Sitzung und sämtliche Benutzerprozesse laufen als Zielnutzer. Privilegierte Installationsschritte verwenden klar begrenzte Systemaktionen.
4. Module in dieser Reihenfolge ausführen. `preflight`, `base-update`, `repositories`, `platform`, `packages`, `system`, `user-config`, `session`, `verify`. `preflight` prüft Plattform, Layout, Zielnutzer, Paketmanagerzustand, Internet und geplante Quellen. `session` aktiviert den Greeter erst nach erfolgreicher Validierung der Sitzungs- und PAM-Konfiguration. Module melden Namen, Ergebnis und nächste Fehlerstelle. Eine aktive Installation pro Host.
5. Die Konfliktregel für Installationsdateien nach Dateibesitz und Bootstrap-Status anwenden. Installationsstate unter `/var/lib/nlz/install-state.json` führt pro Modul Abschlussstatus und Verifikationsmerkmale. Vor Überspringen eines abgeschlossenen Moduls die Merkmale gegen den tatsächlichen Zustand prüfen. Bei einem vorübergehenden Downloadfehler gilt die interaktive Wiederaufnahme. Ein endgültiger Installationsfehler beendet den Lauf gemäß Modulvertrag. Für einen isolierten `pass-cli`-Fehler gilt der Fortsetzungspfad nach E-12. Wiederholung ergänzt fehlende Bestandteile und führt die Verifikation erneut aus. Weicht eine vorhandene Zieldatei von der im Installationsmanifest dafür vorgesehenen vollständigen Projektdatei ab, gilt bei Erstinstallation, Profilinstallation und Wiederanlauf die Konfliktregel unten.
6. Partitionierung, Formatierung, Bootloader und Dateisystemkonfiguration liegen in der vorgelagerten Basisinstallation. Fehlende unterstützbare Peripherie meldet der Installer als Warnung. Eine fehlende zwingende Softwareabhängigkeit stoppt die Installation. Die unabhängig nachholbare Pflichtkomponente `pass-cli` folgt E-12. Kein separater Preview-, Repair- oder Uninstall-Modus. Das Runbook enthält manuelle Entfernung anhand der Eigentümerliste und Wiederherstellung anhand der Sicherungen.
7. Erster Login ist ohne Einrichtungsassistent vollständig. Die Zeitzone der Basisinstallation bleibt erhalten. Systemsprache und Tastatur werden bei der Erstinstallation explizit nach Abschnitt 2 gesetzt. Automatische Erkennung und Anordnung der Ausgaben, statisches Start-Wallpaper und Dunkelmodus aktiv.

8. Nach vollständigem Abschluss von `verify` oder bei ausschließlich offenem `pass-cli` erscheint eine kurze englische Zusammenfassung mit Installationsergebnis, gegebenenfalls Hardwarehinweisen und dem nächsten Schritt. Ist ein Neustart erforderlich, den Grund und die Empfehlung anzeigen. Den Zeitpunkt bestimmt der Nutzer. Kann die Sitzung sofort starten, in einem interaktiven Terminal „Start graphical login now? [y/N]“ anbieten. Nur nach ausdrücklichem Ja den konfigurierten Greeter starten. Bei Nein, Enter oder nichtinteraktivem Aufruf zur Shell zurückkehren und den manuellen Startbefehl anzeigen. Der Rückgabewert folgt dem abschließenden Installationsbefund nach INST-03. Bei unklarem Neustartbedarf den Status als unbekannt melden und einen Neustart empfehlen. Ein Installationsfehler führt zum bestehenden Fehler- und Wiederanlaufpfad.

### Referenzrezept und Voraussetzungen

**INST-01 · Pflicht.** Der Projektinhaber übergibt den realen Laptop mit bereits bootfähiger openSUSE-Tumbleweed-Minimalinstallation. Codex erfasst und prüft auf diesem Laptop den vorhandenen Zustand gegen das Basisrezept. Eine erneute Basisinstallation gehört nicht zum Start von AP-01. Das vollständige Medienrezept gilt für die spätere frische Referenz-VM und bei Bedarf für die vom Projektinhaber bereitgestellte Hardware. Gerätemodell, Firmware und installierten Tumbleweed-Stand je Ziel im Prüfprotokoll erfassen. Für den bereits installierten Laptop das Installationsmedium erfassen, sofern bekannt. VM-Ausstattung und Ablauf stehen in LAB-01.

1. Das offizielle [NET-ISO für x86-64, Snapshot 20261126](https://download.opensuse.org/tumbleweed/iso/openSUSE-Tumbleweed-NET-x86_64-Snapshot20261126-Media.iso) für die frische Referenz-VM verwenden, wenn sie für die Weiterentwicklung eingerichtet wird. Für den bereitgestellten Laptop ist der vorhandene, gegen die Sollmerkmale geprüfte Stand maßgeblich. Erwarteter SHA-256 laut [openSUSE-Dateiinformation](https://download.opensuse.org/tumbleweed/iso/openSUSE-Tumbleweed-NET-x86_64-Snapshot20261126-Media.iso.mirrorlist) ist `5a08a373c3c00cf6d42ed6189d3eb4ad964f8767f4525378f6b37a7de831e232`. Die [Prüfsummendatei](https://download.opensuse.org/tumbleweed/iso/openSUSE-Tumbleweed-NET-x86_64-Snapshot20261126-Media.iso.sha256) anhand ihrer [Signatur](https://download.opensuse.org/tumbleweed/iso/openSUSE-Tumbleweed-NET-x86_64-Snapshot20261126-Media.iso.sha256.asc) und des [offiziellen openSUSE-Signaturschlüssels](https://get.opensuse.org/tumbleweed/) mit dem Fingerabdruck `AD48 5664 E901 B867 051A B15F 35A2 F86E 29B7 00A4` prüfen. Anschließend das ISO gegen die signierte Prüfsumme prüfen. ISO-URL, tatsächlichen Prüfbefund und den nach der Netzinstallation installierten Tumbleweed-Stand getrennt erfassen. Steht das versionierte Medium nicht zur Verfügung, schlägt die Prüfung fehl oder lässt sich damit kein passender Gast installieren, gilt die manuelle Gastbereitstellung nach LAB-01.
2. Das Medium im x86-64-UEFI-Modus starten. Secure Boot kann aktiviert oder deaktiviert sein; die Wahl und Konfiguration liegen beim Projektinhaber. Im Distributionsinstaller die Textrolle (`Server (Text Mode)`) auswählen. systemd-boot und die native openSUSE-Integration mit `sdbootutil` verwenden. Einen normalen lokalen Benutzer mit `sudo`-Berechtigung einrichten und NetworkManager mit funktionsfähigem DNS und HTTPS bereitstellen.
3. Den vollständigen unverschlüsselten Standard-Partitionierungsvorschlag des Tumbleweed-Installers übernehmen. Das gilt für Partitionstabelle, Partitionen, Größen, Dateisysteme, Subvolumes, Mount- und Kompressionsoptionen, Platzierung von `/home` und Einrichtung von Swap. `/` verwendet Btrfs mit der nativen Snapper- und Bootintegration. Bereinigung, Timeline und Aufbewahrung folgen den Distributionswerten. Den Installervorschlag und das tatsächlich erzeugte Layout dokumentieren. Codex übernimmt den Ergebniszustand ohne projektbedingte Speicheränderungen. Ein Standardvorschlag ohne Swap ist zulässig.
4. Den Schutz- und Firewall-Zustand der openSUSE-Basisinstallation gemäß SEC-02 und E-16 übernehmen. Das Basissystem regulär neu starten und die nachstehenden Prüfungen vor dem nlzOS-Einstieg ausführen.

| Prüfbefehl nach dem Neustart | Erwarteter Nachweis |
|---|---|
| `uname -m`, `test -d /sys/firmware/efi`, `sudo bootctl status` | `x86_64`, gestartetes UEFI-System und systemd-boot unter dem aktiven Bootloader. Ein lediglich installierter systemd-boot genügt nicht. Secure Boot ist optional; seinen tatsächlichen Status erfassen. |
| `findmnt -T / -o TARGET,UUID,FSTYPE,FSROOT,OPTIONS`, entsprechend für `/home` und `/.snapshots`. Ergänzend `sudo btrfs subvolume get-default /`. | `/` verwendet Btrfs und der reguläre Start entspricht dem Btrfs-Default. `/.snapshots` nutzt das native Snapshot-Subvolume. Einhängungen, Subvolume-Pfade und Mount-Optionen als Distributionswerte protokollieren. Die konkrete Platzierung von `/home` ist ein Inventarwert. Die Platzierung von Home für den vorgesehenen Root-Rollback dokumentieren. |
| `lsblk -o NAME,SIZE,FSTYPE,TYPE,MOUNTPOINTS`, `swapon --show` | Die System- und Home-Datenträger einschließlich vorhandenem persistentem System-Swap sind unverschlüsselt. Die Elternkette der verwendeten Geräte enthält kein LUKS oder sonstiges dm-crypt. Swap-Geräte oder -Dateien, Typ, Größe und Priorität dokumentieren. Eine leere Swap-Liste ist ein gültiger Inventarbefund. |
| `sudo snapper list-configs`, `sudo snapper -c root get-config`, `sudo snapper -c root list`, `sudo sdbootutil list-entries` | Die native Konfiguration `root` verwaltet `/` und ist mit sdbootutil verbunden. Native Snapper-Werte und Einträge protokollieren. Der aktive Root-Stand ist in systemd-boot erkennbar. Snapshot-Start und dauerhafte Übernahme im Runbook beschreiben. |
| Firewall-Zustand nach SEC-02 | Die aktive Firewall und ihren Zustand vor und nach der Installation feststellen. Der Zustand entspricht der openSUSE-Basisinstallation. |

AP-01 dokumentiert die im Medium sichtbaren Auswahlen und die tatsächlich erhaltenen Werte. Ein abweichendes Pflichtmerkmal ist ein Prüfungsbefund zur Referenzbasis und ist vor einem schreibenden Installerlauf durch Rückfrage nach R-01 zu klären. Partitionen, Größen, Home-Einhängung, Swap und die übrigen nativen Speicherwerte dürfen zwischen Entwicklungs-Laptop, Convertible und Referenz-VM abweichen. Der Preflight prüft Btrfs-Root, native Snapshot-Integration und fehlende Datenträgerverschlüsselung. Form, Größe oder Fehlen von Swap und die konkrete Platzierung von Home sind keine eigenen Abbruchkriterien. [openSUSE – Btrfs und Snapper](https://doc.opensuse.org/documentation/tumbleweed/updating_upgrading_reverting/) · [sdbootutil – Architektur](https://github.com/openSUSE/sdbootutil/blob/main/ARCHITECTURE.md)

Vor dem Einzeiler müssen Bash, curl und nutzbares HTTPS verfügbar sein. Vor `install.sh` sind zusätzlich Python 3.11 oder neuer mit importierbarem `tomllib`, `sudo`, Zypper/RPM, systemd, Btrfs- und Snapper-Werkzeuge sowie ein aktiver NetworkManager erforderlich. Fehlende Werkzeuge in AP-01 aus regulären Tumbleweed-Quellen vorsehen. Codex erfasst sie im Basisrezept und bereitet den vom Projektinhaber auszuführenden Aufruf vor. Vor dem ersten schreibenden Installationsschritt Identität, Test der vorgesehenen Privilegierung, Netzstatus, Layout und Paketmanager prüfen. Polkit und der DMS-Agent sind Lieferbestandteile der Sitzung und werden vor ihrer Aktivierung geprüft. [Python – tomllib](https://docs.python.org/3/library/tomllib.html)

Der Bash-Einstieg von `install.sh` prüft Python vor dem Parsen der TOML-Datei und vor jeder privilegierten Aktion oder Änderung am Zielsystem. Dazu `python3` im PATH auflösen, Mindestversion 3.11 prüfen und `tomllib` importieren. Ein fehlender, nicht ausführbarer oder ungeeigneter Interpreter ergibt Exit `3` und einen englischen Hinweis, Python mit TOML-Unterstützung aus den offiziellen Tumbleweed-Quellen bereitzustellen und denselben Aufruf zu wiederholen. Dieser Fehlerpfad braucht nur Bash. Der Installer installiert dabei keinen Interpreter.

### Schema der Installationsdatei

**INST-02 · Pflicht.** `install.sh` verwendet ohne `--config` die Standardwerte. Mit `--config PATH` muss eine lesbare TOML-Datei nach folgendem Schema vorliegen. Alle Werte sind skalare TOML-Werte auf oberster Ebene. Doppelte oder unbekannte Schlüssel, zusätzliche Tabellen, falsche Typen und unbekannte Schemaversionen ergeben Eingabefehler vor Änderungen. Boolesche Werte werden ausschließlich als TOML-Boolean akzeptiert.

| Schlüssel | Typ | Vorgabe |
|---|---|---|
| `schema_version` | Integer | In bereitgestellten Dateien Pflicht. Wert `1`. |
| `user` | String | Optional, standardmäßig Loginname der realen UID des Prozesses. Wenn angegeben exakt derselbe vorhandene Benutzer. Direkter Root-Aufruf und Installationen für andere Konten ergeben Fehler. |
| `packman_essentials` | Boolean | Standard `false`. Bei `true` dürfen ausschließlich die nach E-26 geprüfte Quelle und die dort freigegebenen Codec-Pakete verwendet werden. Fehlt die Freigabe, bleibt Packman gesperrt und der Installer meldet den Befund. |
| `flatpak_fallback` | Boolean | Standard `true`. Gibt ausschließlich die ausdrücklich im Projektmanifest freigegebenen Flatpak-Ersatzwege nach E-13 frei. Bei `false` wählt der Installer keinen Flatpak-Ersatzweg. Ist dadurch ein Pflichtpaket nicht erfüllbar, nennt der Paketplan die offene Abhängigkeit. |

```toml
schema_version = 1
packman_essentials = false
flatpak_fallback = true
```

### Modulverträge und Rückgabewerte

**INST-03 · Pflicht.** Jedes Modul erhält validierte Eingabe, aufgelöste Ziel-UID und Projektrevision. Es prüft Voraussetzungen, wendet die eigenen Änderungen an und markiert seinen Status erst nach einem erfolgreichen Soll-Ist-Abgleich. Der Einzelmodulaufruf prüft die Voraussetzungen desselben Vertrags.

| Modul | Verantwortung und Voraussetzung | Erfolgskriterium |
|---|---|---|
| `preflight` | Basisrezept, Installer-Config, Zielkonto, Boot- und Snapshot-Integration, Rechte und Erreichbarkeit prüfen | Voraussetzungen oder konkrete Abweichungen sichtbar |
| `base-update` | Geprüften Plan auf bestehenden Basisquellen anzeigen und bei Zustimmung umsetzen | Leerer oder erfolgreich abgeschlossener Zypper-Plan, Paketmanager in konsistentem Zustand |
| `repositories` | Freigegebene Quellen aus dem Manifest prüfen und fehlende Projektquellen mit Signaturprüfung einrichten. Einen isolierten Fehler der Brave-Quelle gemäß SRC-01 getrennt erfassen. | Pflichtquellen auflösbar und verifiziert. Bei blockierter Brave-Quelle den Fortsetzungsstatus an das Paketmodul weitergeben. |
| `platform` | Nach Preflight Hardware- und Bootfähigkeiten erfassen und Paketbedarfe ableiten | Lokales Profilinventar und Paketanforderungen liegen vor |
| `packages` | Aufgelöste Sollmenge der Basis und aktiver Profile gegen die Paketdatenbanken prüfen. Einen isolierten `pass-cli`-Fehler gemäß E-12 als offenen Teilbefund erfassen und übrige Pakete verifizieren. Brave Origin separat nach SRC-01 behandeln. | Alle gewählten Pflichtpakete installiert und anhand ihres Bezugswegs verifiziert. Bei offenem `pass-cli` bleibt das Modul als unvollständig markiert. |
| `system` | Nach erfolgreichem Abgleich der hierfür benötigten Pakete projektverwaltete Systemdateien, Dienste, Autorisierung und Portale gemäß Komponentenmanifest vorbereiten. Ein ausschließlich für `pass-cli` unvollständiges Paketmodul erfüllt diese Voraussetzung gemäß E-12. | Eigentümer, Dateimodi, Validierung und erwarteter Dienstzustand belegt. Grafischer Login wird erst durch `session` aktiviert. |
| `user-config` | Als Zielbenutzer den gebundenen Dotfile-Stand oder den bestehenden synchronisierten Stand anwenden und beim Erstlauf die Sicherungsregel ausführen | Benutzerdateien und Pfade geprüft, lokaler Zustand erhalten, Erstlaufstatus verifiziert |
| `session` | Nach `system` und `user-config` Sitzung und Greeter-Konfiguration prüfen, DMS und Dux Search an Niri binden und die vorgesehene Anmeldung aktivieren | Greeter-/Sitzungseinstieg und Benutzer-Units validiert, erster Start gemäß Abschlussdialog |
| `verify` | Tatsächlichen Zustand aller zum Aufruf gehörenden Module prüfen. Bei offenem `pass-cli` Desktop und sonstige Module vollständig prüfen und den Pflichtbefund getrennt ausweisen. | Ergebnis, nächste Aktion und Fortschrittsstand dokumentiert. Vollständiger Erfolg setzt eine verifizierte `pass-cli` des vorgesehenen Lieferstands voraus. |

| Code | Gemeinsame Bedeutung für Installer und `nlz` |
|---|---|
| `0` | Erfolg, auch wenn kein Abgleich nötig ist, lediglich eine unterstützte Hardwareoption fehlt oder ein isolierter Brave-Origin-Befund vorliegt und der Pflichtumfang vollständig verifiziert ist |
| `2` | Ungültige Eingabe oder Konfiguration |
| `3` | Voraussetzung oder Preflight nicht erfüllt |
| `4` | Konkurrierender Lauf hält den benötigten Lock |
| `5` | Operation oder Verifikation fehlgeschlagen. In diesem Aufruf wurde noch kein dauerhaft ändernder Arbeitsschritt als erfolgreich verifiziert. Ausgabe nennt die betroffene Stufe und einen möglichen Zwischenzustand. |
| `6` | Nutzer bricht eine ausstehende Aktion ab oder lehnt sie ab |
| `7` | Operation teilweise erfolgreich. Mindestens ein dauerhaft ändernder Arbeitsschritt dieses Aufrufs wurde erfolgreich verifiziert und mindestens ein Schritt ist nach der abschließenden Prüfung fehlgeschlagen oder als Pflichtbefund offen. |

Für `install.sh`, `i`, `u` und `nlz profiles` gilt derselbe Unterschied zwischen `5` und `7`. Ein erfolgreiches Basisupdate oder ein erfolgreich verifiziertes Paket- oder Dateimodul zählt bei einer danach scheiternden Stufe. Gelesene Prüfungen, übersprungene Module, Meldungen, das reine Fortschrittsprotokoll und Ergebnisse früherer Aufrufe zählen nicht. Ein Abbruch durch den Nutzer ergibt `6` und nennt bereits erledigte Schritte. Ein vollständig installiertes oder unverändertes Wunschprofil ergibt `0`. Nach einem unvollständigen Profilabgleich zeigt das Menü den Zustand als `Incomplete`. Bei `nlz config validate`, `nlz config reload` und lesenden Statusbefehlen sind jeweils nur die anwendbaren Codes vorgesehen. Meldungen nennen Ursache, Modul, vorhandene Sicherung und den passenden Wiederanlaufweg.

**Wiederanlauf für Proton Pass CLI (E-12).** Bei einem isolierten Fehler beim Bezug, bei der Integritäts- oder Herkunftsprüfung, bei der Installation oder beim Aufruf von `pass-cli` als Zielbenutzer markiert das Paketmodul die Komponente als offen. Den Befund mit Ursache, erwarteter Version und nächstem Aufruf im bestehenden Installationsstate unter `/var/lib/nlz/install-state.json` speichern. Ungeprüfte Artefakte dürfen nicht installiert werden. Eine bereits verifizierte Version bleibt verfügbar, bis der geprüfte Ersatz bereitsteht. Wenn sie vom vorgesehenen Lieferstand abweicht, bleibt der Pflichtbefund offen.

Die übrigen Pakete und die Module `system`, `user-config`, `session` und `verify` laufen nach ihren normalen Voraussetzungen weiter. Ausschließlich von `pass-cli` abhängige optionale Vault-Integrationen melden ihre fehlende Voraussetzung. Der Abschluss meldet `Installation incomplete`, nennt `pass-cli`, Ursache und passenden Wiederanlaufbefehl. Wenn der Desktop verifiziert wurde, gilt der reguläre Startdialog aus Abschnitt 4. Ein offener Pflichtbefund ergibt bei verifizierten dauerhaften Änderungen dieses Aufrufs Exit `7`, sonst Exit `5`.

Ein erneuter vollständiger Aufruf oder `--module packages` prüft den tatsächlichen Zustand von `pass-cli` erneut und versucht die Installation des für die aufgerufene Projektrevision freigegebenen Artefakts, falls nötig. Bereits verifizierte Ergebnisse bleiben gemäß Modulvertrag erhalten. Erst bei passendem Hash und erfolgreichem `pass-cli --version` als Zielbenutzer den offenen Befund löschen. Für den erfolgreichen Abschluss eines vollständigen Aufrufs muss auch der übrige Pflichtumfang verifiziert sein.

### Konfliktregel für Installationsdateien

Beim initialen Bootstrap übernimmt chezmoi die im Manifest aufgeführten Benutzer-Dotfiles. Vor dem ersten Überschreiben einer abweichenden vorhandenen Datei ihren lokalen Inhalt und die Originalmetadaten unter `$XDG_STATE_HOME/nlz/backups/<bootstrap-id>/` sichern. Symlinks als Links sichern. Den geprüften absoluten Sicherungspfad unmittelbar auf der Konsole ausgeben. Bei Sicherungsfehler vor dem Überschreiben stoppen. Fehlende Ziele direkt anlegen, identische Dateien übernehmen.

Ein unterbrochener Erstlauf verwendet bei Wiederaufnahme dieselbe Bootstrap-ID und prüft pro Ziel den bereits erreichten Stand. Die ursprüngliche Sicherung bleibt erhalten. Erst nach erfolgreicher Übernahme und Verifikation den initialen Dotfile-Bootstrap für den Benutzer als abgeschlossen markieren. Danach gilt der chezmoi-Quellstand für die verwalteten Dotfiles. Bei erneutem Anwenden, späterer Profilinstallation und Projektupdate gleicht das Projekt die ausgewählten verwalteten Ziele ohne erneute Bootstrap-Sicherung und ohne Überschreibabfrage ab. Änderungen direkt an einer Zieldatei können dabei überschrieben werden.

Für vollständige projektverwaltete Systemdateien außerhalb der Dotfile-Verwaltung gilt weiterhin die eigene Installer-Regel: Abweichenden Bestand unter `/var/lib/nlz/backups/<lauf-id>/` sichern, Sicherung prüfen und ihren absoluten Pfad vor der Ersetzung ausgeben. Generierte Theme-Dateien unterliegen dem Adaptervertrag in Abschnitt 8.

### Terminalführung, Netzunterbrechung und Aktualisierung der Basis

Installer und `nlz` verwenden die gemeinsame Bash-Bibliothek `lib/ui.sh` für englische Statuszeilen, Bestätigungen, Fehler und Listen. Die Bibliothek kapselt fzf und die nummerierte Bash-Auswahl. Profilzustände heißen einheitlich `Available`, `Installed`, `Incomplete` und `Failed`. Bestätigungsfragen nennen die konkrete Aktion und die betroffenen Profile. Kurze Überschrift, erkennbare aktuelle Auswahl, verständliche Statuswörter und eine knappe Tastenhilfe bilden die Standardansicht. Farbe unterstützt die Orientierung. Texte bleiben bei deaktivierter Farbe, schmalem Terminal und ohne Symbolschrift verständlich. `NO_COLOR` beachten. Umgeleitete Ausgaben erhalten lesbare Textzeilen ohne Cursorsteuerung.

Fragen mit mehreren vorgegebenen Antworten bieten im interaktiven Terminal eine Liste. Für die reguläre Sitzung das bereits im Basismanifest enthaltene fzf nutzen. Pfeiltasten bewegen die Auswahl, Enter bestätigt, Esc bricht ohne Anwendung der ausstehenden Wahl ab. Bei echter Mehrfachauswahl markiert Tab einzelne Einträge, Enter bestätigt die markierte Menge. Bei leerer Mehrfachauswahl keine Aktion auslösen. Vor Verfügbarkeit von fzf sowie auf einfachen Textkonsolen bietet dieselbe Frage nummerierte Optionen per Bash, einschließlich klarer Abbruchmöglichkeit. Für mehrere Einträge sind durch Leerzeichen getrennte Nummern zulässig. Ungültige Eingaben zeigen die Liste erneut. Fehlt die für eine ausstehende Entscheidung erforderliche Eingabemöglichkeit, mit Diagnose gemäß Abschnitt 4 und 15a.5 beenden. Zypper behält für seine Transaktionen die eigene Bestätigung.


Jeder gestartete Schritt zeigt eine kurze englische Meldung mit laufender Nummer und Gesamtzahl, zum Beispiel `[2/9] Checking base system updates`. Beim Einzelmodulaufruf bezieht sich die Zählung auf die ausgeführten Schritte. Interaktive Fragen nativer Werkzeuge samt Kontext und Antwortmöglichkeiten vollständig auf dem Terminal anzeigen. Im Fehlerfall Modul, konkrete Ursache und den zum Aufruf passenden Wiederanlaufbefehl nennen. Bei Start über die heruntergeladene Startdatei lautet dieser im ursprünglichen Verzeichnis `bash i`.

Bei einem vorübergehenden Netz- oder Downloadfehler bleibt der bereits gestartete Bootstrap bzw. Installer im interaktiven Terminal offen. Er nennt die fehlgeschlagene Quelle und wartet ohne Zeitlimit auf **Retry** oder **Quit**. Erst Retry löst den nächsten Versuch aus. Gibt Zypper bereits einen geeigneten Wiederholungsdialog aus, diesen nutzen und keine zweite Abfrage darüberlegen. Quit beendet den Projektlauf geordnet. Bereits abgeschlossene Schritte bleiben verifizierbar. Ohne Terminal bei erforderlicher Eingabe mit Diagnose beenden. Diese Regel setzt voraus, dass die Startdatei bereits läuft. Scheitert der erste curl-Aufruf, kehrt die Shell zurück und der Nutzer kann denselben Einzeiler erneut aufrufen. Signatur-, Prüfsummen-, Resolver- und RPM-Transaktionsfehler sind keine temporären Downloadfehler. Beim isolierten Abruf des Proton-CLI-Artefakts führt auch ein vorübergehender Downloadfehler direkt zum offenen Befund nach E-12. Für Brave Origin gilt bei einem isolierten Fehler der Fortsetzungspfad nach SRC-01. Der nächste Versuch erfolgt beim erneuten Installeraufruf.

Nach erfolgreichem Preflight prüft `base-update` mit aktuellen Metadaten der bestehenden freigegebenen Basisquellen den Plan für `zypper dup`. Dies geschieht vor dem Hinzufügen der Desktop-Quellen. Bei leerem Plan direkt fortfahren. Andernfalls in der nativen Transaktionsansicht Installationen, Aktualisierungen, Entfernungen und gegebenenfalls Downgrades anzeigen und einmal die Freigabe für genau diesen Plan einholen. Die native Bestätigung genügt. Ablehnung beendet den Lauf vor der Desktop-Einrichtung. Beim Wiederanlauf den aktuellen Paketstand erneut prüfen. Nur einen aktuell anstehenden Plan zur Bestätigung vorlegen. Nach erfolgreicher Transaktion unmittelbar mit den Desktop-Modulen fortfahren. Bei fehlgeschlagener RPM-Transaktion den Paketmanagerzustand prüfen und die betroffene Stufe mit Diagnose beenden. Das Basisupdate verwendet dieselben Speicher- und Snapshotprüfungen wie der Wartungsablauf. Flatpak-Aktualisierungen gehören nicht zu dieser Stufe.

### Kurzer Startbefehl ab der Textkonsole

Die englische README beginnt mit genau einer manuell eintippbaren Befehlszeile. Codex bereitet die Startdateien `i` und `u` für den Branch `gh-pages` vor. Der Projektinhaber veröffentlicht sie zusammen mit `.nojekyll` aus `/(root)` dieses Branches über die GitHub Pages von `noeltz/nlzOS`. Codex prüft nach der Veröffentlichung beide HTTPS-Endpunkte und vergleicht die ausgelieferten Dateien mit dem freigegebenen Stand. Der Einzeiler wird nach bestandenem Abrufnachweis als nutzbar dokumentiert.

```bash
curl -fO https://noeltz.github.io/nlzOS/i && bash i
```

Codex prüft vor Freigabe, dass der veröffentlichte Einzeiler in der README dem erfolgreichen HTTPS-Abruf entspricht. Ein normaler Benutzer führt die Zeile in einem beschreibbaren Verzeichnis aus, in dem der Name `i` frei ist. curl und Bash sind Voraussetzungen des Minimalprofils und werden bei der Prüfung der Basisinstallation erfasst. Der erste Aufruf benötigt weder Git noch ein GitHub-Konto des installierenden Nutzers. Die Startdatei wird vollständig heruntergeladen, bevor Bash sie ausführt. Die Standardeingabe bleibt mit dem Terminal verbunden.

Die veröffentlichte Startdatei enthält den exakten Git-Commit und die SHA-256-Prüfsumme des dazugehörigen freigegebenen Projektarchivs. Sie lädt das Archiv in ein temporäres Verzeichnis, prüft es und stellt den Projektstand erst nach Erfolg unter `$XDG_DATA_HOME/nlz/installer/<commit>` bereit (Standardbasis `~/.local/share`). Von dort startet sie den bestehenden Bash-Installer als angemeldeter Benutzer. Beim Archivdownload gilt die interaktive Wiederaufnahme. Ein Prüfsummenfehler beendet den Vorgang vor der Systemkonfiguration. Der lokale Wiederanlaufbefehl wird vor Übergabe an den Installer ausgegeben. Ein wiederholtes `bash i` mit derselben Startdatei verwendet denselben verifizierten Stand. Ein stabiler Bootstrap wird erst nach erfolgreichem Test des zugehörigen Archivs veröffentlicht. Das README-Beispiel ist Bestandteil der Releaseprüfung. [GitHub Pages für Projekt-Repositories](https://docs.github.com/en/get-started/start-your-journey/deploying-your-website-automatically)

### Kurzer Einzeiler für ein eingerichtetes System

Der Erstinstaller bleibt unter `i`. Für Projektupdates steht nach Veröffentlichung und Prüfung der zweite Einzeiler in der README.

```bash
curl -fO https://noeltz.github.io/nlzOS/u && bash u
```

`u` nutzt dieselbe Archivprüfung wie `i` und startet den verkürzten Projektabgleich. Ein vollständig abgeschlossener Erstlauf für den Zielbenutzer ist Voraussetzung. Vor Änderungen prüfen, bei fehlender Voraussetzung mit Hinweis auf `i` beenden. Der Projektabgleich lässt `base-update` aus, prüft und ergänzt die Paket-Sollmenge der Basis und der aktiven Profile und aktualisiert betroffene Projektkomponenten unter den bestehenden Datei-, Dotfile- und Verifikationsregeln. Abschluss erst nach erfolgreicher Prüfung. `bash u` setzt die mit der heruntergeladenen Startdatei gebundene Revision fort. Systempaketupdates bleiben bei `nlz update`. Den Wiederanlauf einer Erstinstallation übernimmt `bash i`.

### Paketquellen und Manifest

Das öffentliche Hauptprojekt führt **ein zentrales Anwendungsmanifest** unter `packages/manifest.toml`. Für ein gewöhnliches offizielles RPM genügt der Paketname in der Liste des gewünschten Profils. Die Profilnamen sind `base`, `development`, `gaming` und `virtualization`. Beispiel für einen Ausschnitt der bestehenden Basisliste:

```toml
[profiles.base]
rpm = [
  "kitty",
  "firefox",
]
```

Für diese Kurzform sind logische ID und RPM-Name identisch. Quelle ist eine der zugelassenen offiziellen Tumbleweed-Quellen, die Architektur ist für das Zielsystem geeignet und die Prüfung erfolgt über die RPM-Datenbank. Sonderfälle erhalten im selben Manifest einen detaillierten Eintrag unter `[packages.<id>]`. Er enthält Paket-/App-ID, Typ, Bezugsquelle, Profile, Prüfmethode und erforderliche Aktivierung. Für einen ausdrücklich freigegebenen Flatpak-Ersatzweg im selben logischen App-Eintrag zusätzlich vollständigen Flatpak-Ref, Remote, Installationskontext und Nachweis der Variante angeben. Widersprüchliche Definitionen für dieselbe ID bei der Manifestvalidierung melden. Installationsbefund getrennt mit Tumbleweed-Stand, aufgelöstem Paket, Version, Architektur und Herkunft erfassen.

Bei jedem vollständigen Installerlauf, beim Paketmodul und beim Ergänzen eines Profils prüft der Installer die wirksame Sollmenge gegen das tatsächlich installierte Inventar. Die Sollmenge umfasst die Basis sowie bereits gewählte und neu angeforderte Profile. Die Profilwahl wird pro Gerät gespeichert. Eine unterbrochene Profilinstallation bleibt als angefordert erkennbar. Ein früherer Modul-Erfolg oder ein gleicher Manifest-Hash darf den Istvergleich nicht überspringen. Mehrfach benötigte Titel einmal installieren. Fehlende Titel mit Paketname und Profil im Terminal anzeigen, installieren und anschließend verifizieren. Ein nicht auflösbarer Eintrag nennt Profil, Paket und Quelle. Ein vollständiger Sollstand erfordert keine zusätzliche Paketinstallation. Das vorgeschaltete Basisupdate behält seinen eigenen Ablauf.

Das Entfernen eines Eintrags aus dem Manifest löst keine Deinstallation aus. Ein manuell entferntes Paket, das weiterhin zur Sollmenge gehört, wird beim nächsten Abgleich wieder ergänzt. Nach einem veröffentlichten Manifest-Commit lädt der Update-Einzeiler die neue Projektrevision. Alternativ lässt sich der Installer im aktualisierten Checkout direkt starten. Die bestehende lokale Startdatei `i` verwendet weiterhin ihre gebundene Revision.

- Bezugsreihenfolge für RPMs ist Tumbleweed-Standardquelle, danach vorhandenes freigegebenes Drittanbieter-OBS-RPM. Ein eigenes OBS-Rezept ist der Ausweichweg nach SRC-04. Für ONLYOFFICE gilt der ausdrücklich freigegebene Flatpak-Ersatz. Festgeschriebene Direktdownloads wie `pass-cli` folgen SRC-02 und E-11. Direkt installierte Dateien bevorzugt unter `/usr/local` und mit eindeutigem Installationsinventar verwalten.
- Für DMS und seine Begleitpakete gilt der stabile Tumbleweed-Installationspfad unter SRC-05. Die Paket- und Quellzuordnung folgt D05 und E-10.
- Packman Essentials ist gemäß E-26 standardmäßig deaktiviert. Bei konkretem Codec-Bedarf legt Codex Quelle, vollständigen Fingerabdruck, Paket-IDs und Vendor-Zuordnung zur Freigabe vor. Erst ein freigegebener Manifest-Eintrag und `packman_essentials = true` erlauben die Nutzung. Die Freigabe gilt ausschließlich für die benannten Codec-Pakete.
- Installer und Wrapper speichern keine eigene Log-Historie. Für RPMs, einschließlich Dux, gilt der jeweils auflösbare Stand aus den freigegebenen stabilen Quellen gemäß E-11. Zypper löst Installation und Updates nach dem nativen Verfahren auf. Paket-ID und freigegebene Quelle steuern die Auflösung. Die tatsächlich verwendeten RPM-Versionen können im Abschlussvermerk stehen. nlzOS legt für diese RPMs keine Versionspins an.

**SRC-01 · Paketbezug.** Codex erfasst für automatisch installierte Pakete ID, Architektur, Quelle und verfügbare Prüfmerkmale. Direkt bezogene Artefakte werden an Version, Zielarchitektur, Download-URL und SHA-256 gebunden. Beim Projektabgleich installierten Stand und Prüfsumme gegen den Manifest-Eintrag prüfen. Pflichtpakete folgen E-12 und dem Modulvertrag. Brave Origin gehört als nachholbares Paket zur automatischen Basissollmenge. Nach bestandener Vertrauensprüfung versucht der Installer den Bezug und die Installation getrennt von Pflichtpaketen. Scheitern Freigabe, Bezug oder Installation isoliert, melden Paketmodul und Abschluss für Brave Origin `Not configured` mit Ursache und nächstem Aufruf. Der Status betrifft das Paket. Bei verifiziertem Pflichtumfang bleibt der Rückgabewert `0`. Beim nächsten vollständigen Installations- oder Projektabgleich beziehungsweise bei `--module packages` erneut prüfen und, soweit der Bezug freigegeben ist, erneut versuchen.

| Komponente | Erster Bezugsweg und Nachweis |
|---|---|
| DMS, Quickshell, Greeter und Dux-Hilfen | Stabile RPMs und feste Projektzuordnung gemäß SRC-05. Für beide Dux-Repositories gilt die Vertrauensprüfung nach SRC-02. |
| Brave Origin | Stabiles Hersteller-RPM `brave-origin` aus dem [offiziellen Brave-Release-Repository](https://brave-browser-rpm-release.s3.brave.com/brave-browser.repo), Repository-ID `brave-browser`. Den dokumentierten Zypper-Weg unten verwenden. Firefox bleibt Standardbrowser. Ausfälle beim Bezug oder der Installation von Brave Origin werden gemeldet und halten die Basisinstallation nicht auf. |
| Zed | [openSUSE-Paketseite für `zed`](https://software.opensuse.org/package/zed). Im Development-Profil das native x86-64-RPM `zed` über die Tumbleweed-Standardquelle beziehen, sofern dort auflösbar. Bei fehlender Auflösung SRC-04 anwenden. Zed-bezogene Funktions- und Theme-Checks sind ausschließlich auf realer Hardware vorgesehen. |
| ONLYOFFICE Desktop Editors | Das offizielle Hersteller-RPM bevorzugen. Ausschließlich für ONLYOFFICE ist der Flatpak-Ersatz `app/org.onlyoffice.desktopeditors/x86_64/stable` aus Flathub nach E-13 freigegeben. Voraussetzungen und Auswahl folgen SRC-03. |
| Proton Pass CLI | Offizielles stabiles Linux-x86-64-Artefakt aus Proton `versions.json` mit veröffentlichter SHA-256 prüfen. Version und Hash im Lieferstand erfassen. Als Zielnutzer `pass-cli --version` aufrufen. Pflichtkomponente gemäß E-12. |

**Brave Origin unter Tumbleweed.** Brave dokumentiert für openSUSE diesen Installationsweg.

```bash
sudo zypper addrepo https://brave-browser-rpm-release.s3.brave.com/brave-browser.repo
sudo zypper install brave-origin
```

Codex hinterlegt die Herstellerquelle und Paket-ID im Manifest. Bei der Umsetzung prüft Codex HTTPS-Quelle, den ausdrücklich für das Brave-Release-RPM-Repository verwendeten Signaturschlüssel gemäß SRC-02 und die Paketauflösung auf dem Zielsystem. Eine vorhandene passende Repository-Konfiguration wiederverwenden. Aus dieser Quelle ist für den Projektabgleich ausschließlich `brave-origin` zugeordnet. Scheitert die Prüfung oder Installation, den Befund für Brave Origin melden und die Basis regulär weiter einrichten. Der Projektinhaber kann die Anwendung später auch manuell nachziehen. [Brave Origin – openSUSE-Installation](https://brave.com/origin/linux/#release-channel-installation)

**SRC-02 · Vertrauensprüfung für externe Pakete.** Vor der ersten Nutzung einer externen RPM-Paketquelle prüft Codex den vollständigen Fingerabdruck des für den konkreten Kanal verwendeten Signaturschlüssels gegen eine separat bezogene, authentisierte Referenz. Für OBS dient eine authentisierte Referenz aus OBS oder vom Projektbetreiber als Grundlage. Für andere Hersteller-Repositories dient die authentisierte Schlüsselreferenz des Herstellers für den jeweiligen RPM-Kanal als Grundlage. Ein allein aus der zu prüfenden Repository-Konfiguration bezogener Schlüssel reicht für den Abgleich nicht aus. Im versionierten Manifest Betreiber, verifizierte HTTPS-Basis-URL, vollständigen Fingerabdruck und zugelassene Paket-IDs festhalten. Abgleich und Freigabe in `docs/sources.md` dokumentieren.

Vor der Pakettransaktion prüfen, dass die aufgelösten Drittanbieterpakete der Manifestzuordnung entsprechen. Metadaten- und Paketsignaturen mit aktivierten Prüfungen verifizieren. Fehlen ein bestätigter Fingerabdruck oder eine gültige Signatur, ist die Quelle für die Transaktion gesperrt. Der Installer und `nlz update` übernehmen einen unbekannten oder gewechselten Schlüssel nicht automatisch. Die Diagnose nennt die Quelle, den beobachteten Fingerabdruck, sofern verfügbar, und den erwarteten Fingerabdruck laut Manifest. Codex wiederholt den Abgleich und legt die Befunde nach Abschnitt 15a.10 zur Entscheidung vor. Bei erstmaliger Bindung eines Fingerabdrucks, einer neuen Quelle, einer erweiterten Paketzuordnung oder einem Schlüsselwechsel bestätigt der Projektinhaber die Änderung ausdrücklich. Erst der bestätigte und dokumentierte Manifeststand erlaubt den betroffenen Paketbezug. Reguläre Updates innerhalb der bestätigten Zuordnung folgen E-11.

Bei direkt bezogenen Hersteller-RPMs wie ONLYOFFICE den für das konkrete Artefakt veröffentlichten Herkunftsnachweis gegen die separat authentisierte Herstellerreferenz prüfen. Ein fehlender oder ungültiger Nachweis sperrt das betroffene Artefakt und löst R-03 aus. Für ONLYOFFICE bleiben die Auslöser für den Flatpak-Ersatz in SRC-03 verbindlich. Für `pass-cli` gilt die ausdrücklich bestätigte Regel im folgenden Absatz.

Codex prüft vor jeder neuen Artefaktfreigabe für `pass-cli` die offizielle Proton-Versionsliste und den Herstellerdownload für Linux x86-64. Die geprüfte Version, offizielle Download-URL, Hersteller-SHA-256 und den Befund zur Verfügbarkeit einer separat prüfbaren Signatur oder Herkunftsattestierung im Manifest und Freigabenachweis dokumentieren. Den tatsächlich bezogenen Download gegen die festgeschriebene Prüfsumme verifizieren. Der Installer verwendet für denselben Lieferstand ausschließlich diesen freigegebenen Eintrag.

Bietet Proton für genau dieses Artefakt eine separat prüfbare Signatur oder Herkunftsattestierung, muss Codex sie zusätzlich gegen die dafür dokumentierte Vertrauensgrundlage verifizieren und den Befund erfassen. Ist der zusätzliche Herkunftsnachweis für das konkrete Artefakt nach dokumentierter Prüfung nicht verfügbar, ist der offizielle Proton-Download mit festgeschriebenem Hersteller-SHA-256 gemäß E-07 freigegeben. Der Hash stellt die Übereinstimmung mit den im Manifest gebundenen Bytes fest. Das Restrisiko einer bereits kompromittierten Herstellerveröffentlichung ist für diesen Weg akzeptiert. Ein fehlgeschlagener Hashabgleich oder eine fehlgeschlagene Prüfung eines angebotenen Herkunftsnachweises sperrt das Artefakt. `pass-cli` bleibt verpflichtend und ein isolierter Fehler folgt dem Fortsetzungspfad gemäß E-12.

[Stabile DMS-Quellen](https://duxlabs.dev/docs/dms/installation) · [Brave Origin](https://brave.com/origin/linux/) · [ONLYOFFICE](https://helpcenter.onlyoffice.com/desktop/installation/linux-version/desktop-install-rhel) · [ONLYOFFICE auf Flathub](https://github.com/flathub/org.onlyoffice.desktopeditors) · [Proton Pass CLI](https://protonpass.github.io/pass-cli/get-started/installation/)

**SRC-03 · Bedingt bei freigegebenem Flatpak-Fallback.** E-13 erlaubt initial ausschließlich ONLYOFFICE Desktop Editors als Ersatzweg. Für eine weitere App sind ein eigener Manifest-Eintrag mit konkretem Flatpak-Ref und die nachgewiesene Eignung des Bezugswegs Voraussetzung für die Freigabe. Ein fehlendes RPM allein erlaubt keinen Zusatz-Ref aus Flathub.

Für ONLYOFFICE bei aktiviertem `flatpak_fallback` den geprüften Ersatz wählen, wenn nach erfolgreicher Aktualisierung der freigegebenen RPM-Quellen kein geeignetes RPM auflösbar ist oder für den aufgelösten RPM-Stand ein reproduzierbarer Funktionsfehler des RPMs auf dem Zielstand dokumentiert ist. Im zweiten Fall gilt der Befund für Paketversion, Architektur und Tumbleweed-Stand. Der Installer verwendet den dokumentierten Befund und startet keine grafischen Eignungstests. Netzwerk-, Schlüssel-, Signatur- und Pakettransaktionsfehler gelten als Fehler des vorgesehenen Bezugswegs. Sie lösen keinen Wechsel zu Flatpak aus.

Den Fallback als Zielbenutzer in der Benutzerinstallation (`--user`) beziehen. Remote ist `flathub` aus der [offiziellen Flathub-Remote-Datei](https://dl.flathub.org/repo/flathub.flatpakrepo). Existiert das Remote im Zielkontext bereits, Bezugsadresse, hinterlegten Signaturschlüssel und aktivierte Signaturprüfung gegen die freigegebene Remote-Konfiguration prüfen. Weicht die Konfiguration ab, den Konflikt melden und den Fallback blockieren. Die Flatpak-Werkzeuge und das Remote nur für eine tatsächlich benötigte Variante ergänzen, sofern sie fehlen. Nach der Installation vollständigen Ref und Herkunft im Zielkontext verifizieren und im Installationsbefund erfassen. Bei manuell aufgerufenem `nlz update --flatpak` die vom Projekt verwaltete App in demselben Zielbenutzer-Kontext aktualisieren.

Codex prüft mit verfügbaren Systemmitteln die Auflösung, installierte Kennung und Herkunft. Der Projektinhaber kann Dokumentöffnung, Bearbeitung und PDF-Export später im Alltag beobachten. Bei bereits installierter, weiterhin zulässiger Projektvariante genügt der Paketabgleich. Neue Installationen bevorzugen ein geeignetes RPM. Der Paketabgleich entfernt vorhandene Installationen bei einer Variantenänderung nicht.

**SRC-04 · OBS-Ausweichweg.** Wenn ein benötigtes RPM in den Tumbleweed-Standardquellen fehlt, zuerst ein vorhandenes geeignetes RPM aus einem fremden öffentlichen OBS-Repository suchen. Codex prüft Zypper-Auflösung, x86-64-Tumbleweed-Ziel, Paketzuordnung und Signaturen nach SRC-02. Nur ausdrücklich zugeordnete Pakete beziehen. Eine neue Quelle oder erweiterte Paketzuordnung legt Codex gemäß Abschnitt 15a.10 dem Projektinhaber zur Freigabe vor. Ein vorhandenes geeignetes Drittanbieter-RPM hat Vorrang vor einem Projektbuild.

Steht für eine benötigte Komponente kein geeigneter Bezug zur Verfügung, ist ein eigenes OBS-Paket optional möglich. Paketrezepte stehen dann in `noeltz/nlzOS-packages` mit RPM-Spec, festem Upstream-Stand, nötigen OBS-Dateien und Lizenz. Codex dokumentiert Git-Commit, OBS-Quellrevision und den signierten Zypper-Bezug. Das Zielgerät bezieht fertig gebaute RPMs. Die Einrichtung des dritten Repositories ist erst bei tatsächlichem Bedarf erforderlich. Fehlt `qtengine` für optionales Styling, gilt Abschnitt 8. [OBS – Paketveröffentlichung](https://www.open-build-service.org/help/manuals/obs-user-guide/cha-obs-best-practices-webuiusage)

### Dux-Pakete für Tumbleweed

**SRC-05 · Pflicht.** DMS bezeichnet die Dux Modular Shell. Installationsweg sind fertig gebaute native RPMs für `openSUSE_Tumbleweed` auf x86-64. Die Paketnamen, Bezugsreihenfolge und tatsächlich aufgelösten Abhängigkeiten stehen im zentralen Manifest.

| Zweck | RPM | Bezugsfolge |
|---|---|---|
| Desktop-Shell und CLI | `dms` | Stabiles OBS-Projekt `home:duxlabs-dev:dms`. Die Quickshell-Oberfläche ist im DMS-Binärpaket enthalten. |
| Compositor | `niri` | Offizielle Tumbleweed-Quellen, ersatzweise `home:duxlabs-dev:dux-repo`. |
| Framework und Farbpalette | `quickshell`, `matugen` | Jeweils zuerst offizielle Tumbleweed-Quellen, ersatzweise `home:duxlabs-dev:dux-repo`. Beide gehören zur nlzOS-Basis. |
| Grafische Anmeldung | `greetd`, `dux-greeter` | `greetd` aus Tumbleweed. `dux-greeter` aus `home:duxlabs-dev:dux-repo`, ausführbar als `dms-greeter`. Fordert der aufgelöste Greeter-Stand laut Hersteller oder RPM `dux-qt-base`, gehört diese Laufzeit aus demselben OBS-Repo zum Greeter-Paketpfad. |
| Dateinamen im Launcher | `dux-search` | `home:duxlabs-dev:dux-repo`, ausführbar als `dsearch`. |
| Terminal, Zwischenablage und XWayland | `kitty`, `wl-clipboard`, `xwayland-satellite` | Offizielle Tumbleweed-Quellen zuerst. Für `xwayland-satellite` ist das im Manifest zugeordnete stabile Begleitpaket aus `home:duxlabs-dev:dux-repo` der erste Ausweichweg. |

Der Hersteller dokumentiert die zwei folgenden Repository-Dateien. Ihre OBS-Projektzuordnung, Basis-URLs, veröffentlichten Schlüssel und die auf dem Laptop wirksamen signierten Metadaten nach SRC-02 prüfen.

| OBS-Projekt | Repository-Datei |
|---|---|
| `home:duxlabs-dev:dux-repo` | [Tumbleweed-Core-Repo](https://download.opensuse.org/repositories/home:duxlabs-dev:dux-repo/openSUSE_Tumbleweed/home:duxlabs-dev:dux-repo.repo) |
| `home:duxlabs-dev:dms` | [Tumbleweed-DMS-Repo](https://download.opensuse.org/repositories/home:/duxlabs-dev:/dms/openSUSE_Tumbleweed/home:duxlabs-dev:dms.repo) |

Im Installer gilt nach dem Basisupdate die Reihenfolge Repository-Abgleich mit `zypper addrepo` bei fehlender Quelle, `zypper refresh` der betroffenen Quellen und `zypper install` für die noch fehlenden Manifest-Pakete. Eine vorhandene passende Quelle wiederverwenden. Bei kollidierender Definition den Konflikt melden und den Bezug aus dieser Quelle sperren. Für benötigte Pakete gelten die normalen Modulfehler und der Wiederanlauf. Stabile Paket-IDs, Manifest-Zuordnungen und die bestehende Vertrauensprüfung gelten auch für zwingende RPM-Abhängigkeiten aus den beiden OBS-Quellen. Codex prüft im aufgelösten Plan, dass die Dux-Pakete die vorgesehenen Anbieter verwenden. Die Standardquellen behalten Vorrang für die übrigen Pakete. `dms-git`, `niri-git`, `quickshell-git` und frühere `home:AvengeMedia`-Quellen gehören nicht zur Baseline. Vorhandene Altkonfiguration mit betroffenen Quellen oder bereits installierten Varianten als Konflikt melden. Die Hersteller-Migration `dms migrate dux` bleibt bei Bedarf ein manueller Schritt.

`duxinstall` und `dms setup` dienen als Referenz für Paketbedarf und native Integration. nlzOS wendet sein eigenes Paketmanifest an und bezieht Niri-, DMS- und Kitty-Vorgaben aus chezmoi. Die Dux-RPMs mit `--no-recommends` auflösen. Für vereinbarte Funktionen benötigte Begleitpakete ausdrücklich im Manifest aufführen. Weitere Dux-Apps wie Dux Files und Dux Calendar, Widget-Hilfen und Build-Werkzeuge werden nicht pauschal installiert. [DMS – Installation für openSUSE](https://duxlabs.dev/docs/dms/installation?distro=opensuse#opensuse--derivatives) · [Dux Labs Repo für openSUSE](https://duxlabs.dev/docs/repo/#opensuse) · [Dux Installer](https://duxlabs.dev/docs/duxinstall) · [Dux Search – Installation](https://duxlabs.dev/docs/dsearch/installation)

**INST-04 · Pflicht.** Installationszustand, Konfliktsicherung und Einzeiler über den vorgesehenen Wiederanlauf abgleichen. **INST-05 · Bedingt bei gewähltem Zusatzprofil.** Der Paket-Istabgleich berücksichtigt die gespeicherte Profilwahl. Ein aus der Liste gestrichener Eintrag löst keine Deinstallation aus.

## 5. Desktop und Eingabe

Fensterbreiten beziehen sich auf die nach Panel und Abständen nutzbare Breite der Zielausgabe. Eine explizite Benutzerregel hat Vorrang vor app-spezifischem Standard und allgemeiner Halbbreite. Die Regeln gelten beim Öffnen. Eine anschließend manuell veränderte Breite bleibt beim Fokuswechsel erhalten.

| ID | Erwartetes Verhalten |
|---|---|
| DESK-01 | Scrollbares Tiling als Standard. Niri regelt Fensterbreiten je Anwendung und nutzbarer Fläche. Bei fehlender App-Regel zunächst halbe nutzbare Breite, für Terminals und Editoren ebenfalls halbe Breite, für Browser und Office bevorzugt zwei Drittel. Native Regeln erlauben Größe, Platzierung, Workspace und Ausgabe. Zusätzliche Layouts sind optional. |
| DESK-02 | Pro Ausgabe dynamische eigene Workspaces. Überblick für den aktiven Bereich, Fenster per Drag-and-drop zwischen Workspaces verschieben. Ganze Workspaces über native Aktionen umordnen. Leere dynamische Workspaces nach nativer Niri-Semantik behandeln. Ziehen ganzer Workspaces ist optional. Beim Wiederanschließen gelten die nativen Ausgabe- und Workspace-Regeln gemäß Abschnitt 7. |
| DESK-03 | Click-to-focus als Standard, umschaltbare Fokuspolitik. Fenster per Maus verschieben und über Rand/Geste bzw. Mod+rechte Maustaste skalieren. Vierfinger-Wischen nach oben öffnet den Überblick. Standard-Dreifingergesten für Scroll-/Workspace-Navigation gemäß der installierten Niri-Version dokumentieren. Touchscreen gestattet direkte Interaktion. Tastatur- und Mauspfad für Übersicht, Fokus, Launcher und Sperre bereitstellen. |
| DESK-04 | Rahmen und runde Ecken. Schnelle minimale Animationen, Richtwert 150 ms für eigene UI-Übergänge. GPU-Effekte und HDR standardmäßig aus. Fraktionale Skalierung, Bildwiederholrate, VRR und XWayland je nach Gerät/Anwendung. XWayland über native Niri-Integration mit xwayland-satellite, soweit verfügbar. Rotation, Skalierung und Refresh im Monitorprofil. Laufzeitfähige Einstellungen ohne Sitzungsneustart. |
| DESK-05 | Nach neuer Anmeldung ist app-eigene Wiederherstellung nutzbar. Systemweites Wiederöffnen und Platzieren optional, mit separat erfasstem Ergebnis. Gewöhnlicher App-Autostart über native Mechanismen. |
| SHELL-01 | Panel auf jedem Monitor zeigt lokale Workspaces und lokale Fensterinformationen. Einstellbar sind oben, unten, links, rechts sowie sichtbar, automatisch ausblenden und verborgen. Ein durchgängiges oder schwebendes Panel ist konfigurierbar. Optionaler Dock-/Taskbar-Modus. GUI für Module und Hardware-bezogene Sichtbarkeit. Standard ohne Desktop-Widgets und dauerhafte Leistungsmetriken. |
| SHELL-02 | Zentrierter Launcher mit App-Namen, Dateiname/Pfad und explizitem Befehlsmodus. Dateisuche standardmäßig im Home-Verzeichnis ohne versteckte, ausgeschlossene oder nicht lesbare Pfade. Dateinamenindex ohne Inhaltsindex. Gewählte Ergebnisse per Enter oder Klick. Gesonderter durchsuchbarer Fensterumschalter mit Vorschau, Suche nach Titel/App und Fokusaktion; native Übersicht bleibt separat. |
| SHELL-03 | Kompaktes Control Center, Einstellungen für häufige Funktionen, Benachrichtigungen und Verlauf in der Sitzung, anpassbares gemeinsames OSD, durchsuchbare Text-/Bild-Zwischenablage, Uhr und Datum, Mediencover/Titel/Fortschritt, Wallpaper-Galerie mit Vorschau und Power-Menü. Bilder der Zwischenablage über sichtbare Vorschauen und vorhandene Metadaten suchen, ohne OCR. Steuerung per Tastatur und Maus. Die Sitzung löscht ihren Zwischenablageverlauf bei Beendigung. |
| SHELL-04 | Power-Menü bietet Sperre, Abmelden, Neustart, Herunterfahren, Suspend und bei unterstütztem Profil Hibernate. Unverfügbare Hardwareaktionen sind im Panel verborgen und in Einstellungen als unverfügbar markiert. |

### Paketierter Sitzungsstart

**DESK-06 · Pflicht.** Die Benutzeranmeldung startet die paketierte Wayland-Sitzung mit `niri-session`. Der separate Greeter-Compositor startet wie in SEC-03 vorgesehen. Im Kontext des Zielbenutzers legt `systemctl --user add-wants niri.service dms.service` die Sitzungsbindung an. Ab DMS 2.2 dokumentiert der Hersteller dafür auch `dms systemd enable --compositor niri`. Der Installer verwendet durchgehend den systemd-Aufruf. Ohne erreichbaren User-Bus darf der Sitzungsschritt die gleichwertige Wants-Verknüpfung unter `$XDG_CONFIG_HOME/systemd/user/niri.service.wants/` auf die verifizierte paketierte Unit vorbereiten. Dieselbe Sitzungsbindung gilt für die paketierte `dsearch.service`. Wenn deren Paket-Unit die Stop-Bindung nicht bereits abdeckt, ergänzen die Dotfiles ein natives Drop-in mit `PartOf=niri.service` für den Suchdienst.

Die Wants-Verknüpfungen werden vor der ersten grafischen Anmeldung angelegt. Der TTY-Bootstrap startet weder DMS noch den Suchdienst probeweise. Bestehende projektverwaltete globale Autostart-Verknüpfungen oder Aufrufe von `dms run` in Niri nach der Konfliktregel bereinigen. Die Sitzung startet DMS und bei freigegebenem reinen Dateinamenindex Dux Search jeweils einmal und stoppt die laufenden Units am Sitzungsende. Codex prüft die Bindung und im laufenden Niri, sofern verfügbar, den Dienststatus sowie `journalctl --user -u dms`. [DMS – Service Management](https://duxlabs.dev/docs/dms/managing#service-management) · [DMS – niri-Systemintegration](https://duxlabs.dev/docs/dms/installation#compositor-specific-systemd-setup) · [Dux Search – Installation](https://duxlabs.dev/docs/dsearch/installation)

Die paketierte DMS-Oberfläche wird mit ihren Standardpfaden gestartet. Nutzerpräferenzen liegen unter `$XDG_CONFIG_HOME/dms/` gemäß Abschnitt 13. Die eingebettete Shell erhält weder einen eigenen QML-Checkout noch Überschreibungen per `DMS_SHELL_DIR`. In der Niri-Konfiguration die für den installierten Stand dokumentierten nativen Includes für DMS-Farben und -Layout übernehmen. Die nativen Includes sind `dms/colors.kdl` und `dms/layout.kdl`. DMS-generierte Dateien bleiben unter Laufzeitverwaltung von DMS. Für Tastenkürzel und Alt-Tab die nativ vorhandenen Includes `dms/alttab.kdl`, `dms/binds-next.kdl` und `dms/binds.kdl` verwenden, wenn sie die vereinbarte Bedienung liefern. Wenn `dms/binds-next.kdl` verwendet wird, steht sein Include vor `dms/binds.kdl`. Bei Überschneidungen gewinnt die verbindliche Projektbelegung aus Abschnitt 5. Projektdateien und generierte Dateien sind im Komponentenmanifest getrennt. [DMS – UI-Konfiguration](https://duxlabs.dev/docs/dms/managing#ui-configuration-directory) · [DMS – Niri-Konfiguration](https://duxlabs.dev/docs/dms/compositors#niri-configuration)

### Vorhandene Desktop-Bedienung

- DMS stellt Panel, Spotlight, Benachrichtigungen, Mediensteuerung, OSD und Zwischenablage bereit. Für Dateisuche die paketierte Dux-Search-Integration `dsearch` mit den Suchgrenzen aus SHELL-02 konfigurieren. Der native Suchpräfix im DMS-Launcher ist `/`. In `$XDG_CONFIG_HOME/dsearch/config.toml` genau den Ziel-Home-Pfad aus chezmoi eintragen. Versteckte Pfade ausschließen, `index_all_files = true`, `text_extensions = []` und `http_enabled = false` setzen. Die Integration nutzt den Unix-Socket des Zielnutzers. Vor Aktivierung prüfen, dass der Paketstand die leere Erweiterungsliste als Verzicht auf die Inhaltsindizierung auswertet. Andernfalls den Suchdienst deaktiviert lassen und den Befund für SHELL-02 erfassen. [Dux Search – Konfiguration](https://duxlabs.dev/docs/dsearch/configuration) Die DMS-Zwischenablage ohne Datenbankpersistenz betreiben und beim Sitzungswechsel prüfen.
- Die vorhandenen DMS-Einstellungen für Niri-Fensterregeln, Eingabe, Displays und Tastenkürzel nutzen. Das Komponentenmanifest weist gemeinsam verwalteten Vorgaben und von DMS geschriebenen Dateien jeweils einen eindeutigen Besitzer zu. Den vorhandenen DMS-/Niri-Fensterumschalter zunächst auf Titelsuche, Vorschau und Fokusaktion prüfen. Fehlt davon ein Pflichtmerkmal, den Befund vor weiterer Implementierung zur Entscheidung vorlegen.
- Für Bildschirmfreigaben die vorhandene DMS-/Niri-Option zum Ausblenden von Benachrichtigungs-Popups verwenden, soweit die Zielversion sie unterstützt. Das ScreenCast-Portal bleibt für Auswahl und Freigabe zuständig.

[DMS-Übersicht](https://duxlabs.dev/docs/2.2/dms/overview) · [Niri-Integration](https://duxlabs.dev/docs/2.2/dms/compositors) · [Clipboard](https://duxlabs.dev/docs/2.2/dms/cli-clipboard) · [Dux Search](https://duxlabs.dev/docs/2.2/dsearch/) · [Screenshots](https://duxlabs.dev/docs/2.2/dms/cli-screenshot)

### Startprofil und Eingabebelegung

Codex erzeugt das dunkle, statische und abstrakte Original-Wallpaper prozedural als `assets/start-dark.webp` mit 3840 × 2160 Pixeln. Vor der ersten regulären Einrichtung ausliefern. Herkunft, SHA-256 und CC0-1.0-Freigabe im Asset-Manifest erfassen. Codex kann die erzeugte Palette mit vorhandenen Mitteln prüfen. Noto Sans 11 pt, JetBrains Mono 11 pt, Breeze-Icons, Cursor 24 px entsprechend Hell-/Dunkelmodus. Oberes sichtbares Panel pro Monitor mit Höhe 36 logischen Pixeln. Dock aus. Abstand zwischen Fenstern 8 logische Pixel, Radius 8, Rahmen 2. Keine automatische tageszeitabhängige Modusumschaltung. Schrift, Icon-, Panel- und Cursorgrößen, Abstand und Radius zentral konfigurierbar. Symbolische Icons nutzen die Palette, reguläre App-Icons ihre eigene Gestaltung.

| Tastatur | Aktion | Mauspfad |
|---|---|---|
| Super+Enter | Kitty | Terminal aus Launcher |
| Super+D | Launcher | Panel-Schaltfläche Launcher |
| Super+Links/Rechts | Fokus horizontal | Zielfenster anklicken |
| Super+Hoch/Runter | Fokus zum Fenster in der Richtung, sonst zum benachbarten Workspace | Fenster bzw. lokalen Workspace anklicken |
| Super+Shift+Pfeile | Fenster beziehungsweise Spalte in Pfeilrichtung verschieben | Fenster im Überblick ziehen |
| Super+O | Überblick | Aktive Ecke oder Workspace-Bedienelement |
| Super+L | Sperren | Power-Menü |
| Alt+Tab | Fensterumschalter | Fensterbedienelement im Panel |
| Super+Q | Fokussiertes Fenster schließen. Native Niri-Aktion `close-window`. | Schließen im Fenster oder der nativen Fensterbedienung |
| Druck (`Print`) | Interaktive Bereichsauswahl über `dms screenshot`. | Screenshot-Aktion im DMS-Launcher |
| Umschalt+Druck (`Shift+Print`) | Fokussierte Ausgabe über `dms screenshot full` aufnehmen. | Screenshot-Aktion für die aktive Ausgabe im DMS-Launcher |
| Super+1 bis Super+9 in der oberen Ziffernreihe | Workspace 1 bis 9 auf der aktiven Ausgabe über Niris `focus-workspace` wählen. | Workspace im Panel anklicken |

Die Tabelle ist die verbindliche Standardbelegung für `de(nodeadkeys)`. Die Druck-Taste hat im Niri-Binding den Namen `Print`. Bei Geräten ohne Druck-Taste sind die Screenshot-Aktionen über den DMS-Launcher verfügbar. Fehlt dort ein gleichwertiger nativer Eintrag, liefert nlzOS einen Desktop-Starter je Screenshot-Modus mit dem oben genannten DMS-Aufruf. Je Tastenkombination genau eine Bindung in der wirksamen Niri-/DMS-Konfiguration und den zugehörigen Mausweg dokumentieren. [Niri – Standardbelegung](https://github.com/niri-wm/niri/blob/main/resources/default-config.kdl) · [DMS – Screenshot-Befehle](https://duxlabs.dev/docs/dankmaterialshell/cli-screenshot/)

## 6. Hardware, Energie und Leistung

Aktive Units, Timer, Sockets und Benutzer-Autostarts im Standardprofil einem Pflichtmerkmal, einer verfügbaren Hardwarefunktion oder einer Distributionsabhängigkeit zuordnen. Überflüssige projektseitige Aktivierungen entfernen und die betroffene Funktion erneut prüfen.

Für freiwillige Idle-Diagnosen verwendet Codex die vorhandenen Kernelzähler nach PERF-02. Die Messausgabe nennt Gerät, Stromprofil, Wallpaper und eventuell laufende Host-/Gastlast.

| ID | Vorgabe |
|---|---|
| HW-01 | Bei Installation und jedem Boot Geräte erkennen, Benutzerprofil bei Sitzungsstart ableiten und Cache bei Geräteereignissen aktualisieren. Reihenfolge der Profile: VM bei positivem Hypervisor-Nachweis, sonst Convertible bei belegter Tabletmodus-Fähigkeit oder gemeldetem Convertible-Gehäusetyp, sonst Notebook bei Notebook-Gehäusetyp oder integriertem Deckel, sonst Desktop. Ein Akku allein dient nur zusammen mit integriertem Display als Notebook-Indiz. Geeignete Capability-Prüfung für jede Funktion. Overrides nur über Datei. Cache hält Hardwaremerkmale und Zeit der letzten Prüfung, bleibt lokal und kann bei Bedarf neu aufgebaut werden. |
| HW-02 | Neue externe Geräte beim Anschluss mit passender Aktion anbieten, etwa Datenträger öffnen, einhängen oder ignorieren. Zusätzliche lokale Festplatten erkennen und zur manuellen Einhängung anbieten. Monitor-Hotplug und Umschaltung auf geeignete Audiogeräte erfolgen automatisch. Der Nutzer bestätigt keine Treiber- oder Firmwareinstallation im laufenden Sitzungsprozess. Ausgabedateien, Profile und Skripte enthalten keine festen Geräte- oder Schnittstellennamen. |
| HW-03 | Native Distributionstreiber, Firmware, CPU-Microcode und Stock-Kernel verwenden. Für unterstützte NVIDIA-Hardware darf der freigegebene offizielle Treiber zum Einsatz kommen. Bei Hybridgrafik integrierte GPU bevorzugen und PRIME-Offload für geeignete Anwendungen verfügbar machen. Codex kann den tatsächlich erkannten Treiber und Renderer über vorhandene Systemmittel erfassen. Gastintegration folgt der erkannten Plattform. Firmwareparameter und Secure Boot bleiben unter Kontrolle des Projektinhabers. |
| HW-04 | DMS-Bedienung und natives IPC für Helligkeit des internen Displays und unterstützte externe DDC/CI-Ausgaben per GUI und Hardwaretasten verwenden. Unterstützte Tastaturbeleuchtung per GUI und Tasten. Vorhandene DMS-Ausgabeprofile für Auflösung/Refresh, Rotation und Skalierung auf dem Zielstand prüfen. Dock und Ausgabewechsel gemäß Abschnitt 7 den nativen Komponenten überlassen. Touchpad mit Beschleunigung, Palm-Rejection und Gesten. Touch, Rotation und Tabletmodus nur anhand tatsächlich vorhandener und funktionierender Eingabe-/Sensorpfade aktivieren. |
| HW-05 | Webcam-Aktivität und Bildschirmfreigabe sichtbar signalisieren, soweit zuverlässige Ereignisse verfügbar sind. Webcam-Steuerung, Mikrofonwahl und globales Stummschalten bei verfügbaren Fähigkeiten. Bluetooth koppeln und wiederverbinden. Wechseldatenträger mit konfigurierbarem Automount, standardmäßig Nachfrage, und grafischem Auswerfen. Unterstützte Drucker und Scanner erkennen und konfigurieren. Keine UPS-Integration. |
| HW-06 | Hardwarebeobachtungen gelten nur für die tatsächliche Kombination aus Gerät, Firmware, Treiber und Systemstand. Ohne geeignete Hardware ist das Merkmal nicht geprüft. AMD-, NVIDIA- und Hybridgrafik sowie Fingerabdruck müssen nicht für den Projektabschluss separat nachgewiesen werden. Der Projektinhaber meldet beobachtete Probleme im späteren Betrieb. |
| PWR-01 | Beim Sitzungsstart und Stromquellenwechsel Balanced bei Netz, Power Saver auf Akku wählen. Performance manuell verfügbar, wenn die Plattform es anbietet. Manuelle Auswahl bleibt bis zum nächsten Stromquellenwechsel. Ladestand und Ladestatus anzeigen. Keine projektseitigen Ladegrenzen. Akkuwarnungen beim Erreichen oder Unterschreiten von 15 % und 5 %, je Schwelle einmal pro Entladephase, ohne projektseitige Zwangsaktion. |
| PWR-02 | Leerlauf seit letzter Eingabe messen. Nach Ende eines Inhibitors beginnen die zuvor gehemmten Zeitgeber erneut. Netz: Sperre 10 min, Suspend 30 min. Akku: Sperre 5 min, Suspend 15 min. Aktive Medienwiedergabe mit gültigem Medieninhibitor hält den automatischen Leerlauf-Suspend und, für Video, die automatische Sperre an. Präsentationsmodus hemmt beides. Manuelle Sperre bleibt verfügbar. Deckel- und Dock-Ereignisse folgen Abschnitt 7. |
| PWR-03 | Native DMS-Energieaktionen und IdleMonitor verwenden. Suspend bei vorhandener Unterstützung anbieten. Hibernate nur anzeigen und nutzen, wenn das Basissystem es mit der vorhandenen Konfiguration und dem tatsächlichen Secure-Boot-Status anbietet. Codex kann die Verfügbarkeit über logind abfragen. Der Projektinhaber beobachtet Suspend und Resume bei der Nutzung. |
| PERF-01 | Orientierungswerte für den laufenden Desktop sind weniger als 1.500.000.000 Byte RAM und weniger als 1 % CPU gesamt mit statischem Wallpaper. Ein Messwert oder das Fehlen eines Messwerts sperrt die Übergabe nicht. Animiertes Wallpaper kann separat auf derselben Umgebung beobachtet werden. |
| PERF-02 | Bei verfügbarem lokalem Leerlaufsignal, statischem Wallpaper und ohne offene Nutzeranwendungen nach der letzten Eingabe 60 Sekunden warten und anschließend bis Sekunde 240 messen. RAM ist der Median aus drei Werten bei Sekunde 120, 180 und 240 aus `MemTotal − MemAvailable` in Byte. CPU ist der Busy-Anteil der aggregierten `/proc/stat`-Differenz von Sekunde 60 bis 240. Den Anteil aus der Differenz der Gesamtzeit minus `idle` und `iowait` berechnen. `guest` nicht doppelt zählen. Die Werte aus `/proc/meminfo` für den Byte-Vergleich mit 1024 multiplizieren. Gäste während einer Host-Basismessung ausschalten. Host und Gast bei Bedarf getrennt erfassen. Bei weiterer Eingabe, Sperre, Suspend oder unklarer Zeitbasis den Versuch verwerfen. Sperr- und Suspend-Vorgaben nach PWR-02 bleiben aktiv. |
| PERF-03 | Stock Kernel, Scheduler, CPU-Profilverwaltung, Treiber und OOM-Politik. systemd-oomd erst nach belegter Verbesserung. Swap und gegebenenfalls vorhandenes ZRAM bleiben im Zustand der Distribution. TRIM für SSDs. Keep-alive, Journal und Caches mit Distributionsverhalten. HDDs erhalten keine Sondertuning-Regeln. Boot durch Verzögerung nichtkritischer Dienste verbessern. CUPS bleibt aktiv, libvirt wird im Profil Virtualization bei Bedarf aktiviert, Docker im Profil Development ausschließlich manuell. Datei-Preload bleibt standardmäßig aus. Nur bei belegtem Zeitgewinn für häufig genutzte Apps als Option umsetzen, maximal 5 % des vor dem Lauf verfügbaren Speichers. Anwendungsprozesse werden hierfür nicht geöffnet. Animationseffekte und unnötige Boot-Dienste haben Vorrang als Optimierungsziel vor Änderungen an Datenintegrität oder Pflichtdiensten. |
| PERF-04 | Liegt ein vergleichbarer RAM-Befund am oder über dem Orientierungswert, optionale Autostarts, Hintergrunddienste und native Bedarfsschaltung der Portale bei Bedarf untersuchen. Verbesserungen mit denselben Einstellungen nachmessen, soweit möglich. Funktionsumfang und Grenzwerte lösen daraus keine zusätzliche Abnahme aus. |

## 7. Tablet-Nutzung und Docking

Im Tabletmodus sind Lesen, Scrollen und Annotieren die zentralen Arbeitsabläufe. Der Projektinhaber beobachtet Touch-Ziele und den Wechsel zwischen Scroll- und Annotationsmodus bei der Nutzung seiner PDFs. Die Markierung darf beim Scrollen nicht versehentlich ausgelöst werden.

Beim An- und Abdocken gilt das native Verhalten der eingesetzten Niri- und DMS-Version einschließlich Ausgabeerkennung, Workspace- und Fensterplatzierung sowie Anpassung des Wallpapers. Deckelereignisse, an Docking gekoppelte Sitzungsaktionen und Energiesparzustände folgen den nativen Komponenten einschließlich der Systemdienste, auf die diese zurückgreifen. nlzOS liefert hierfür keine eigene Zustandsmaschine, Fensterzuordnung oder Korrekturlogik. Beobachtete Probleme beim späteren Betrieb auf dem Convertible kann der Projektinhaber an Codex melden.

Audio, Eingabelatenz, Workspace-Wechsel und Anwendungsstart verwenden unter Last das native Verhalten. Boot- und Idle-Zielwerte dienen der Orientierung.

## 8. Wallpaper und Live-Theming

### Verhalten

- DMS stellt Wallpaper-Auswahl, Vorschau und das Verhalten der Farbquelle bei Ausgabewechseln über seine nativen Funktionen bereit. Unterstützte Optionen für statische und animierte Bilder pro Shell-Version dokumentieren. Eine bewusste erneute Auswahl in DMS dient zur manuellen Korrektur.
- Aktive Wallpaper bleiben am ausgewählten Dateipfad verfügbar. Vor dem Löschen prüft der Nutzer manuell, ob eine Ausgabe das Bild verwendet, und wechselt gegebenenfalls zuerst das Wallpaper. Das nachträgliche Verschieben oder Löschen einer aktiven Quelldatei liegt außerhalb des Entwicklungs- und Abnahmeumfangs. Es erfordert weder eine zusätzliche lokale Kopie noch eine Dateiüberwachung.
- Bei der Benutzereinrichtung `~/Pictures/Wallpapers` als persönlichen Wallpaper-Ordner anlegen, sofern er fehlt. Vorhandene Bilder erhalten. Unterstützt DMS einen konfigurierbaren Startordner, diesen Pfad als anfängliche Vorgabe setzen. Andernfalls die native Auswahl verwenden und den Pfad im Bedienhandbuch nennen. Das mitgelieferte Startbild separat unter den installierten Projekt-Assets verfügbar halten und seinen stabilen Pfad dokumentieren. Erneute Auswahl des Startbilds läuft über denselben Bestätigungs- und Theme-Ablauf wie bei persönlichen Bildern.
- Manuelle Hell-/Dunkel-Auswahl. Jede bestätigte Wallpaper- oder Modusänderung erzeugt eine frische Matugen-Palette mit dem gewählten unterstützten Schema und automatisch aus dem Bild abgeleiteter Intensität. Standard ist das von der installierten Matugen-Version dokumentierte Standardschema und die automatische Intensität. Animationen verwenden den ersten vollständig dekodierbaren Frame als deterministische Farbprobe. Farbübergänge ohne Farb-Animation. Verarbeitung unmittelbar nach Bestätigung ohne festen maximalen Laufzeitwert.
- Projektseitige Farbrollen sind mindestens `background`, `on_background`, `surface`, `on_surface`, `primary`, `on_primary`, `outline` und `error` samt `on_error`. Opake `#RRGGBB`-Werte, lesbare Standardflächen und stabile semantische ANSI-Farben verwenden. Für projektverwaltete normale Texte gilt 4,5:1 als Zielwert. Browser-Webseiten und andere Inhaltsflächen behalten ihre eigenen Farben.
- Die Übergabe der Login-Palette folgt SEC-03. Themepflicht für den laufenden Sperrbildschirm und Greeter-Konfiguration sind getrennte Integrationen.

### Vorlagen, Anwendung und Befunde

Beim Wallpaper-Wechsel nutzt DMS die vorhandenen Matugen- und nativen Integrationen. Der Wechsel erfolgt ohne automatischen App-Neustart. Bei Bedarf kann der Projektinhaber die Palette erneut auswählen.

Für jede ausgelieferte App zuerst die Templates der installierten DMS-Version prüfen. Wenn dort kein passendes Template vorliegt, dies im Manifest vermerken und vorhandene geeignete Matugen-Vorlagen verwenden, sofern Quelle, Lizenz und Format nachvollziehbar sind. Ein vorhandener Post-Hook kommt zum Einsatz, wenn er für den vorgesehenen Reload benötigt wird. Fehlt eine passende Vorlage oder ein nutzbarer Integrationsweg, den Zustand im Theme-Manifest als `missing` notieren. Die App behält ihren nativen Stil und wird unabhängig vom Theming installiert. Der Befund blockiert weder Entwicklung noch Installation oder Übergabe. Eigene Adapter und Templates sind dafür nicht erforderlich.

Die Registry erfasst Toolkit, Quelle, Dateibesitz und Befund. `native` bezeichnet die genutzte Integration, `missing` den fehlenden Weg und `exempt` die ausdrücklich ausgenommenen Oberflächen. Codex prüft Dateierzeugung und technisch sichtbare Reloads mit Bordmitteln. Die optische Wirkung bewertet der Projektinhaber im Betrieb.

| ID | Oberfläche | Vorgesehener Weg |
|---|---|---|
| THEME-01 | DMS, Niri, Kitty | Native DMS-/Matugen-Anbindung und bei Kitty die vorhandenen Includes. |
| THEME-02 | Firefox-Bedienelemente | Pywalfox zuerst. Fehlt der Bezug oder scheitert die vorhandene Integration, Material Fox verwenden, sofern verfügbar. Fehlt ein geeigneter Weg, nativen Stil beibehalten und den Theming-Befund notieren. Inhalte von Webseiten bleiben unverändert. Firefox ist Basisbrowser. |
| THEME-03 | GNOME-ScreenCast-Auswahldialog | Native Portal-/GTK-Gestaltung. Bildschirmfreigabe bleibt eigenständige Funktion. |
| THEME-04 | Dux Greeter | Feste dunkle Login-Palette nach SEC-03. |
| THEME-05 | Qt-, KDE-, GTK- und sonstige Apps | DMS-Templates zuerst. Für Qt `qtengine` bei geeignetem freigegebenem RPM verwenden, siehe SRC-04. Danach die GTK-Anbindung `gtk3` verwenden, sofern das passende Qt-Plattformtheme-Plugin verfügbar ist. Andernfalls `QT_QPA_PLATFORMTHEME` ungesetzt lassen und den nativen Stil verwenden. Die Variable gemäß CONF-06 nur für den tatsächlich verfügbaren Anschluss setzen. GTK nutzt die native DMS- und Toolkit-Anbindung. Einen fehlenden Live-Theming-Pfad für die betroffene App als Befund notieren. |
| THEME-06 | Zed auf realer Hardware | DMS-Template prüfen, sonst [Matugen-Zed-Vorlage](https://github.com/InioX/matugen-themes/blob/main/templates/zed-colors.json) verwenden, falls passend. Sie erzeugt `~/.config/zed/themes/matugen.json` mit `Matugen Dark` und `Matugen Light`. Vorhandenen Post-Hook bei Bedarf einsetzen. Installation, Start, GPU-Verhalten und Farbwechsel von Zed ausschließlich auf realer Hardware prüfen. In der VM sind nur der allgemeine Paketabgleich des Profils und profilunabhängige Prüfungen vorgesehen. |

Brave Origin und ONLYOFFICE sind vom App-Theming ausgenommen. Der Projektinhaber kann den vorhandenen Brave-Workflow als Benutzer-Hook in DMS oder Matugen ergänzen. [DMS – Anwendungsthemes](https://duxlabs.dev/docs/dms/application-themes) · [Zed – Themes](https://zed.dev/docs/themes)

## 9. Anwendungen und CLI

Das Manifest nennt Installation und Bezugsweg je Anwendung. Codex erfasst verfügbare Paket- und Integrationsbefunde über Abschnitt 16. Fehlende Theme-Vorlagen bleiben nach Abschnitt 8 ein separater Befund.

Die folgende Liste legt Funktionsumfang, Referenzprodukte und die vorgesehenen Theme-Anschlüsse fest. Das Paketmanifest legt nach Zielsystemprüfung die Paket-IDs und Bezugswege fest. Firefox ist Standardbrowser. Der Installer versucht Brave Origin gemäß SRC-01 automatisch. Alle Standardzuordnungen per GUI und Konfiguration änderbar. Optionale Profile werden manuell gewählt.

| Funktion | Referenzprodukt und prüfbares Verhalten | Theme-Status und Anschluss |
|---|---|---|
| Passwortmanager | Proton Pass ist der Standard-Passwortmanager. Der Installer installiert die offizielle Proton Pass CLI (Befehl `pass-cli`) als Pflichtkomponente der Allround-Basis und prüft ihre Aufrufbarkeit als Zielbenutzer. Bei einem isolierten Fehler richtet der Installer den Desktop gemäß E-12 weiter ein und meldet die Pflichtkomponente als offen. | `exempt` für `pass-cli`, Terminalpalette als Ausgabeumgebung |
| Terminal | Kitty, GPU-beschleunigt auf geeigneter Hardware | Bei vorhandenem Anschluss Kitty, siehe THEME-01 |
| Shell und Prompt | Kitty startet in der Allround-Basis standardmäßig eine interaktive Zsh mit Completion, Vorschlägen, Highlighting und kompaktem Starship-Prompt. Textkonsole und interaktive SSH-Anmeldung verwenden weiterhin die bestehende Login-Shell des Benutzerkontos. Der Installer setzt die Shell ausschließlich in der Kitty-Konfiguration. | Bei vorhandenem Anschluss Zsh und Starship im bereits offenen Kitty über die Terminalpalette |
| Dateimanager | Dolphin mit Tabs, Vorschau, SMB/NFS/SFTP-Zugriff | Bei vorhandenem Anschluss Dolphin, Dateiliste und Dialoge über den geprüften Qt-Anschluss |
| Terminal-Dateimanager | Yazi | Vorhandenen Yazi-Anschluss nutzen. Die Wirkung zeigt sich im Terminal. |
| Browser | Firefox als Standardbrowser. Brave Origin über das Hersteller-RPM gemäß SRC-01 ergänzen, wenn der Bezug am Zielsystem funktioniert. Bis dahin regulärer Betrieb mit Firefox. | Vorhandene Firefox-Integration nach THEME-02. Brave Origin ist `exempt` mit optionalem Benutzer-Hook. |
| Editor | Kate mit Tabs und Syntaxhervorhebung | Bei vorhandenem Anschluss Kate, Oberfläche und Editorpalette |
| Terminaleditor | Neovim | Bei vorhandenem Anschluss Neovim, laufende Instanz mit nativer Integration |
| IDE (Entwicklungsprofil) | Zed aus dem Tumbleweed-RPM nach SRC-01. | Vorhandenen Anschluss gemäß THEME-06 auf realer Hardware prüfen. |
| Office | ONLYOFFICE Desktop Editors, Hersteller-RPM mit geprüftem Flatpak-Ersatz gemäß SRC-03 | `exempt` ONLYOFFICE Desktop Editors |
| PDF | Okular mit Formularen und Annotationen | Bei vorhandenem Anschluss Okular, Oberfläche und Werkzeugleisten |
| Bilder | Gwenview mit Vorschau und einfacher Bearbeitung | Bei vorhandenem Anschluss Gwenview, Oberfläche und Bedienelemente |
| Video | mpv mit Tastatursteuerung | Bei vorhandenem Anschluss mpv, sichtbares OSD im vorgesehenen Arbeitsablauf |
| Lokale Musik | Audacious | Bei vorhandenem Anschluss Audacious, Oberfläche der ausgelieferten Toolkit-Variante |
| Archive | Ark mit Dolphin-Integration | Bei vorhandenem Anschluss Ark, sichtbare archivbezogene Dialoge |
| Screenshot | Native DMS-Funktion über `dms screenshot` und Niri-Tastenkürzel | Bei vorhandenem Anschluss DMS-Auswahl gemäß THEME-01, Bilddatei bleibt unverändert |
| Aufnahme | GPU Screen Recorder als erste Wahl, wf-recorder als Alternative, falls Region/Ausgabe sowie Codec, Containerformat und Qualität damit vollständig konfigurierbar sind | Bei vorhandenem Anschluss GPU Screen Recorder für die ausgelieferte Oberfläche, `exempt` wf-recorder als CLI-Alternative mit Terminalpalette |
| Rechner | KCalc | Bei vorhandenem Anschluss KCalc |
| Systemmonitor | btop und KDE System Monitor | Bei vorhandenem Anschluss btop im laufenden Terminal und KDE System Monitor im laufenden Fenster |
| Virtuelle Maschinen (Profil Virtualization) | KVM/QEMU, libvirt, virt-manager | Bei vorhandenem Anschluss virt-manager im gewählten Profil, `exempt` KVM/QEMU und libvirt als Backend |
| Container (Entwicklungsprofil) | Rootful Docker | `exempt` Docker ohne mitgelieferte Projekt-GUI |
| Pakete | Zypper und bei genutztem Flatpak-Paketweg Flatpak CLI | `exempt` Zypper und Flatpak als CLI-Werkzeuge, Projektmenü folgt der Terminalpalette |
| Drucken und Scannen | CUPS und SANE, Druckeinstellungen über system-config-printer, einfacher Scan über Skanlite | Bei vorhandenem Anschluss system-config-printer und Skanlite für ihre jeweiligen Oberflächen, `exempt` CUPS und SANE als Backend |
| Snapshot-Verwaltung | Snapper, bestehende GUI bevorzugt. Snapper-GUI bzw. verfügbares openSUSE-Snapper-Frontend zuerst prüfen | Bei vorhandenem Anschluss tatsächlich ausgeliefertes Snapper-GUI, `exempt` Snapper als CLI |

CLI-Satz: ripgrep, fd, eza, bat, fzf, zoxide, dust, duf, procs, fastfetch, jq, yq, delta, lazygit, tealdeer, hyperfine, just, direnv, curl, wget, rsync, unzip, 7zip und shellcheck. Standardwerkzeuge erhalten. Git gehört zur Basis. Build-Werkzeuge für eigene Projekte des Nutzers gehören ausschließlich ins optionale Entwicklungsprofil, große Toolchains auf Abruf. Kein dedizierter Bildeditor oder Mail-Client. E-Mail über Webmail. Keine vorinstallierten Spiele-Clients, Gaming-Werkzeuge oder Wine. Technische Gaming-Kompatibilität durch funktionierende Grafikbeschleunigung, XWayland und das geeignete Anzeigeverhalten wahren.

**APP-01 · Pflicht.** Die Basis-Apps sind Bestandteil der Basis. Brave Origin folgt als nachholbare Komponente dem automatischen Versuch und Fortsetzungspfad nach SRC-01. Apps eines Zusatzprofils gehören zur jeweiligen Profilwahl. Fehlende Theme-Vorlagen ändern den Paketstatus nicht. Steam, Spiele, Codecs, Firmware und CLI-Werkzeuge ohne eigene Farboberfläche sind vom App-Theming ausgenommen. Die DMS-Spielesuche nutzt die DMS-Palette. Proton Pass bezeichnet die CLI mit lokalem Vault-Zugang.

## 10. Installation, nachladbare Softwareprofile und native Farbgestaltung

Ein Softwareprofil gilt nach erfolgreicher Installation und Verifikation aller zugehörigen Komponenten als installiert. Nach einem Teilfehler weist das Menü das Profil als unvollständig aus. Bereits vorhandene Pakete werden beim Wiederanlauf verifiziert, fehlende Bestandteile ergänzt. Unabhängig installierte Profile behalten ihren Status.

Die Erstinstallation läuft nach einem Aufruf ohne Profilwahldialog bis zur fertigen Allround-Basis durch. Normale Autorisierung für privilegierte Änderungen bleibt möglich. Die Basis umfasst Browser, Office, Medien, Desktopwerkzeuge, Git für den Konfigurationssync und technische Grafikkompatibilität. Zed, Docker und grundlegende Entwicklungswerkzeuge gehören ins Profil Development. Spieleclients und zusätzliche Spielelaufzeiten gehören ins Profil Gaming. Die Gruppenzuordnung für Docker erfolgt erst bei Installation des Entwicklungsprofils. Gast-Erkennung und passende Gastintegration gehören zur Basis. Die VM-Hostwerkzeuge KVM/QEMU, libvirt und virt-manager werden über das Profil Virtualization ergänzt.

Der Launcher-Eintrag „Software Profiles“ und der Befehl `nlz profiles` öffnen jederzeit dasselbe Menü. Eine einfache Terminalansicht genügt. Sie zeigt verfügbare Profile, enthaltene Pakete, Installationsstatus und Fehler. Auswahl und Bestätigung rufen dieselben idempotenten Paketmodule wie der Installer auf. Das Menü bleibt nach Abbruch oder Neustart erneut aufrufbar. Wiederholte Auswahl prüft und ergänzt den tatsächlichen Paketstand. Persönliche Einstellungen und andere Profile bleiben erhalten. Für Zed gilt THEME-06. Zed wird ausschließlich auf realer Hardware geprüft.

DMS und Matugen bestimmen in ihrer stabilen ausgelieferten Version die Farbtöne und die Stärke der Flächentönung. Projektadapter übernehmen die vorhandenen semantischen Farbrollen. Die native DMS-Auswahl bestimmt die Darstellung der Vorschau. Keine eigens entwickelte Galerie, simulierte Terminalvorschau oder zusätzliche Farbmischung. Wenn die native Auswahl sofort anwendet, gilt die ausdrückliche Bildauswahl als Bestätigung. Bloßes Navigieren durch Bilder darf keine irreversible Änderung auslösen.

Codex gleicht die installierten Pakete und die gespeicherte Profilwahl automatisch ab, soweit das Zielsystem verfügbar ist. Der Projektinhaber nutzt Launcher, Profile und Farbwechsel später im Alltag.


### Einfache Softwareprofile

Das Menü bietet drei unabhängig kombinierbare Einträge. Eine Auswahl installiert das jeweilige Paketbündel in einem Schritt. Das Menü zeigt den Inhalt vor der Bestätigung an.

| Profil | Inhalt und Verhalten | Verwendung |
|---|---|---|
| Development | Zed, Docker und grundlegende Entwicklungswerkzeuge. Weitere SDKs bei Bedarf. | Zed nur auf realer Hardware prüfen. Docker manuell starten. Die Gruppenzuordnung folgt E-05. |
| Gaming | Steam-Client und Valve Proton. Spiele erscheinen über vorhandene XDG-Einträge in der DMS-App-Suche. Kein Steam-Autostart. | Spiele, Konto und konkrete Proton-Version wählt der Projektinhaber in Steam. |
| Virtualization | KVM/QEMU, libvirt und virt-manager zum Betrieb eigener VMs. | Libvirt bei Bedarf aktivieren. Die Gastintegration gehört zur Basis und erfordert im Gast kein Hostprofil. |

Steam-Konto und Spielauswahl liegen beim Nutzer. Eine aktuelle, von Steam angebotene stabile Proton-Version ist der Ausgangspunkt. Titelspezifische Kompatibilitätswahl bleibt in Steam. Der Spiele-Launcher übernimmt Farben und Bedienung des vorhandenen DMS-Launchers. Prüfgrundlage für die Kompatibilitätskomponente ist [Valve Proton](https://github.com/ValveSoftware/Proton).

## 11. Dienste, Netzwerk und Peripherie

Bei fehlgeschlagenem VPN-Aufbau oder abgebrochener Portalwahl endet nur die betreffende Aktion. Bei Abbruch startet kein neuer Stream. Nach Ende des letzten Streams erlischt der native Aktivitätsindikator. Beim Wechsel des Wiedergabegeräts den vorhandenen Mikrofon-Mute-Zustand erhalten.

| ID | Vorgabe |
|---|---|
| NET-01 | DMS als Bedienoberfläche für NetworkManager verwenden. WLAN auflisten, verbinden, Signal und Sicherheitsstatus anzeigen. Kabelnetz bevorzugen. Projektvorgabe für gleichartige Default-Routen ist Ethernet vor WLAN. GUI für manuelle IP, Gateway, DNS und einfache Diagnostik von Verbindungsstatus, Route und Namensauflösung. Verbindungsparameter und Geheimnisse in nativen NetworkManager-Profilen. |
| NET-02 | DMS für VPN-Import und Bedienung verwenden. WireGuard und OpenVPN in NetworkManager einrichtbar und verbindbar. Für OpenVPN den passenden NetworkManager-Plugin im Manifest erfassen. Keine vorkonfigurierten Tunnel oder Zugangsdaten. Weitere VPN-Plugins optional. SMB, NFS und SFTP funktionsfähig; Avahi/mDNS bedarfsweise, kein konfigurierter zusätzlicher Dauer-Discovery-Dienst. SSH-Client aktiv nutzbar. |
| NET-03 | DMS bedient BlueZ für Kopplung, Wiederverbindung, Batterieanzeige bei verfügbaren Daten sowie manuelle Profil- und Codecwahl. Den zuletzt gewählten Bluetooth-Betriebszustand wiederherstellen. Bluetooth-Dateitransfer optional. KDE Connect installieren. Ein vorhandenes kompatibles Gerät kann der Projektinhaber bei der Nutzung verbinden. |
| AUDIO-01 | DMS bedient PipeWire und WirePlumber mit globalem Ausgaberegler, Mikrofonwahl und Mute. GUI und Tasten setzen Wiedergabe auf 0–100 %. Das OSD zeigt den angewendeten Wert und den Mute-Zustand. Externe Audio-Clients behalten eigene Regelung. Keine persistierten eigenen App-Routen oder Effekte. |
| AUDIO-02 | Voreinstellung beim Anstecken oder Verbinden geeigneter Kopfhörer automatisch auf das neue funktionsfähige Standardgerät umschalten. Ein nicht nutzbarer oder reiner Eingabeknoten wird ignoriert. Bei mehreren zeitgleich geeigneten Geräten zuerst kabelgebundene/USB-Kopfhörer, dann Bluetooth-Kopfhörer, dann andere externe Ausgänge, dann interner Ausgang. Bei zeitlich getrennten Ereignissen hat ein neu verfügbarer geeigneter externer Ausgang Vorrang. Manuelle Wahl gilt bis zum nächsten geeigneten Geräteereignis. Nach Abziehen auf den zuvor gewählten verfügbaren Ausgang, sonst auf die Prioritätsliste zurückfallen. Mikrofonwahl unabhängig von Wiedergabe behandeln. |
| MEDIA-01 | Übliche freie und proprietäre Codecs einschließlich H.264, H.265, AAC, MP3, Opus, VP9 und AV1 für die übliche Wiedergabe berücksichtigen. Geeignete GPU-Beschleunigung bevorzugen. Software-Fallback verfügbar halten. Region oder Ausgabe aufnehmen, Codec, Containerformat und Qualität wählbar. Gemeinsames Portal zeigt Auswahl für Bildschirm und Fenster, erhält live die Palette und respektiert Abbruch. |
| MEDIA-02 | Dateiauswahl über das native oder konfigurierte Portal, soweit von der App unterstützt. FileChooser über KDE-Backend und allgemeines GTK-Fallback, ScreenCast über GNOME. Portalfunktionen im Konfigurationsmanifest zuordnen. Codex kann aktivierte Backends mit vorhandenen Systemmitteln auslesen. |
| DEV-01 | CUPS dauerhaft betriebsbereit, Netzwerkdrucker und erweiterte Einstellungen. SANE und einfacher grafischer Scan. Geräteerkennung und Basiseinrichtung für unterstützte Modelle. Physische Peripherie erprobt der Projektinhaber bei Bedarf im Betrieb. |

## 12. Boot, Sperre und Sicherheitszustand

Passwortanmeldung und Passwort-Fallback sind reguläre Funktionen. Der Projektinhaber nutzt sie bei der Bedienung, einschließlich vorhandenem Fingerabdrucksensor. In Berichte gelangen keine Zugangsdaten, Schlüssel oder biometrischen Vorlagen.

- Zulässiger Bootpfad ist x86-64-UEFI mit systemd-boot und nativer openSUSE-Snapshot-Integration über `sdbootutil`. Secure Boot ist optional; aktivierter und deaktivierter Zustand sind zulässig und werden erfasst. Legacy-BIOS, GRUB2, GRUB2-BLS und andere aktive Bootloader führen zu Exit `3` im Preflight. Der Projektinhaber stellt die vorhandene Bootbasis bereit und kontrolliert die Secure-Boot-Einstellung. Codex prüft sie vor dem nlzOS-Lauf, ohne sie zu ändern. Signatur und tatsächliche Ladefähigkeit eingesetzter proprietärer GPU-Treiber nach dem tatsächlichen Secure-Boot-Status prüfen. Bei aktiviertem Secure Boot und einem Konflikt mit Hibernate Secure Boot aktiv lassen und den Befund nach PWR-03 dokumentieren.
- `greetd` und Dux Greeter als einzige grafische Anmeldung, kein Autologin. Ein interaktiver Desktopbenutzer gleichzeitig. Passwort über native PAM-Richtlinien mit Distributionsverhalten bei Fehlversuchen. Für Anmeldung und Entsperren die dokumentierten Fingerabdruckfunktionen von Dux Greeter und DMS verwenden. Voraussetzung sind ein kompatibler Sensor, fprintd, die PAM-Integration der Distribution und ein eingeschriebener Finger. Passwort in beiden Pfaden verfügbar halten. sudo und Polkit verwenden ihre native PAM-Richtlinie ohne projektspezifische biometrische Erweiterung. FIDO2 optional. Der Greeter nutzt die Präsentationskonfiguration gemäß SEC-03.
- DMS-Sperre über sichere Wayland-Sitzungssperre. Jeder Ausgang einschließlich neu angeschlossener Ausgänge bleibt gesperrt. Uhr und Passwort, unterstützter Fingerabdruck und einfache Mediensteuerung, gleiches Layout pro Ausgabe. Wallpaper unscharf, keine Benachrichtigungen auf gesperrter Sitzung. Die native Reaktion nach Deckelöffnung und Aufwachen gemäß Abschnitt 7 dokumentieren.
- GNOME Keyring als Secret Service, PAM-Entsperrung bei Passwortanmeldung. Bei biometrischer Anmeldung bleibt ein passwortgebundener Keyring gesperrt, bis das Benutzerpasswort dafür vorliegt. OpenSSH-Agent als optional aktivierbarer systemd-Benutzerdienst, ohne automatisch hinzugefügte private Schlüssel.
- **SEC-02 · Pflicht.** Der Preflight inventarisiert die vorhandene Distributions-Firewall und belässt ihren Zustand gemäß E-05. Für die systemweite Zugriffskontrolle gilt E-16. Kein automatisch geöffneter eigener Netzwerkdienst. Native Dienste und ihre Listen-Ports im Betriebsbericht aufführen. SSH-Server ist manuelles Opt-in, standardmäßig inaktiv. Für das aktivierte Projektprofil gilt Key-only mit deaktiviertem Root-Login. Das System einschließlich Home und persistentem System-Swap bleibt unverschlüsselt. Einrichtung von LUKS, TPM2-Entsperrung und Migration verschlüsselter Bestandsinstallationen liegen außerhalb des Auftrags.
- `sudo` und Shell-integrierter Polkit-Agent. Veränderte Berechtigungen eng auf die erforderlichen nativen Aktionen begrenzen. Rootful Docker mit `docker`-Gruppe für den Zielnutzer gemäß Auftrag. Codex vermerkt diese Gruppenmitgliedschaft als root-äquivalente Berechtigung des optionalen Profils. Der Projektinhaber hat diese Berechtigung in E-05 für das gewählte optionale Development-Profil akzeptiert. Standardautorisierung für libvirt. CUPS und Systemdienste mit nativen Benutzern und Rechten. Greeter und Theme aus validierten lokalen Daten. Keine Root-Shell in der Sitzung, keine Klartextgeheimnisse im Repo oder Journal. Telemetrie und Journal gemäß Anwendungs-/Distributionsdefaults.

### Login und Farbgrenze

**SEC-01 · Pflicht.** Native Passwortanmeldung, Wayland-Sperre, Passwort-Fallback und PAM-/Polkit-Trennung einrichten. Bei kompatiblem und eingerichtetem Sensor native Anmeldung und Entsperren per Fingerabdruck anbieten. Codex prüft Konfiguration und Dienste automatisch, soweit möglich. Physische Fingerabdruckfunktionen erprobt der Projektinhaber später bei der Nutzung des Convertibles.

**SEC-03 · Pflicht.** Das Systemmodul installiert die feste dunkle Greeter-Konfiguration des Lieferstands als Systemdatei. Paketierten Greeter unter dem vorgesehenen Dienstkonto betreiben. Konfiguration und referenzierte Assets aus der Projektfreigabe gehören Root, sind für das Greeter-Konto lesbar und nur für die Systemverwaltung schreibbar. `/var/lib/nlz/` dient dem Installationsstatus. Der Projektinstaller erlaubt dem Desktop-Benutzer darin keinen Schreibzugriff für Greeter-Daten. Der Basispfad benötigt weder einen eigenen privilegierten Helfer noch eine erweiterte sudo-/Polkit-Regel.

Für Tumbleweed die paketierten systemd-Definitionen für das Konto `greeter` verwenden. In `/etc/greetd/config.toml` gilt VT 1 und eine `[default_session]` mit `user = "greeter"` und `command = "dms-greeter --command niri -C /etc/greetd/niri.kdl"`. `/etc/greetd/niri.kdl` folgt der dokumentierten Dux-Vorlage für den Greeter-Compositor und enthält `de(nodeadkeys)`. Die eingerichtete Benutzer-Sitzung verwendet den paketierten Desktop-Eintrag mit `Exec=niri-session`. Das Modul `session` prüft Konto, PAM-Pfad, Greeter-TOML, Niri-KDL, Geräte-/Sitzungspfad und Rechte. Danach `greetd.service` für den Start aktivieren. Der erste sofortige Start erfolgt ausschließlich nach dem Abschlussdialog in Abschnitt 4. Für Diagnose sind `systemctl status greetd`, `journalctl -b -u greetd` und `dms-greeter status` vorgesehen.

Die feste Projektpalette wird aus den nativen Greeter-Eingabedateien `/var/cache/dms-greeter/settings.json` und `/var/cache/dms-greeter/colors.json` gelesen. Beide Dateien sind reguläre Projektdateien mit `root:greeter` und Modus `0640`. Das Cache-Verzeichnis gehört `root:greeter` mit Modus `3770`. Das Greeter-Konto kann dort seine eingebettete UI extrahieren und Laufzeitdateien anlegen. Das Sticky Bit schützt die beiden root-eigenen Eingabedateien auch vor Ersetzen. Die lokale tmpfiles-Konfiguration setzt diese Rechte dauerhaft und übernimmt die paketierte Einrichtung von `/var/lib/greeter` wie ausgeliefert. Das Desktop-Konto erhält für diesen Pfad weder Gruppenmitgliedschaft noch eine Home-ACL. Die Greeter-Konfiguration verweist für den Hintergrund ausschließlich auf lesbare Projekt-Assets. `dms-greeter install`, `enable` und der volle `sync` werden im Installer nicht aufgerufen. Der native Sync würde je nach Modus laufende Benutzereinstellungen verknüpfen, ACLs setzen oder den Dienst sofort starten. Die Anmeldung nutzt die konfigurierte systemweite PAM-Integration nach SEC-01. Falls für eingerichteten Fingerabdruck eine native PAM-Anpassung durch Dux erforderlich und vom Paketstand unterstützt ist, dafür ausschließlich `dms-greeter sync --auth` verwenden. Den Passwort-Fallback und die Beschränkung auf den Greeter-PAM-Pfad vor der Aktivierung prüfen. Eine spätere dynamische Greeter-Palette setzt die ausdrückliche Erweiterung gemäß E-04 voraus. [Dux Greeter – Installation](https://duxlabs.dev/docs/dms-greeter/installation) · [Dux Greeter – Konfiguration](https://duxlabs.dev/docs/dms-greeter/configuration) · [Dux Greeter – Laufzeit und Cache](https://github.com/duxlabs-dev/dux-greeter) · [Niri – Sitzungseintrag](https://github.com/niri-wm/niri/blob/main/resources/niri.desktop)

## 13. Konfiguration und Git-Synchronisation

Im Sync-Konflikt bleibt die lokale Desktopkonfiguration nutzbar. Lokal gültige Änderungen werden weiterhin auf main festgehalten. Remote-Daten vor dem Anwenden vollständig auf Schema und Positivliste prüfen. Bei fehlgeschlagener Validierung bleiben aktive Einstellungen und lokaler Branch unverändert. Manuelle Konfliktauflösung und ein erneuter Push oder Pull müssen auch nach Ab- und Anmeldung möglich sein.

### Datei- und Dienstvertrag

| Pfad oder Ort | Zweck |
|---|---|
| `$XDG_CONFIG_HOME/nlz/settings.toml` | Eigene Nutzereinstellungen |
| `$XDG_CONFIG_HOME/nlz/hardware.toml` | Lokale Datei-Overrides für Capabilities und Geräteprofil |
| `$XDG_STATE_HOME/nlz/` | Konfigurationszustand, Hardware-Cache und Sync-Status |
| `$XDG_CACHE_HOME/nlz/` | Reproduzierbare Vorschauen und temporäre Suchdaten, keine wiederverwendete Palette |
| `$XDG_DATA_HOME/nlz/` | Von nlzOS verwaltete Wallpaper und Daten. Der Dotfiles-Checkout liegt im chezmoi-Quellverzeichnis. |
| `$XDG_RUNTIME_DIR/nlz/` | Sitzungssperren, kurzfristiges Staging und Benutzerschnittstellen |
| `/var/lib/nlz/` | Systemseitiger Installationsstatus |
| Native App-Pfade | Über Includes oder ausgewiesene Schlüssel integrieren. Konkrete Pfade, Rechte und Schreiber aus dem Komponentenmanifest. |

Wenn XDG-Variablen fehlen, Standardpfade des Benutzers anwenden. Flüchtige Sitzungsdaten liegen in der Benutzer-Runtime. Eigene private Konfiguration und Zustand nur für den Eigentümer les- und schreibbar. Die Greeter-Grenze ist in SEC-03 festgelegt. Ein einziger Validator für GUI-Speicherung und manuelles Reload. Unbekannte eigene Schlüssel, Versionskonflikte, ungültige Typen oder widersprüchliche Werte führen zur atomaren Ablehnung. Letzte gültige Änderung bleibt aktiv. GUI schreibt gültige Änderungen sofort und löst die Laufzeitwirkung aus. Dateiedits eigener Komponenten werden durch `nlz config reload` aktiviert. Native Auto-Reload-Ausnahmen pro Komponente dokumentieren. Migration und Reset manuell nach Vorlage und Sicherung, ohne Sitzungsneustart für laufzeitfähige Einstellungen.

Defaults für die eigenen gemeinsam genutzten Einstellungen:

```toml
schema_version = 1

[appearance]
mode = "dark"
scheme = "default"
ui_font = "Noto Sans"
ui_size_pt = 11
mono_font = "JetBrains Mono"
mono_size_pt = 11
icon_theme = "Breeze"
cursor_px = 24
reference_output = "auto"
wallpaper_mode = "shared"

[desktop]
panel_edge = "top"
panel_visibility = "visible"
panel_style = "continuous"
panel_height_px = 36
dock = false
gap_px = 8
radius_px = 8
border_px = 2
focus = "click"

[power]
ac_profile = "balanced"
battery_profile = "power-saver"
lock_ac_s = 600
lock_battery_s = 300
suspend_ac_s = 1800
suspend_battery_s = 900
battery_warning_pct = [15, 5]

[devices]
removable_storage = "ask"
auto_audio_switch = true

[sync]
push_enabled = false
```

- Schema v1 verwendet die oben genannten Typen. Zeiten ganzzahlig in Sekunden und größer als null. Suspend später als Sperre je Stromquelle. Warnschwellen streng fallende ganze Prozente von 1 bis 99. Größen positive ganze Werte, Abstand/Radius/Rahmen dürfen null sein. Zulässige Modi und Hardware-Capabilities ausdrücklich im Schema ablegen. Native Skalierungs- und Ausgabeprofile sowie Dateien außerhalb dieser Einstellungsgruppe behalten native Formate. Referenzausgabe `auto` initial mit eingebautem oder primärem verfügbarem Ausgang belegen, anschließend explizit identifizierbar. Konfiguration für genaue Wallpaper-Pfade, Ausgabeprofile, Hardwaretreiber und andere maschinenbezogene Felder bleibt lokal.
- Benutzerbefehle: `nlz config validate [PATH]`, `nlz config reload`, `nlz sync status`, `nlz sync push`, `nlz sync pull`. `config validate` verändert keinen Zustand. Reload meldet angewendete oder abgelehnte Version. Der Sync-Status zeigt den lokalen Git-Zustand und das konfigurierte Remote. Es gelten die gemeinsamen Rückgabewerte des Installations- und Befehlsvertrags.

### Gemeinsame DMS-Vorgaben und lokale Ausnahmen

`settings.json` bleibt die native DMS-Hauptdatei am aktuellen XDG-Konfigurationspfad. Altnamen wie `DankMaterialShell` dienen nur der Upstream-Kompatibilität. Der nlzOS-Quellstand verwendet die aktuellen Pfade.

chezmoi verteilt die gemeinsamen DMS-Einstellungen als `~/.config/dms/config.d/10-project.json` aus dem öffentlichen Dotfiles-Repository. Die optionale Datei `~/.config/dms/config.d/90-local.json` enthält ausschließlich gerätespezifische Abweichungen. Sie gehört dem Nutzer auf diesem Gerät und ist aus Zielverwaltung und Export ausgeschlossen. Der Installer lässt sie bei Einrichtung, Wiederanlauf und Projektupdates bestehen. Es wird kein exakter Verzeichnisabgleich verwendet, der unbekannte Drop-ins entfernen würde.

DMS lädt die Drop-ins nach der Hauptdatei in lexikografischer Reihenfolge. Ein in beiden Dateien definierter Schlüssel erhält den Wert aus der lokalen Datei. Nach Entfernen des lokalen Schlüssels gilt wieder der aktuelle Projektwert, sofern kein weiteres Drop-in ihn überschreibt. Bei der Erstinstallation wird das Verzeichnis vor dem ersten DMS-Start angelegt. Bei einer bereits laufenden Sitzung wird der dokumentierte einmalige DMS-Neustart zur Aktivierung des neu angelegten Verzeichnisses berücksichtigt.

Bei ausdrücklich lokalen Anpassungen den Schlüssel in der lokalen Datei setzen. DMS schreibt bei GUI-Änderungen den wirksamen Wert in die zuständige Datei. Ein in `90-local.json` definierter Schlüssel bleibt beim Export lokal. Einen neu in `settings.json` gespeicherten Wert übernimmt der Projektinhaber bei gewünschter gemeinsamer Nutzung bewusst in die gemeinsame Quelldatei. Die Sync-Integration übernimmt freigegebene Änderungen der gemeinsamen Vorgaben aus ihrer Quelldatei. Ein zusammengeführter effektiver Wert aus der lokalen Datei darf dadurch nicht im öffentlichen Repository landen. [DMS – Drop-in Settings Files](https://duxlabs.dev/docs/2.2/dms/managing)

### Git-Vertrag

1. Ein einziges öffentliches chezmoi-Repository auf GitHub ist die maßgebliche Quelle für portable Benutzer-Dotfiles und Desktop-Einstellungen. Die persönlichen Einstellungen des Projektinhabers sind die ausgelieferten Standardwerte. `noeltz/nlzOS` liefert Systeminstaller und Integration, `noeltz/dotfiles` den distributionsübergreifenden chezmoi-Quellstand auf `main`. Das Hauptprojekt referenziert nur URL und den für eine frische Installation geprüften Commit. Das TOML-Beispiel unter „Datei- und Dienstvertrag“ beschreibt die Struktur der eigenen `settings.toml`. Operative Defaults, App-Dotfiles und benutzerspezifische Templates werden ausschließlich aus der zentralen Quelle ausgeliefert. Die lokal benötigten Checkouts und angewendeten Dateien sind Arbeitskopien.
2. Beim Erstlauf den geprüften öffentlichen Dotfile-Stand ohne Anmeldung abrufen und die Bootstrap-Regel aus Abschnitt 4 anwenden. Auf eingerichteten Geräten bleibt das öffentliche Dotfiles-Repository das Sync-Ziel. Der lokale Wiederanlauf einer Installerrevision darf einen weiterentwickelten Dotfile-Stand nicht zurücksetzen. Bei einem validierten GUI-Edit oder einer expliziten Übernahme portabler Änderungen aus einer Zieldatei den zentral verwalteten Quellstand aktualisieren. Für schreibende Geräte eine autorisierte Git-Identität und GitHub-Schreibberechtigung einrichten und `push_enabled` aktivieren. Git-Autor- und Committeradresse sind öffentliche Commit-Metadaten. Dafür die im GitHub-Konto angezeigte Noreply-Adresse je Repository konfigurieren. Während der Entwicklung richtet der Projektinhaber die GitHub-Repositories ein und führt Pushes durch. Codex bereitet die lokalen Commits vor. Weitere Geräte übernehmen freigegebene Änderungen ausschließlich nach manuellem `nlz sync pull`. Hardwarezustand, Clipboard, persönlicher Browserprofil-Inhalt, entschlüsselte Inhalte und erzeugte Theme-Dateien bleiben lokal. Portable Firefox-Vorgaben gehören gemäß CONF-04 zum zentralen Quellstand.
3. Lokale Änderungen sind auch offline möglich. `nlz sync push` veröffentlicht auf ausdrücklichen Aufruf. `nlz sync pull` führt die Quellprüfung und den Fast-forward gemäß E-19 aus und wendet den geprüften Stand über chezmoi an. Anmeldung, Konfigurationsänderungen und Wiederverbindung starten keinen Push oder Pull. Bei Divergenz oder ungültigem Remote-Stand anhalten. Nach manueller Klärung den betreffenden Befehl erneut aufrufen. Git-Zugangsdaten bleiben bei OpenSSH oder Keyring.

**Quellprüfung vor Pull.** Im lokalen chezmoi-Git-Checkout vor jedem Abruf `git status --porcelain=v1 --untracked-files=all` auswerten. Vorgemerkte Änderungen, nicht vorgemerkte Änderungen und nicht ignorierte neue Dateien blockieren den Aufruf. Terminalmeldung auf Englisch mit dem Checkout-Pfad, den betroffenen Pfaden und dem Hinweis, die Änderungen bewusst zu committen oder zu verwerfen und `nlz sync pull` erneut aufzurufen. Exit `5` gemäß INST-03. Ohne automatischen Stash, Commit, Rebase oder Reset abbrechen. Vor dem Abbruch weder den Remote-Stand abrufen noch den Checkout oder die verwalteten Zieldateien ändern.

Bei sauberem Checkout den Stand von `main` aus dem freigegebenen öffentlichen Remote abrufen und nach dem bestehenden Vertrag validieren. Nur per Fast-forward integrieren. Steht der lokale Branch vor dem Remote, die lokalen Commits erhalten. Den Pull vor Anwendung auf die Zieldateien mit Exit `5` und Hinweis auf den ausstehenden manuellen Push beenden. Der nach erfolgreicher Quellprüfung manuell ausgelöste chezmoi-Abgleich wendet die freigegebenen verwalteten Zieldateien an. Direkte Änderungen an diesen Zieldateien werden im Rahmen der bestätigten Dateiverwaltung ohne erneute Bootstrap-Sicherung ersetzt. Ungemanagte Dateien, der lokale DMS-Drop-in und die Systemrichtlinie nach CONF-04 liegen außerhalb dieses Abgleichs. [Git – Statusformat](https://git-scm.com/docs/git-status) · [Git – Fast-forward](https://git-scm.com/docs/git-merge)

### Pflichtumfang des Dotfiles-Repositories

**CONF-05 · Pflicht.** `noeltz/dotfiles` liefert den unten festgelegten portablen Benutzer-Quellstand. Das Komponentenmanifest erfasst pro verwalteter Datei den Zielpfad, den Besitzer, die Paket- oder Profilbedingung und den vorgesehenen Reload. Der Quellstand gehört zum Git-Abgleich gemäß CONF-02. Geräteabhängige Einstellungen und erzeugte Dateien liegen im lokalen Zustand.

| Bereich | Verbindlicher Quellinhalt |
|---|---|
| Niri | Gemeinsame Sitzungseinstellungen, Tastenkürzel und portable Fensterregeln. Gerätespezifische Ausgabe-, Skalierungs- und Eingabeabweichungen bleiben lokal. |
| DMS | Gemeinsame Shell-Voreinstellungen und `10-project.json` nach der Drop-in-Regel. `90-local.json`, Geräte-Overrides und von DMS erzeugter Zustand bleiben lokal. |
| Dux Search | Portable TOML-Vorgaben für die Dateinamensuche gemäß SHELL-02. Home-Pfad aus chezmoi-Daten ableiten. Der erzeugte Index bleibt lokal. |
| Matugen | Vorhandene freigegebene Vorlagen und Hook-Konfiguration. Erzeugte Farben und geräteabhängige Wallpaper-Pfade bleiben lokal. |
| Sitzungsvariablen | `~/.config/environment.d/60-nlzos.conf` aus dem zentralen Quellstand nach CONF-06. |
| Kitty | Portable Terminalkonfiguration, Theme-Includes und interaktiver Shell-Einstieg. |
| Zsh und Starship | Gemeinsame Shell-Startdateien, Aliase, Completion- und Prompt-Vorgaben sowie portable Konfigurationen der ausgelieferten CLI-Werkzeuge. Die Login-Shell des Benutzerkontos richtet sich nach Abschnitt 9. |
| Ausgelieferte Anwendungen | Im Komponentenmanifest ausgewiesene portable App-Voreinstellungen, Theming-Dateien und die Firefox-Quellrichtlinie gemäß CONF-04. Persönliche Browserprofile, private Inhalte, App-Caches und gerätespezifischer Zustand bleiben lokal. |
| Zusatzprofile | Gemeinsam gepflegte Einstellungen der tatsächlich zum Profil gehörenden Apps. Anwenden nur bei ausdrücklich aktiviertem Profil und verfügbarer zugehöriger App. |

Bei Erstinstallation, Projektabgleich und manuellem Pull wird die für dieses Gerät gespeicherte Profilwahl für die Zielauswahl verwendet. Für bislang nicht aktivierte Zusatzprofile legt chezmoi keine zugehörigen Zieldateien an. Wird das Profil über den vorgesehenen Profilpfad aktiviert, verifiziert der Installer zuerst die benötigte App und wendet die zugehörigen portablen Vorgaben im selben abgeschlossenen Profilabgleich an. Die Profilwahl selbst wird zwischen Geräten nicht synchronisiert. Die initiale Sicherungsregel für bereits vorhandene verwaltete Dateien und die weitere Hoheit von chezmoi gelten nach Abschnitt 4.

### Portable Firefox-Vorgaben

**CONF-04 · Pflicht.** Das öffentliche `noeltz/dotfiles` ist die einzige Quelle für die gemeinsam freigegebenen Firefox-Voreinstellungen und Richtlinien. Im Repository die deklarative Richtliniendatei unter `system/firefox/policies.json` ablegen. Den Pfad in `.chezmoiignore` von den normalen Home-Zielen ausschließen. Projektseitige portable Einstellungen, die Firefox über die Richtlinie `Preferences` unterstützt, dort mit dem Status `default` verwalten. Eine Sperre mit `locked` erfordert eine eigene bestätigte Richtlinie. Die für die gewählte DMS-Theming-Integration benötigten portablen Vorlagen können im selben Quellstand stehen. Das Firefox-Profil selbst, einschließlich `prefs.js`, Verlauf, Cookies, Logins, Sitzungsdateien und persönlichen Erweiterungsdaten, bleibt auf dem Gerät. Ein Testprofil wird lokal erzeugt.

Das nlzOS-Systemmodul liest die Richtliniendatei aus dem mit der aufgerufenen nlzOS-Revision gebundenen und geprüften Dotfile-Commit. Den JSON-Wurzelwert, die zulässigen Richtlinien und deren Werttypen anhand der freigegebenen Festlegungen für das ausgelieferte Firefox-RPM prüfen. Die geprüfte Datei als systemweite Konfiguration unter `/etc/firefox/policies/policies.json` mit Eigentümer `root:root` und Modus `0644` anwenden. Vorhandene abweichende Systemdateien nach der Sicherungsregel aus Abschnitt 4 behandeln. Der jeweils synchronisierte Benutzer-Checkout und `nlz sync pull` ändern den systemweiten Pfad nicht. Neue Richtlinien gelten ab der nächsten freigegebenen Installation oder dem bewusst gestarteten Projektabgleich und werden beim regulären Firefox-Start geprüft. Der Wallpaper-Wechsel folgt weiterhin THEME-02 in der laufenden Instanz. [Mozilla – policies.json unter Linux](https://support.mozilla.org/en-US/kb/customizing-firefox-using-policiesjson) · [Mozilla – Preferences](https://mozilla.github.io/policy-templates/#preferences) · [chezmoi – Ausschluss von Zielpfaden](https://www.chezmoi.io/reference/special-files/chezmoiignore/)

### Sensible Werte in der öffentlichen Konfiguration

Pro Geheimnis genau einen Bezugsweg im Komponentenmanifest angeben. Bevorzugt speichert die Konfiguration eine Proton-Pass-Referenz mit neutralem Bezeichner. Ein dafür vorgesehener Prozess löst sie bei Bedarf über `pass-cli` auf. Persönliche E-Mail-Adressen, Passwörter und Tokens dürfen weder als Klartextwert noch als Teil eines Dateinamens, Referenznamens, Logs oder Commit-Kommentars veröffentlicht werden. Git-Zugang und Proton-Pass-Anmeldung werden lokal eingerichtet. Die Installation von `pass-cli` ist auch ohne vorhandene Vault-Sitzung verpflichtend. Die Allround-Basis richtet sich bei einem isolierten CLI-Fehler gemäß E-12 weiter ein. Der Benutzer meldet sich zur Nutzung seines Vaults separat an.

Für Anwendungen, die eine sensible Konfigurationsdatei benötigen, ist eine mit chezmoi/age verschlüsselte Quelldatei vorgesehen. Entschlüsselungsidentitäten werden geräteseitig außerhalb von Git bereitgestellt. Nur die verschlüsselte Quelle darf in den Git-Index gelangen. Lokal benötigten Klartext mit nutzerbeschränkten Rechten ablegen und beim Sync ausschließen. Ohne Vault-Anmeldung oder passenden Schlüssel bleibt die öffentliche Grundinstallation nutzbar. Nur die betroffene optionale Integration meldet fehlenden Zugriff und ist nach Bereitstellung erneut anwendbar. Projektinstaller und Systemupdates benötigen keinen Zugang zum persönlichen Vault.

**CONF-01 · Pflicht.** Lokale Konfiguration und DMS-Drop-ins auf Schema, Dateibesitz und Priorität prüfen. Nutzereinstellungen wirken lokal nach den vorgesehenen Reload-Pfaden. **CONF-02 · Bedingt bei eingerichteter Synchronisation.** Push und Pull durch ausdrückliche Befehle, Fast-forward und Stopp bei Divergenz oder ungeklärten Änderungen im lokalen Quell-Checkout gemäß E-19. **CONF-03 · Bedingt bei konfiguriertem Geheimnisbezug.** Vault und verschlüsselte Quellen nach Vertrag behandeln. Die Basis bleibt bei gesperrtem Vault nutzbar.

## 14. Updates, Snapshots und Wiederherstellung

Der Wartungswrapper aktualisiert RPMs aus den freigegebenen stabilen Quellen mit `zypper dup` und optional Flatpaks. Direkt bezogene Artefakte werden über einen bewusst gestarteten Projektabgleich auf den geprüften Stand der aufgerufenen nlzOS-Revision aktualisiert. `nlz update` allein aktualisiert diese Artefakte nicht. Für eine neue Projektrevision wird der veröffentlichte Update-Einzeiler mit `u` bewusst erneut aufgerufen. Das vorhandene lokale `bash i` setzt die in dieser Startdatei referenzierte Revision fort. Der Bootstrap meldet vor Änderungen die bisher installierte und die aufgerufene Projektrevision. Für Benutzer-Dotfiles wendet das Projekt den chezmoi-Quellstand an. Für geänderte Systemdateien gilt die separate Installer-Sicherungsregel aus Abschnitt 4.

Update, Erstinstallation und Profilinstallation verwenden dieselbe hostweite Sperre für schreibende Projekt-Paketaktionen. Bei freiem System, aber belegter nativer Paketmanagersperre Ursache und Wiederanlaufweg ausgeben. Nach einem erfolgreichen RPM-Update mit Flatpak-Teilfehler darf die Wiederholung die bereits erfolgreiche RPM-Transaktion nicht rückgängig machen. Zweiteilige Ergebnisse separat ausweisen.

- Native openSUSE-Subvolumes, Mount-Optionen und Zypper/Snapper-Integration nach INST-01. Aufbewahrung, Timeline-Einstellung und automatische Bereinigung folgen dem festgehaltenen Distributionssetup. Der Root-Rollback muss Nutzerdaten in Home erhalten. Die vorhandene Platzierung von Home übernimmt nlzOS aus dem Standardlayout. Zusätzliche Snapper-Konfiguration für Home liegt außerhalb des Auftrags. Root-Pakettransaktionen sollen ein natives pre/post-Paar erzeugen. Gibt es native Integration, verwendet der Wrapper diese und erzeugt kein eigenes zweites Paar. GUI für Anlegen und dateibezogene Wiederherstellung über vorhandene Snapper-/Polkit-Schnittstellen. Root-Rollback über das Bootmenü und Snapper mit anschließender Systemprüfung.
- `nlz update [--flatpak]` wird durch den Nutzer gestartet. Ausschluss einer parallelen Projektaktualisierung, Prüfung von Root- und Boot-Speicher, verfügbaren Btrfs-Ressourcen, Paketmanagerzustand und fehlenden Quellfreigaben. Vor Änderungen den nativen Resolver die Transaktion berechnen lassen. Bekannte Download-/Installationsgröße und vorhandene Daten-/Metadaten-Reserve prüfen. Als Projektsicherheitsreserve vor schreibendem Lauf mindestens 2 GiB nutzbarer Root-Restplatz über der geschätzten positiven Belegung vorsehen. Bei unbekannter Größenabschätzung Ursache melden und die Prüfung im Runbook mit nativen Tools durchführen. Keine automatischen Repository- oder Vendor-Wechsel. Dann `zypper dup` mit nativer Bestätigung, nach Erfolg optional Flatpak-Update. Neustartbedarf anhand nativer Zustandsabfrage und Kernelwechsel melden. Bei nicht sicher bestimmbarem Neustartbedarf diesen Status ausweisen.
- Update-Rückgaben folgen dem gemeinsamen CLI-Vertrag. Eine fehlgeschlagene RPM-Stufe ohne zuvor verifizierten Änderungserfolg ergibt `5`. Wurden RPMs erfolgreich aktualisiert und scheitert danach die Flatpak-Stufe, ergibt der Aufruf `7`. Bei fehlgeschlagener RPM-Stufe Flatpak überspringen. Journal und Terminal geben Teilschritte und den Snapshot-Bezug an. Distributionstimer für Snapper-Aufräumen und TRIM belassen. Keine zeitgesteuerten Updateprüfungen oder -installationen. Wartung ansonsten manuell. Stock-Paketcache, Standardpfade für Docker/libvirt, Distributionsregeln für Kernelretention und Btrfs. SMART-/NVMe-Diagnostik manuell per CLI.
- Das Runbook dokumentiert die Snapshot-Auswahl im systemd-boot-Menü. Snapshot-IDs aus `snapper -c root list` den Einträgen mit `sdbootutil list-entries <Snapshot-ID>` zuordnen. Einen bekannten Root-Snapshot aus dem Menü starten, den gestarteten Stand prüfen und mit der nativen Snapper-Integration per `snapper rollback` dauerhaft übernehmen. Nach dem nächsten regulären Neustart den aktiven Root-Stand erneut prüfen. Flatpaks, direkt installierte Dateien und andere Btrfs-Ausschlüsse nur im Rahmen tatsächlich festgestellter Einhängungen und Snapshots wiederherstellbar. Bei alten Root-Snapshots neben neuerem Home App-Kompatibilität prüfen. Keine garantierte Anwendungskonsistenz aktiver Workloads. Keine zusätzliche Recovery-Distribution.
- Manueller rsync-Sicherungs- und Wiederherstellungsablauf nur für persönliche Dateien und eigene Benutzerkonfiguration auf unverschlüsseltem externem Medium. Sicherungsquelle und Ziel vor Ausführung prüfen, keine automatische Zielbereinigung. Beim manuellen Restore ein leeres Zielverzeichnis verwenden und die wiederhergestellten Dateien kontrollieren. Physischer Schutz des Mediums. Restore nach manueller Neuinstallation. Systemzustand, Container-Volumes, VMs und Ausfall der Backup-Platte sind außerhalb des Sicherungsumfangs. Git-Konfigurationssync ersetzt kein Backup.

### DMS warten und diagnostizieren

DMS, Quickshell und Begleit-RPMs werden bei `nlz update` über die gemeinsame native Tumbleweed-Transaktion mit `zypper dup` aktualisiert. Dux dokumentiert zusätzlich `zypper update dms` für die isolierte Paketpflege und `dms update` für manuelle Installationsarten. Im nlzOS-Betrieb gilt der gemeinsame Paketpfad. War DMS von einer erfolgreichen Transaktion betroffen, im Terminal eine neue Niri-Anmeldung oder in der laufenden Sitzung `dms restart` anbieten. Ein Neustart der Shell erfolgt durch den Nutzer. Wenn ein manuell aufgerufener Dux-Befehl zur Rechteerhöhung eine Auswahl benötigt, kann der Nutzer mit `DMS_PRIVESC=sudo` das im Projekt vorgesehene Werkzeug ausdrücklich wählen. [Dux Installer – Rechteerhöhung](https://duxlabs.dev/docs/duxinstall#privilege-escalation)

Das Runbook nennt `systemctl --user status dms`, `journalctl --user -u dms -n 50`, `command -v qs` und bei verfügbarer CLI `dms doctor`. Bei Startproblemen zuerst den Niri-Einstieg, die Unit-Verknüpfung, das Journal und doppelte Autostarts prüfen. Bei fehlenden Sitzungsvariablen `systemctl --user show-environment` prüfen und nach Änderungen neu anmelden. Bei unerwarteten Einstellungen Hauptdatei, Drop-in-Reihenfolge und die wirksame Datei prüfen. Für manuelle Entfernung Abhängigkeiten prüfen, Sitzung regulär beenden, den projektseitigen Wants-Link lösen und `zypper remove dms` nach Sichtung des Plans verwenden. Persönliche Nutzerdateien werden nur auf ausdrücklichen Wunsch entfernt. [DMS – Wartung](https://duxlabs.dev/docs/dms/managing#updating)

### Abschluss und Nutzung

**OPS-04.** Codex hält die verwendete Projektrevision, die automatisch ausgeführten Prüfungen, übersprungene Punkte und bekannte Einschränkungen in `docs/acceptance.md` fest. Der Projektinhaber nutzt das System nach der Übergabe im Alltag und meldet bei Bedarf konkrete Fehler an Codex. Es gibt keine regelmäßige Wiederholungsprüfung nach Updates.

**OPS-01 bis OPS-03.** Update, Projektabgleich, Snapshot-Rollback und Daten-Restore bleiben als Bedienabläufe dokumentiert. Codex prüft technische Teilfunktionen nach Abschnitt 16, soweit dies mit vorhandenen Mitteln möglich ist.

## 15. Entwicklungsplan

Codex entwickelt in kleinen Schritten auf dem ersten Tumbleweed-Laptop und prüft jeden Schritt automatisch, soweit die Umgebung es erlaubt. Fehlende Prüfmittel oder manuelle Bedienfälle halten den Entwicklungsablauf nicht auf.

| Paket | Arbeitsschritt und Ergebnis | Zugeordnete Prüfungen |
|---|---|---|
| AP-01 | Laptop übernehmen, Minimalstand und Bootpfad mit vorhandenen Bordmitteln erfassen und die stabilen Dux-Tumbleweed-Quellen gemäß SRC-02 und SRC-05 verifizieren. | AUT-01, AUT-03 |
| AP-02 | Installer-Module, Paketmanifest, Fehlerpfade, Sicherung und Wiederanlauf entwickeln. | AUT-02, AUT-03 |
| AP-03 | Erste grafische Anmeldung mit Dux Greeter, Niri, paketierten Benutzer-Units für DMS und Dux Search, Kitty und Dotfile-Bootstrap einrichten. | AUT-04 |
| AP-04 | Desktop-Bedienung, Tastatur, Launcher, Zwischenablage und Screenshot-Pfade konfigurieren. | AUT-04 |
| AP-05 | Basis-Apps, Dienste und Portale integrieren. Brave Origin aus dem Hersteller-Repository gemäß SRC-01 ergänzen, soweit auflösbar. Ein isolierter Fehler bleibt ein Befund. | AUT-03, AUT-04 |
| AP-06 | CC0-Startwallpaper liefern, vorhandene DMS-/Matugen-Vorlagen anbinden und Fehlstellen im Theme-Manifest erfassen. | AUT-05 |
| AP-07 | Geräteerkennung und verfügbare Fähigkeiten am vorhandenen Laptop nutzen. Das Convertible erprobt der Projektinhaber später im Betrieb. | AUT-01, AUT-04 |
| AP-08 | Dotfiles, `environment.d`, portablen Sync und Geheimnisbezug integrieren. | AUT-02, AUT-04 |
| AP-09 | Softwareprofile ergänzen. Nach dem brauchbaren Stand auf dem Laptop bei Bedarf die VM gemäß LAB-01 einrichten. | AUT-02, AUT-03, AUT-04. AUT-01 bei eingerichteter VM. |
| AP-10 | Einzeiler, Projektabgleich, manuelles Systemupdate und Wiederherstellungsanleitung fertigstellen. | AUT-02, AUT-03, AUT-06 |
| AP-11 | Automatisch erzielte Ergebnisse und bekannte Lücken kurz dokumentieren und den Stand zur Nutzung übergeben. | Vorhandene Ergebnisse zusammenfassen |

### LAB-01 · Laptop und optionale VM

Der Projektinhaber startet Codex nach Startfreigabe lokal auf dem bereitgestellten Laptop mit vorhandener Tumbleweed-Minimalinstallation. Codex arbeitet als normaler Benutzer in den lokalen Arbeitskopien. Der Projektinhaber startet reale Installerläufe und erforderliche sudo-Aufrufe im eigenen Terminal gemäß Abschnitt 15a.5.

Nach funktionsfähiger Basis auf diesem Gerät kann Codex das Profil Virtualization mit KVM/QEMU, libvirt und virt-manager installieren und eine VM zur Weiterentwicklung anlegen. Das NET-ISO aus INST-01 ist der reguläre Gastweg. Falls die Gastinstallation darüber scheitert und die VM weiter benötigt wird, kann der Projektinhaber den Gast manuell mit Tumbleweed minimal einrichten. Codex prüft die vorhandene Gastbasis mit Bordmitteln. Zed bleibt bei allen Prüfungen auf reale Hardware beschränkt.

| VM-Merkmal | Vorgesehener Wert |
|---|---|
| Maschine und Firmware | x86-64, Q35, OVMF/UEFI mit persistentem NVRAM; Secure Boot optional, bei Aktivierung mit vorregistrierten Schlüsseln |
| Ressourcen | 4 vCPU, 8 GiB RAM, separates virtuelles Virtio-Laufwerk mit 64 GiB auf Host-SSD, kein virtuelles TPM |
| Anzeige und Netzwerk | Lokales virt-manager-Fenster, Virtio-Netzwerk mit libvirt-NAT |
| Gastbasis | Tumbleweed minimal mit systemd-boot und nativer Snapper-Integration nach INST-01 |

### Rollen

| Rolle | Aufgabe |
|---|---|
| Projektinhaber | Stellt den vorhandenen Laptop bereit und gibt den Start frei. Legt den gewünschten Funktionsumfang fest. Erprobt die übrigen Funktionen später im Alltag und meldet konkrete Auffälligkeiten. |
| Codex als Entwickler | Implementiert und konfiguriert nlzOS, integriert Paketquellen, richtet bei Bedarf das VM-Labor ein, nutzt vorhandene automatische Prüfwege und dokumentiert den erreichten Stand. |

## 15a. Arbeitsregeln für den KI-Agenten

### 15a.1 Auftrag und Entscheidungsspielraum

Diese Regeln gelten für den ausführenden KI-Coding-Agenten. Der Auftrag nennt ihn Codex. Abschnitt 15a präzisiert seine Befugnisse und das Verfahren für offene Entscheidungen. Codex entscheidet reversible Implementierungsdetails innerhalb der festgelegten Anforderungen selbst. Er trifft keine Annahmen über Produktumfang, Standardeinstellungen, Vertrauensgrundlagen, Zuständigkeiten oder seine Befugnisse. Verbindliche Pfade, Formate und Schnittstellen aus dem Auftrag sind einzuhalten. Für belegte gleichwertige Upstream-Varianten gilt 15a.11.

Jede ausgeführte oder vorgesehene Prüfung erhält einen der Status `bestanden`, `fehlgeschlagen`, `nicht ausführbar (Grund)` oder `nicht anwendbar (Grund)`. Codex gibt nur tatsächlich ausgeführte Prüfungen als bestanden oder fehlgeschlagen aus.

### 15a.2 Wann Codex nachfragt

| ID | Auslöser |
|---|---|
| R-01 | Die bereitgestellte Referenzbasis weicht von einem Pflichtmerkmal aus INST-01 ab. |
| R-02 | Der vorgesehene Paketbezug benötigt eine neue externe Quelle oder eine zusätzliche Paketzuordnung außerhalb einer bestehenden Freigabe. |
| R-03 | Ein Signaturschlüssel wechselt, eine authentisierte Referenz fehlt oder Schlüssel und Referenz stimmen nicht überein. |
| R-04 | Eine im Auftrag verwendete Upstream-Schnittstelle fehlt oder funktioniert anders und es gibt keine belegte gleichwertige Variante nach 15a.11. |
| R-05 | Der Auftrag enthält einen Widerspruch oder eine offene Entscheidung mit Auswirkungen auf Anforderungen, Schnittstellen, Zuständigkeiten, Daten oder Befugnisse. |
| R-06 | Ein ausgefallener Prüfschritt lässt eine Pflichtfunktion ungeklärt oder sein Ergebnis ist für eine sichere Fortsetzung erforderlich. Eine Änderung des vereinbarten Funktionsumfangs braucht ebenfalls eine Entscheidung. |
| R-07 | Ein Schritt kann Daten, Bootfähigkeit oder Anmeldung gefährden, überschreitet die Befugnismatrix oder erfordert eine fehlende Sicherung. Bei Fehlern im Login-Pfad den betroffenen Schritt sofort anhalten. |
| R-08 | GitHub-Repositories, Pages, Push oder ein OBS-Projekt sollen angelegt, geändert oder veröffentlicht werden. Es gilt die Zuständigkeit nach 15a.4 und Abschnitt 4. |
| R-09 | Ein Pflichtmerkmal scheitert reproduzierbar nach höchstens zwei begründeten, risikoarmen Lösungsversuchen. Früher nachfragen, wenn der nächste Versuch eine Freigabe braucht oder nur denselben Fehler wiederholen würde. |

Codex hält den betroffenen Schritt an und setzt unabhängige Arbeiten fort. Für bereits geregelte Fälle gelten die jeweiligen Fortsetzungspfade, etwa bei einem isolierten Brave- oder `pass-cli`-Befund. Unsichere Paketbezüge bleiben gesperrt.

### 15a.3 Rückfrage und Entscheidungsnachweis

Eine Rückfrage behandelt eine Entscheidung. Sie enthält auf Deutsch Arbeitspaket und Anforderungs-ID, Beobachtung und gekürzte Ausgabe, Gerät und Tumbleweed-Stand soweit relevant, zwei bis drei tatsächlich verfügbare Optionen mit Folgen, eine Empfehlung und die unabhängig mögliche Weiterarbeit. Ausgaben vor Weitergabe um Geheimnisse und personenbezogene Angaben bereinigen. Codex erfasst die Antwort und das Datum im lokalen Übergabestand. Quellenfreigaben stehen zusätzlich in abstrahierter Form in `docs/sources.md`.

### 15a.4 Befugnisse auf dem Entwicklungs-Laptop

| Aktion | Zuständigkeit und Voraussetzung |
|---|---|
| Dateien, Pakete, Dienste und Logs lesen | Codex führt eingeschränkte, aufgabenbezogene Diagnosen selbst aus. Für Befehle mit sudo gilt 15a.5. |
| Lokale Arbeitskopien bearbeiten, prüfen und committen | Codex arbeitet selbstständig innerhalb des Auftrags. Vorhandene Nutzeränderungen berücksichtigen. Die Commit-Identität folgt Abschnitt 13. |
| Paketquelle auf dem Laptop hinzufügen oder ändern | Der Projektinhaber startet das vorgesehene Installer-Modul mit der nach 15a.10 freigegebenen Quelle. Codex bereitet den konkreten Lauf vor. |
| `zypper install` oder `zypper dup` auf dem Laptop | Der Projektinhaber bestätigt den konkreten nativen Paketplan im eigenen Terminal. Codex bereitet den Aufruf vor und wertet ihn aus. Stille Zustimmung, automatische Bestätigungen und das Umgehen der nativen Abfrage sind ausgeschlossen. |
| Systemdateien und systemweite Dienste ändern | Im regulären Ablauf führt das vorgesehene Installer-Modul die freigegebenen Änderungen aus. Vor dem Ersetzen abweichender vollständiger Systemdateien die Sicherungsregel aus Abschnitt 4 anwenden. Eine manuelle Ausnahme oder eine destruktive Aktion außerhalb der Arbeitskopien erfordert vorherige Freigabe und eine geprüfte Sicherung. Für laufende chezmoi-Abgleiche gilt die bestehende Dotfile-Regel. |
| Root-Snapshot anlegen | Codex darf vor einer freigegebenen Systemänderung einen zusätzlichen Root-Snapshot anlegen. Er nutzt vorhandene Berechtigungen und reicht erforderliche privilegierte Aufrufe gemäß 15a.5 weiter. Er löscht keine Snapshots. |
| Neustart, Abmeldung oder Greeter sofort starten | Der Projektinhaber gibt die konkrete Aktion ausdrücklich frei. Der Installer darf den Greeter nach der ausdrücklichen Bestätigung im Abschlussdialog starten. |
| GitHub oder OBS veröffentlichen | Codex bereitet Dateien und lokale Commits vor. Der Projektinhaber richtet GitHub-Repositories und Pages ein und führt Pushes aus. Für OBS gilt eine gesonderte Freigabe durch den Projektinhaber. Gemeinsame Git-Historie bleibt erhalten. |
| Downloads und Zugangsdaten | Für den Bezug gelten die dokumentierten und freigegebenen Quellen. Aus gelieferten Dateien dürfen der geprüfte Projektstand, die Startdateien und verifizierte Pakete nach ihrem jeweiligen Vertrag verwendet werden. Zugangsdaten, Schlüssel und Vault-Inhalte gehören weder in Ausgabe und Logs noch in Commits oder Dokumentation. |

Vor einem systemändernden Lauf prüft Codex die native Snapper-Integration und den verfügbaren Wiederherstellungspunkt. Ein geprüftes natives Vorher-Snapshot für die Zypper-Transaktion erfüllt die Anforderung für diesen Paketplan. Für freigegebene Systemdateiänderungen außerhalb eines dadurch geschützten Zustands einen passenden Root-Snapshot vor dem Schreiben anlegen und seine ID im lokalen Übergabestand erfassen. Dateisicherungen nach Abschnitt 4 bleiben zusätzlich maßgeblich.

### 15a.5 sudo und interaktive Läufe

Der Projektinhaber startet vollständige reale Installerläufe sowie erforderliche privilegierte Einzelbefehle im eigenen Terminal. Er gibt das sudo-Passwort dort ein und beantwortet Zypper-, Retry-/Quit- und Sitzungsdialoge. Codex liefert den konkreten Aufruf, führt isolierte Tests aus und wertet anschließend die verfügbaren Laufdaten aus. Er fordert kein Passwort im Chat an und trifft keine Terminalauswahl stellvertretend für den Projektinhaber. Fehlt beim laufenden Produktbefehl die für eine Entscheidung nötige Eingabemöglichkeit, gilt der Diagnose- und Abbruchpfad aus Abschnitt 4. Lesende Befehle und isolierte Tests verwenden ihre vorhandenen Aufrufwege.

### 15a.6 Lokaler Übergabestand

Codex führt den Übergabestand auf Deutsch in `$XDG_STATE_HOME/nlz/agent-handoff.md`, standardmäßig unter `~/.local/state/nlz/agent-handoff.md`. Die Datei bleibt auf dem Gerät und wird mit Benutzerrechten `0600` geführt. Erfasst werden Datum, aktives Arbeitspaket, Git-Revisionen der vorhandenen Repositories, relevante Befehle und bereinigte Ergebnisse, veränderte Pakete und Systemdateien, vorhandene Snapshot-IDs und Sicherungspfade, offene Rückfragen, Entscheidungen und der nächste konkrete Schritt.

Codex aktualisiert die Datei nach relevanten Änderungen sowie vor geplantem Neustart, Abmelden oder Greeter-Start. Nach einer Fortsetzung liest er sie und gleicht die Angaben mit dem tatsächlichen System ab. Die öffentliche Zusammenfassung folgt Abschnitt 16.

### 15a.7 Prüfungen und Abschluss eines Arbeitspakets

Die in Abschnitt 15 zugeordneten Prüfungen konkretisiert Abschnitt 16. Codex führt sie mit vorhandenen Werkzeugen aus, soweit die Bedingungen vorliegen. Er nutzt angelegte temporäre Dateien oder Eingaben, wenn sie das vorgesehene Verhalten sinnvoll prüfen. Ein fehlendes Werkzeug, ein fehlendes Gerät oder eine fehlende Laufzeitbedingung ergibt einen begründeten Status. R-06 regelt die Fälle mit Entscheidungsbedarf. Die Umgebung benötigt keinen zusätzlichen manuellen Abnahmeplan.

Ein Arbeitspaket ist abgeschlossen, wenn sein beschriebenes Ergebnis vorliegt, die anwendbaren Prüfungen einen Status haben, fehlgeschlagene Prüfungen dokumentiert sind und kein blockierender Befund offen ist. Codex aktualisiert den Übergabestand und erfasst die Ergebnisse in `docs/acceptance.md`. AP-11 fasst vorhandene Nachweise zusammen.

### 15a.8 Verbindliche Arbeitsartefakte

| Begriff | Ort | Inhalt |
|---|---|---|
| Komponentenmanifest | `config/components.toml` | TOML. Pro verwalteter Datei Zielpfad, Geltungsbereich `system` oder `user`, Installationsmodus `full`, `initial` oder `native`, Schreiber, Laufzeitbesitzer, bei Systemdateien Eigentümer und Modus, Paket- oder Profilbedingung und Reload. |
| Theme-Manifest und Registry | `themes/adapters/registry.toml` | TOML. Pro Oberfläche Toolkit, Quelle, Dateibesitz und Befund `native`, `missing` oder `exempt`. |
| Asset-Manifest | `assets/manifest.toml` | TOML. Pro Asset Pfad, SHA-256, Lizenz und Herkunft. Pflichtasset `assets/start-dark.webp`. |
| Quellen- und Freigabenachweis | `docs/sources.md` | Englisch. Quelle, authentisierte Referenz, HTTPS-Basis-URL oder Artefakt-URL, Schlüssel- oder Herkunftsnachweis, Paketzuordnung, Abgleich sowie Datum und bereinigter Verweis auf die Freigabe. Bei `pass-cli` zusätzlich Version, SHA-256 und Befund zur angebotenen Herkunftsprüfung. |
| Prüfprotokoll und Betriebsbericht | `docs/acceptance.md` | Englisch. Gerät und Stand, durchgeführte Prüfungen mit Status, offene Befunde, installierte Paketversionen, aktive Dienste, relevante Listen-Ports und beobachtete native Reloads. Öffentliche Fassung ohne private Pfade, Logs oder Zugangsdaten. |
| Betriebsanleitung und Runbook | `docs/runbook.md` | Englisch. Installation, Nutzung, Updates, Wiederherstellung mit Snapper und rsync, Diagnose und manuelle Entfernung. |
| Übergabestand | `$XDG_STATE_HOME/nlz/agent-handoff.md` | Lokal, Deutsch, gemäß 15a.6. |

### 15a.9 Auslegung

| Formulierung | Wirkung |
|---|---|
| „kann“ oder „darf“ | Erlaubnis für die genannte Rolle. Ein konkreter Anlass bestimmt, ob der Schritt ausgeführt wird. |
| „soweit verfügbar“, „sofern“ oder „gegebenenfalls“ | Die genannte Voraussetzung entscheidet. Fehlende Prüfbedingungen mit Grund dokumentieren. |
| „bei Bedarf“ | Ein konkreter dokumentierter Fehler, Paketbedarf oder Entwicklungsanlass löst den Schritt aus. |
| „Befund“ | Eintrag mit Anforderungs-ID, Beobachtung, Umgebung, Zeitpunkt und Folge. Der jeweilige Anforderungs- oder Fehlervertrag regelt, ob er blockiert. |
| „zur Entscheidung vorlegen“ | Rückfrage nach 15a.2 und 15a.3. |
| „Freigabe“ | Ausdrückliche Zustimmung des Projektinhabers im vorgesehenen Dialog. Eine Paketplan-Zustimmung gilt für genau den angezeigten Plan. |
| „wesentliche Änderung“ | Änderung an Einstufung oder Umfang einer Anforderung, Quelle, Vertrauensgrundlage, Profil, verbindlicher Tastenbelegung, gemeinsamem Standardwert oder Systembefugnis. |

### 15a.10 Quellenfreigabe

Codex ermittelt Projekt oder Hersteller, verifizierte HTTPS-Adresse, Paketzuordnung und Herkunftsnachweis nach SRC-02. Er legt dem Projektinhaber erstmals zu bindende Fingerabdrücke, neue Quellen, erweiterte Paketzuordnungen und Schlüsselwechsel mit Prüfbefund vor. Erst nach ausdrücklicher Zustimmung aktualisiert er den freigegebenen Manifeststand und `docs/sources.md`. Reguläre Updates verwenden die bestehende Freigabe. Für direkt bezogene Artefakte gelten zusätzlich SRC-02, E-07 und E-11.

Die Freigabe der Dux-Projekte nach E-10 benennt die zugelassenen Quellen. Der erstmalige Schlüsselnachweis und seine Bestätigung erfolgen vor der Nutzung. Fremde OBS-Quellen folgen SRC-04 und R-02. Bei fehlender authentisierter Referenz, abweichendem Schlüssel oder fehlendem Herkunftsnachweis gilt R-03 für den betroffenen Bezugsweg. Der vorgesehene Fallback oder Fortsetzungspfad bleibt maßgeblich.

### 15a.11 Abweichungen bei Upstream-Software

Codex prüft versionsabhängige CLI-Aufrufe, Units und Dateipfade auf dem installierten Stand mit verfügbaren Mitteln wie `--help`, Paketinhalt oder zugehöriger Dokumentation. Eine belegte gleichwertige Variante derselben Upstream-Funktion ist zulässig, wenn Ergebnis, Plattform, Berechtigungen und Datenbehandlung der Anforderung entsprechen. Codex verifiziert die Variante und dokumentiert sie im betroffenen Arbeitspaket. Für fehlende Gleichwertigkeit gilt R-04.

## 16. Automatische Prüfungen und späterer Betrieb

Codex führt die nach Abschnitt 15 zugeordneten Prüfungen mit vorhandenen Mitteln aus. Der Projektinhaber stellt keine zusätzlichen Prüfmittel, Testdateien, Testkonten oder Testgeräte bereit. Codex kann für automatische Prüfungen temporäre Dateien und Eingaben erzeugen. Fehlende Laufzeitbedingungen erhalten einen begründeten Status. R-06 regelt Entscheidungsbedarf. Die spätere Alltagsnutzung folgt OPS-04.

| ID | Automatisch prüfen, soweit verfügbar |
|---|---|
| AUT-01 | Architektur, UEFI, Secure Boot, aktiven Bootloader, Btrfs, Snapper und unverschlüsselte Datenträgerpfade nach INST-01 erfassen. Bash- und TOML-Voraussetzungen prüfen. Abweichungen und Exit `3` mit erzeugten Eingaben prüfen, wenn der Preflight isoliert aufrufbar ist. |
| AUT-02 | Installer-Syntax mit `bash -n` und bei vorhandenem ShellCheck kontrollieren. Python-Syntax mit dem vorhandenen Python prüfen. Paketabgleich, Wiederholung ohne nötige Änderung, Modulstatus, Exit-Codes aus INST-03, Wiederanlauf und Sicherung abweichender Zieldateien mit temporären Dateien prüfen, soweit isoliert ausführbar. |
| AUT-03 | Manifest auf doppelte oder widersprüchliche IDs prüfen. Basispakete, Herkunft und benötigte Dux-RPMs über den nativen Zypper-Trockenlauf prüfen, soweit Quellen und Berechtigung vorliegen. Herkunftsnachweise und Freigaben nach SRC-02 prüfen. Für `pass-cli` passende und abweichende Prüfsumme prüfen sowie bei installierter CLI `pass-cli --version` ausführen. Einen isolierten Brave-Befund gemäß SRC-01 erfassen. |
| AUT-04 | Konfigurationsdateien, Profile und Dotfiles mit vorhandenem chezmoi-Verify oder -Trockenlauf prüfen. Vorhandene Werkzeuge zur Unit-Verifikation verwenden. Bei grafischer Sitzung `systemctl --user show-environment`, Niri-Bindung und Dienststatus prüfen. DMS-Drop-in-Reihenfolge und Greeter-Konfiguration, Dateirechte und Aktivierung gemäß SEC-03 prüfen. |
| AUT-05 | Theme-Registry aus Abschnitt 15a.8 auf zugeordnete Oberflächen prüfen. Bei verfügbarer Sitzung zwei Wallpaper-Paletten, erzeugte Dateien und belegbare Reloads prüfen. Fehlende Vorlagen protokollieren. Zed-spezifische Prüfungen nur auf realer Hardware. |
| AUT-06 | Verfügbaren Update-Plan mit `zypper dup --dry-run` prüfen. Snapshot- und Bootinformationen mit `snapper -c root list` und `sdbootutil list-entries` nach Abschnitt 14 prüfen. Laufzeit- und Leistungsmesswerte nur bei vorhandenen Mitteln und Signalen nach PERF-02 erfassen. |

Der Projektinhaber nutzt nach der Übergabe unter anderem Browser, Office, Hardware, Portale, Theming und Alltagseingaben. Wenn dabei etwas auffällt, meldet er die konkrete Beobachtung an Codex als Entwicklungsanpassung. Ein Testplan, ein Pflichtprotokoll und erneute Abnahmen nach Tumbleweed-Updates sind dafür nicht vorgesehen.

## 17. Übergabe

Codex liefert den installierbaren Git-Stand, die Paket- und Konfigurationsdateien in den zuständigen Arbeitskopien sowie die kurze englische Betriebsanleitung `docs/runbook.md`. Der Projektinhaber veröffentlicht die freigegebenen Stände gemäß Abschnitt 15a.4. Im Abschlussvermerk `docs/acceptance.md` stehen der erreichte Stand, vorhandene automatische Prüfergebnisse und offene Befunde. Paketrezepte im dritten Repository sind erst bei Nutzung des eigenen OBS-Ausweichwegs erforderlich.

### Bereitstellung

| ID | Offene praktische Angabe |
|---|---|
| E-01 | Der Projektinhaber stellt den ersten Laptop mit Tumbleweed minimal bereit und startet Codex lokal. Er prüft den Bestand der vorgesehenen GitHub-Repositories unter `noeltz`, richtet sie bei Bedarf ein und übernimmt Push und Pages. `noeltz/nlzOS-packages` und einen eigenen OBS-Namensraum erst bei Bedarf nach SRC-04 einrichten. |

### Bestätigte Freigabeentscheidungen

| ID | Beschluss | Bezug |
|---|---|---|
| E-03 | Wenn Secure Boot aktiviert ist, hat es Vorrang vor Hibernate. Bei fehlender nativer Hibernate-Unterstützung bleibt Suspend auf einem unterstützten Profil verfügbar. | PWR-03 |
| E-04 | Feste dunkle Login-Farben bilden den Lieferstandard. Eine dynamische Login-Palette ist optional und setzt einen belegten nativen Farbkanal voraus. | SEC-03 und THEME-04 |
| E-05 | Die Firewall behält den Distributionszustand. Der Projektinhaber akzeptiert die root-äquivalente Docker-Gruppenmitgliedschaft im optionalen Development-Profil. | SEC-02 |
| E-06 | Codex dokumentiert den Entwicklungsstand und die mit vorhandenen Mitteln möglichen automatischen Prüfungen. Der Projektinhaber prüft übrige Funktionen später bei der Nutzung und meldet Auffälligkeiten. Zusätzliche Prüfmittel oder laufende Revalidierungen sind nicht vorgesehen. | OPS-04, AP-11 und Abschnitt 16 |
| E-07 | Der Projektinhaber genehmigt für `pass-cli` den offiziellen Proton-Download mit pro Lieferstand festgeschriebenem Hersteller-SHA-256, falls Proton für dieses konkrete Artefakt keinen separat prüfbaren Herkunftsnachweis anbietet. Das verbleibende Herstellerrisiko ist für diesen Fall akzeptiert. Eine angebotene Signatur oder Herkunftsattestierung ist zusätzlich zu verifizieren. | SRC-02 und AUT-03 |
| E-08 | Auf allen Profilen den vollständigen unverschlüsselten Standard-Partitionierungsvorschlag von Tumbleweed einschließlich Swap übernehmen. Keine Projektvorgaben für Größe, Typ oder Pflicht-Swap. nlzOS ergänzt weder Swap noch ZRAM und richtet kein Resume-Ziel ein. Hibernate nutzt ausschließlich den nativ verfügbaren Pfad. | INST-01, PWR-03 und PERF-03 |
| E-09 | Die Referenzbasis verwendet x86-64-UEFI und systemd-boot sowie native Btrfs-/Snapper-Standardwerte. Secure Boot ist gemäß E-27 optional. System, Home und persistenter System-Swap sind in allen Profilen unverschlüsselt. | INST-01, SEC-02 und AUT-01 |
| E-10 | Der Projektinhaber genehmigt die beiden stabilen Tumbleweed-OBS-Projekte `home:duxlabs-dev:dms` und `home:duxlabs-dev:dux-repo` für die jeweils im Manifest aufgeführten Pakete. Codex prüft und dokumentiert die Fingerabdrücke nach SRC-02. Der Projektinhaber bestätigt die erste Bindung und Änderungen der Vertrauensgrundlage gemäß Abschnitt 15a.10. | SRC-01, SRC-02, SRC-05 und AUT-03 |
| E-11 | RPMs folgen dem auflösbaren Stand der freigegebenen stabilen Quellen und werden mit `zypper dup` ohne Projekt-Versionspins aktualisiert. Der getestete Paketstand wird zum Projektabschluss einmalig dokumentiert. Bei RPM-Regressionen dient der native Root-Snapshot zur manuellen Wiederherstellung. Direkt bezogene Artefakte wie `pass-cli` werden pro nlzOS-Freigabe an Version, Download-URL und SHA-256 gebunden. | SRC-01, SRC-02, OPS-02 und OPS-04 |
| E-12 | `pass-cli` bleibt Pflicht. Ein isolierter Fehler blockiert die übrige Desktop-Einrichtung nicht. Die Installation meldet den offenen Befund und versucht die Komponente beim nächsten Installationsaufruf erneut. | INST-03, SRC-02 und APP-01 |
| E-13 | ONLYOFFICE Desktop Editors ist der einzige freigegebene Flatpak-Fallback. Das freigegebene Flathub-Paket wird gemäß SRC-03 verwendet, wenn kein geeignetes RPM auflösbar ist oder der geprüfte RPM-Stand den Pflichtworkflow verfehlt. Weitere Apps erfordern eine ausdrückliche Manifest-Freigabe. | SRC-03 und APP-01 |
| E-14 | Nach den offiziellen Tumbleweed-Quellen haben vorhandene geeignete RPMs aus einem freigegebenen fremden OBS-Repository Vorrang. Eigene OBS-Paketrezepte in `nlzOS-packages` kommen erst bei Bedarf infrage. | SRC-04 und AUT-03 |
| E-15 | Vorhandene DMS-Templates und danach geeignete Matugen-Vorlagen nutzen. Fehlendes App-Styling als Befund vermerken. Firefox folgt Pywalfox und gegebenenfalls Material Fox. Zed wird ausschließlich auf realer Hardware geprüft. | THEME-02 bis THEME-06 und AUT-05 |
| E-16 | Für die systemweite Zugriffskontrolle gilt der Zustand der openSUSE-Basisinstallation. Ein bestimmter Schutzmechanismus oder Betriebsmodus ist weder Installationsvoraussetzung noch Abnahmekriterium. Der Installer inventarisiert und verändert diesen Zustand nicht. | INST-01 und SEC-02 |
| E-17 | Der Projektinhaber startet Codex lokal auf dem ersten Tumbleweed-Laptop. Nach einem brauchbaren Stand kann Codex dort bei Bedarf KVM und virt-manager für die Weiterentwicklung einrichten. NET-ISO ist der reguläre Gastweg. Bei Bedarf kann der Projektinhaber die Gastbasis manuell installieren. Das separate Convertible nutzt er später. | INST-01, LAB-01 und Abschnitt 16 |
| E-18 | Portable Firefox-Voreinstellungen und Richtlinien gehören in `noeltz/dotfiles`. Persönliche Browserprofile bleiben lokal. Systemweite Richtlinien stammen aus dem geprüften Dotfile-Commit des nlzOS-Lieferstands. | CONF-04 und THEME-02 |
| E-19 | `nlz sync pull` stoppt bei uncommitteten Änderungen im lokalen Dotfiles-Checkout. Nach manueller Klärung gilt der Fast-forward-Vertrag und chezmoi setzt die verwalteten Zieldateien auf den geprüften Quellstand. | CONF-02, INST-03 und AUT-04 |
| E-20 | Der zentrale Dotfile-Quellstand enthält Niri samt Tastenkürzeln, gemeinsame DMS-Einstellungen, Matugen-Vorlagen, Kitty, Zsh mit Starship, CLI-Vorgaben und die portablen Einstellungen der ausgelieferten Apps. Konfigurationen der Zusatzprofile werden erst bei der jeweiligen Profilaktivierung auf dem Gerät angewendet. | CONF-05, AP-08 und AP-09 |
| E-21 | Idle-RAM unter 1.500.000.000 Byte bleibt ein Orientierungswert. Optionale Messungen enden vor der regulären Leerlaufsperre und erfassen Host und Gast getrennt. | PERF-01, PERF-02 und PERF-04 |
| E-22 | Hardwareaussagen gelten für tatsächlich beobachtete Kombinationen. Fingerabdruck kann der Projektinhaber später am Convertible erproben. Ohne reale Hardware gibt es für AMD, NVIDIA und Hybridgrafik keinen Funktionsbefund. | HW-06 und SEC-01 |
| E-23 | Die Tastaturbelegung aus Abschnitt 5 ist verbindlich. Super+Q schließt das Fenster, Druck wählt die Region, Umschalt+Druck erfasst die fokussierte Ausgabe und Super plus obere Ziffern 1 bis 9 wählt den Workspace. Der DMS-Launcher bietet den Screenshot-Zugang auch ohne Druck-Taste. | Abschnitt 5 und AP-04 |
| E-24 | Gemeinsame Benutzer-Umgebungsvariablen liegen unter `~/.config/environment.d/`. | CONF-06 |
| E-25 | Zed wird aus dem vorgesehenen Tumbleweed-Paket `zed` bezogen. Brave Origin wird automatisch als `brave-origin` aus dem offiziellen Brave-Release-Repository versucht. Bei isoliertem Fehler gilt der Paketstatus `Not configured` und der nächste Paketabgleich versucht den Bezug erneut. | SRC-01, APP-01 und THEME-06 |
| E-26 | Packman Essentials bleibt standardmäßig deaktiviert. Eine Freigabe für einen konkreten Codec-Bedarf bindet Quelle, vollständigen Fingerabdruck und Paket-/Vendor-Zuordnung. | INST-02, SRC-02 und Abschnitt 15a.10 |
| E-27 | Secure Boot ist optional. Ein deaktivierter Zustand ist kein Preflight-Abbruchgrund. Der Projektinhaber bestimmt den Firmwarezustand; nlzOS erfasst und verändert ihn nicht. | INST-01, PWR-03, Abschnitt 12 und AUT-01 |

Für die Paketquellen und den Wiederanlauf gelten die Bezugs- und Fehlerregeln in Abschnitt 4. Codex erfasst die am Zielstand verfügbaren Befunde.

## 18. Nachvollziehbarkeit

Die acht Eingangsdokumente dokumentieren die ursprünglichen Anforderungen. Die folgende Fassung des Auftrags enthält die weiterentwickelte Baseline und die Entscheidungen, die während der Abstimmung die Eingangstexte präzisiert haben. Die ursprünglichen Dateinamen dienen der Herkunftszuordnung. Der vorliegende Entwicklungsauftrag enthält die verbindlichen Anforderungen und Entscheidungen. Die acht Eingangsdokumente werden für die Übergabe nicht benötigt.

| Eingangsdokument | Themen im vorliegenden Auftrag |
|---|---|
| `README.md` | Ziel, Umfang und Rollen |
| `01-desktop.md` | Niri, DMS und Bedienung |
| `02-hardware.md` | Hardware, Energie und Leistung |
| `03-appearance-apps.md` | Theming, Programme und CLI |
| `04-connectivity-security.md` | Dienste, Netzwerk und Authentifizierung |
| `05-storage.md` | Speicher, Snapshots und Wiederherstellung |
| `06-configuration-installation.md` | Installer, Konfiguration und Sync |
| `07-acceptance.md` | Früherer Abnahmeumfang. Maßgeblich ist Abschnitt 16. |

### Gültige Fassung der Entscheidungen D01–D12

| ID | Entscheidung und nachträgliche Präzisierung |
|---|---|
| D01 | Vorhandene Theme-Integrationen nutzen und fehlende Vorlagen vermerken. Firefox ist Basisbrowser. Für Brave Origin gilt der automatische Versuch nach SRC-01. Für Zed gilt THEME-06. |
| D02 | Entwicklung auf dem bereitgestellten Laptop. Convertible für spätere Alltagsnutzung. Optionale VM auf dem ersten Laptop gemäß LAB-01. |
| D03 | Niri plus paketierte DMS als Basis. Quellen und Sitzungsintegration folgen SRC-05 und DESK-06. |
| D04 | Bestätigtes Wallpaper einmal regulär anwenden. Korrektur eines misslungenen Theme-Wechsels erfolgt manuell. |
| D05 | Offizielle RPMs, dann geeignete freigegebene Dritt-OBS-RPMs, danach bei Bedarf ein eigenes Rezept. ONLYOFFICE hat den freigegebenen Flatpak-Ausweichweg. |
| D06 | Native Niri-/DMS-Fenster-, Workspace- und Docking-Funktionen nutzen. |
| D07 | Balanced bei Netz und Power Saver bei Akku. Leerlauf-Sperre und Suspend nach den Profilwerten. Deckelpfad nativ. |
| D08 | Regler und Tasten für Wiedergabegeräte auf 0 bis 100 % begrenzen. |
| D09 | MIT für Originalcode. Öffentliches `dotfiles` als gemeinsame chezmoi-Quelle. Push und Pull manuell, lokale Overrides und Geheimnisse bleiben geschützt. |
| D10 | Unverschlüsselter Standard-Partitionierungsvorschlag von Tumbleweed einschließlich Home und Swap gemäß E-08. Native Btrfs-/Snapper-Integration mit systemd-boot übernehmen. Snapshot-Boot, persistentes Rollback mit Erhalt der Home-Dateien und rsync-Restore bereitstellen und dokumentieren. |
| D11 | Native Dienste für Netzwerk, VPN, Portale, Anmeldung, Sperre und Rechteverwaltung. Firewall und Docker-Risiko gemäß SEC-02 und E-05. Systemweite Zugriffskontrolle gemäß E-16. |
| D12 | Dunkler Start mit festem CC0-Wallpaper und der zentralen Desktop-Voreinstellung. |

Die bestätigten Entscheidungen aus dem Entwurf P-01 bis P-14 sind in Abschnitt 15a und den zugehörigen Produktanforderungen in Abschnitt 4, 5, 8, 9, 13 und 16 enthalten. Maßgeblich ist der eingearbeitete Wortlaut.

### Zuordnung der automatischen Prüfungen

| Bereich | Automatischer Umfang gemäß Abschnitt 16 |
|---|---|
| Basissystem und Installer | AUT-01 und AUT-02 |
| Quellen, Paketmanifest und App-Bestand | AUT-03 |
| Konfiguration, Dienste und Sync | AUT-04 |
| Native Theme-Integrationen | AUT-05 |
| Updates, Wiederherstellung und verfügbare Diagnose | AUT-06 |

### Offizielle Unterlagen zur technischen Prüfung

- Niri zu Workspaces, Überblick und Kompatibilität. [Workspaces](https://github.com/niri-wm/niri/wiki/Workspaces) · [Overview](https://github.com/niri-wm/niri/blob/main/docs/wiki/Overview.md) · [XWayland](https://github.com/niri-wm/niri/wiki/Xwayland)
- Niri zu ScreenCast und Portal-Abhängigkeiten. [Screencasting](https://github.com/niri-wm/niri/blob/main/docs/wiki/Screencasting.md) · [Important Software](https://github.com/niri-wm/niri/wiki/Important-Software)
- Dux Labs zu Installation, Paketquellen und Betrieb für Tumbleweed. [DMS – Installation](https://duxlabs.dev/docs/dms/installation?distro=opensuse#opensuse--derivatives) · [Managing Your Installation](https://duxlabs.dev/docs/dms/managing) · [Dux Labs Repo](https://duxlabs.dev/docs/repo/#opensuse) · [Dux Installer](https://duxlabs.dev/docs/duxinstall) · [Dux Greeter – Installation](https://duxlabs.dev/docs/dms-greeter/installation)
- Browser, Hooks und DMS-Systemintegration. [DMS Application Theming](https://duxlabs.dev/docs/2.2/dms/application-themes) · [Matugen Templates und Hooks](https://github.com/InioX/matugen/wiki/) · [Brave Origin für Linux](https://brave.com/origin/linux/) · [DMS Lock Screen Authentication](https://duxlabs.dev/docs/dms/lock-screen-authentication) · [Dux Greeter Authentication](https://duxlabs.dev/docs/dms-greeter/authentication) · [DMS System Diagnostics](https://duxlabs.dev/docs/dms/cli-doctor)
- App-Dokumentation für visuelle Einstellungen. [Zed – Themes](https://zed.dev/docs/themes) · [ONLYOFFICE – View settings](https://helpcenter.onlyoffice.com/docs/userguides/document-editor/tools-and-settings/navigation)
- Distributionsunterlagen für Paketwartung und Rücksetzung. [openSUSE – Zypper](https://doc.opensuse.org/documentation/tumbleweed/zypper/) · [openSUSE – Updates and reverts](https://doc.opensuse.org/documentation/tumbleweed/updating_upgrading_reverting/)
- openSUSE zu bootfähigen Snapshot-Einträgen und deren Aktualisierung bei Rollback. [sdbootutil-Architektur](https://github.com/openSUSE/sdbootutil/blob/main/ARCHITECTURE.md) · [Snapper-Integration](https://github.com/openSUSE/sdbootutil/blob/main/10-sdbootutil.snapper)
- systemd zu nativen Energieaktionen und ihrer Verfügbarkeit. [logind-D-Bus-Schnittstelle](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html)
