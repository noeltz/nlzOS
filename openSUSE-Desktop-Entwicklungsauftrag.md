# nlzOS – Entwicklungs- und Betriebsauftrag für den openSUSE-Tumbleweed-Desktop

**Fassung 1.29 · 28. November 2026 · Spezifikation für Entwicklung, DevOps und Abnahme**

Auftrag ist eine installierbare, wartbare x86-64-Desktop-Umgebung auf einer bestehenden Minimalinstallation von openSUSE Tumbleweed. Niri ist der Wayland-Compositor und DankMaterialShell (DMS) die Shell. Vorrang haben ein konsistenter, vom Wallpaper abgeleiteter Live-Look, Bedienung per Maus und Tastatur, Datenintegrität und geringer Ressourcenverbrauch. Dieses Dokument übernimmt die acht Quelldateien und die Beschlüsse D01–D12. Es definiert den Lieferumfang und die Nachweispflichten. Produktfreigabe setzt die in Abschnitt 13 geforderten Laufzeitnachweise voraus.

## 1. Geltungsbereich und Verbindlichkeit

Der Supportbericht führt pro Merkmal sowohl die geforderte Zielklasse als auch die tatsächlich geprüfte Kombination aus Gerät, Firmware und Softwarestand. Ein bestandener synthetischer Erkennungsfall bestätigt die Profilwahl. Für physische Funktionen wie Resume oder Fingerabdruck ist der reale Funktionstest maßgeblich.

- **Pflicht** bedeutet verbindliches Verhalten und bestandener Test für die Erstfreigabe. **Bedingt** bedeutet Pflicht, wenn die dokumentierte technische Voraussetzung im geprüften Profil vorliegt. **Optional** bedeutet Zusatznutzen mit eigenem Teststatus.
- Referenzgerät ist das reale Intel-Core-i7-Convertible mit Touchscreen und Fingerabdruckscanner. Beim ersten Test erfasst DevOps Geräte- und Firmwaremodell, CPU, GPU, Sensor-IDs, Kernel, Bootmodus und angeschlossene Ausgaben. Ein isoliertes Testsystem dient der Installation, dem Paketupdate mit Rollback und dem Daten-Restore. Eine VM ist dafür zulässig.
- Bestandteil der Produktunterstützung bleiben Intel, AMD, NVIDIA, Hybridgrafik, Desktop, Notebook, Convertible, UEFI und Legacy-BIOS. Die Freigabenachweise für diese Merkmale gelten jeweils für die tatsächlich geprüfte Kombination. Zusätzliche Hardwarefälle ohne Testgerät erscheinen mit **nicht geprüft** im Supportbericht. Für die Erstfreigabe sind das Referenzgerät, die plattformunabhängigen Pflichtfunktionen und eine isolierte KVM/QEMU-Referenz-VM für Installation und Rollback verbindlich. Die Verhaltensregeln aller vier Geräteklassen werden zusätzlich über die Erkennungsfälle in Abschnitt 16 geprüft. Multi-Monitor-Pflichtfunktionen werden auf einer Konfiguration mit zwei Ausgängen geprüft. Der zweite Ausgang darf für die Softwareprüfung virtuell sein. Physischer Dock-Hotplug, DDC/CI und Hybrid-Offload benötigen geeignete Geräte.
- Scheitert eine plattformunabhängige oder auf dem Referenzgerät anwendbare Pflichtfunktion, liefert die Entwicklung einen reproduzierbaren Befund und einen Integrationsvorschlag. Eine Änderung an Stack oder Anforderungen entscheidet der Auftraggeber. ONLYOFFICE gehört zur Basis, Zed ist im nachinstallierbaren Entwicklungsprofil verbindlich. Spiele, der Steam-Client und Office-Pakete einschließlich ONLYOFFICE sind von der Theme-Pflicht ausgenommen. Für vergleichbar große Anwendungen gilt die Ausnahme, wenn für die benötigten Funktionen keine gleichwertige Alternative verfügbar ist. Im Manifest sind dafür Funktionsumfang, untersuchte Alternativen und Ergebnis zu vermerken. Größe allein genügt nicht. Der DMS-Spielelauncher und die ausdrücklich verpflichtenden Desktop-, Browser- und Portalflächen behalten ihren Live-Vertrag.
- Das Projekt liefert ein englisch dokumentiertes Monorepository, Installations- und Bedienwerkzeuge, Konfigurationen, Theme-Adapter, Betriebsanleitungen und einen Abnahmebericht. Projektskripte konfigurieren ein bestehendes System. Partitionierung, Desktop-Distribution als eigenes ISO und automatisierte Bare-Metal-Wiederherstellung liegen außerhalb des Auftrags.

## 2. Architektur und Repository

Öffentliche Projektnamen sind `nlzOS` für den Desktop und `nlz` für die installierte Kommandozeile. Benutzer rufen eigene Werkzeuge über `nlz <subcommand>` auf. `nlz --help` listet die verfügbaren Unterbefehle. Der Bootstrap läuft bereits vor Installation der CLI. Distributionsspezifische Paket- und Systemaktionen liegen in `nlzOS`. Das öffentliche Repository `dotfiles` enthält portable Benutzerkonfiguration und verwendet bei plattformspezifischen Einstellungen bedingte Templates. Auf anderen Distributionen kann es unabhängig mit `chezmoi init ACCOUNT` initialisiert werden. Der nlzOS-Bootstrap wendet die vereinbarten Prüf- und Sicherungsregeln vor der ersten Übernahme an. [chezmoi – init](https://www.chezmoi.io/reference/commands/init/)


Das Komponentenmanifest ordnet jeder verwalteten Datei ihren Schreiber, Geltungsbereich (System oder Nutzer), Installationsmodus (vollständige Projektdatei, initialer Standardwert oder native Integration) und Laufzeitbesitzer zu. Diese Zuordnung steuert auch Konfliktbehandlung und Wiederanlauf.

| Bereich | Verantwortlicher Prozess oder Komponente | Schnittstellen und Besitz |
|---|---|---|
| Grafische Sitzung | Niri, DMS, XWayland bei Bedarf | Niri-Sitzungsstart mit systemd-Benutzerumgebung. DMS ist einziger Shell-Anbieter für Panel, Benachrichtigungen, Zwischenablage, OSD und Controls. |
| Hardware | Distribution, udev, UPower, logind, NetworkManager, PipeWire/WirePlumber, BlueZ | Native Events und APIs. Kleine Benutzerdienste nur für fehlende Koordination. |
| Theme | DMS, Matugen und App-Adapter | Registry, Templates und Adapter im Repo. Pro Datei genau ein aktiver Schreiber. DMS-eigene und projektseitige Theme-Pfade haben einen eindeutig dokumentierten Besitzer. |
| Anmeldung und Sperre | greetd, DankGreeter, DMS-Sperre, PAM, GNOME Keyring | Passwort-Fallback. Feste und validierte Datenübergabe für Greeter-Farben. |
| Portale | XDG-Portale für Niri | GNOME für ScreenCast, KDE für FileChooser, GTK als allgemeines Fallback, GNOME Keyring für den Secret-Dienst. Je Schnittstelle genau ein Standardanbieter. |
| Wartung | Zypper, Snapper, installierter Bootloader, Flatpak, rsync | Native Pakettransaktionen und Dateisystemverfahren, zentraler manueller Update-Aufruf. |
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

Sämtliche nlzOS-Eigenentwicklungen laufen direkt als interpretierte Skripte. Bash für Bootstrap, CLI und Theme-Adapter, Python 3 mit Standardbibliothek für strukturierte Daten und komplexere Validierung. Installation und Ausführung müssen ohne Compiler, Build-Schritt oder Installation zusätzlicher Sprachpakete auskommen. Eine bereits vorhandene geeignete Schnittstelle oder ein ohnehin benötigtes Programm hat Vorrang vor einer zusätzlichen Laufzeitabhängigkeit. Das Paketmanifest nennt für jede direkte Abhängigkeit den benötigenden Bestandteil. Externe Komponenten als Abhängigkeiten installieren. Upstream-DMS unverändert konfigurieren. Eine kleine Integration ist zulässig, wenn native Schnittstellen nachweislich fehlen und der konkrete Ansatz freigegeben wurde. Systemd-Benutzerdienste an die grafische Sitzung binden, projektseitig ohne automatischen Neustart. Eigene Integrationen reagieren auf native Ereignisse, bestätigte Aktionen und einmalige Initialisierung. Upstream-eigene Abfragen und automatische Reloads im Betriebsbericht erfassen. Projektseitige Protokollierung ins Journal, Installationsausgabe im Terminal. Keine zweite Debug-Oberfläche. Originalcode MIT, Drittanbieter behalten ihre Lizenz, Start-Wallpaper CC0 1.0. Entwicklungsrepository mit `main`, ohne Git-Submodule und ohne Pflicht zu Release-Tags.

## 3. Installation und DevOps-Paketmanifest

Das Installationsjournal für abgeschlossene Schritte im Installationsstate enthält Zielbenutzer, Projektrevision und ausgewählte Module. Bei geänderter Revision sind die Prüfmerkmale des neu aufgerufenen Stands maßgeblich. Der erste Start benötigt vor dem Basisupdate eine funktionierende native Paket-Snapshot-Integration gemäß Abschnitt 11. Fehlt sie, meldet der Preflight die fehlende Voraussetzung vor der bestätigungspflichtigen Transaktion. Eine unterbrochene Pakettransaktion gilt erst nach erfolgreicher Zustandsprüfung als abgeschlossen.

1. Einstieg ist die Anmeldung als vorhandener normaler Benutzer auf einer bereits bootfähigen openSUSE-Tumbleweed-Minimalinstallation für x86-64. Bereitstellung des Basissystems und eventuelle Festplattenverschlüsselung sind vorgelagerte Aufgaben. Der Projektinstaller beginnt im laufenden System. Vorbedingungen sind Internetzugang und die Möglichkeit, die benötigten Systemaktionen zu autorisieren. Firmware und Hardware nach tatsächlich erkannten Fähigkeiten behandeln. Das Bootprofil und die native Snapshot-Integration nach Abschnitt 9 erfassen.
2. Das vorhandene Speicherlayout gemäß D10 prüfen. Root und `/home` müssen getrennte Btrfs-Subvolumes desselben Dateisystems mit Zstandard-Kompression sein. Übrige Mount-Optionen folgen dem dokumentierten Distributionslayout. Abweichungen vor schreibenden Installationsschritten mit Istwert, Sollwert und betroffener Einhängung melden. Partitionierung und Formatierung gehören zur vorgelagerten Basisinstallation.
3. Der öffentliche Einstieg aus Abschnitt 3 lädt den geprüften Projektstand und startet den lokalen Installer. Im Monorepo richtet `bash install/install.sh` die vollständige Allround-Basis mit den ausgelieferten Standardwerten für den aufrufenden normalen Benutzer ein. Mit `--config PATH` kann eine Eingabedatei übergeben werden. `--module NAME` wiederholt genau das angegebene Modul nach Prüfung seiner Voraussetzungen. Installer fragt höchstens Zielbenutzer und noch nicht vorliegende Installationswerte ab. Eingabedatei vollständig validieren, bevor Änderungen erfolgen. Shell der grafischen Sitzung und sämtliche Benutzerprozesse laufen als Zielnutzer. Privilegierte Installationsschritte verwenden klar begrenzte Systemaktionen.
4. Module in dieser Reihenfolge ausführen. `preflight`, `base-update`, `repositories`, `platform`, `packages`, `system`, `user-config`, `session`, `verify`. `preflight` prüft Plattform, Layout, Zielnutzer, Paketmanagerzustand, Internet und geplante Quellen. `session` aktiviert den Greeter erst nach erfolgreicher Validierung der Sitzungs- und PAM-Konfiguration. Module melden Namen, Ergebnis und nächste Fehlerstelle. Eine aktive Installation pro Host.
5. Den Konfliktfall nach Dateibesitz und Bootstrap-Status gemäß Abschnitt 3 behandeln. Installationsstate unter `/var/lib/nlz/install-state.json` führt pro Modul Abschlussstatus und Verifikationsmerkmale. Vor Überspringen eines abgeschlossenen Moduls die Merkmale gegen den tatsächlichen Zustand prüfen. Bei einem vorübergehenden Downloadfehler gilt die interaktive Wiederaufnahme. Ein endgültiger Installationsfehler beendet den Lauf. Wiederholung ergänzt fehlende Bestandteile und führt die Verifikation erneut aus. Weicht eine vorhandene Zieldatei von der im Installationsmanifest dafür vorgesehenen vollständigen Projektdatei ab, gilt bei Erstinstallation, Profilinstallation und Wiederanlauf die Konfliktregel unten.
6. Installer legt keine Partitionen an und verändert keine Partitionstabelle. Abweichendes Root-/Home-Layout stoppt `preflight` vor schreibenden Installationsschritten. Fehlende unterstützbare Peripherie meldet der Installer als Warnung. Eine fehlende zwingende Softwareabhängigkeit stoppt die Installation. Kein separater Preview-, Repair- oder Uninstall-Modus. Das Runbook enthält manuelle Entfernung anhand der Eigentümerliste und Wiederherstellung anhand der Sicherungen.
7. Erster Login ist ohne Einrichtungsassistent vollständig. Die Zeitzone der Basisinstallation bleibt erhalten. Systemsprache und Tastatur werden bei der Erstinstallation explizit nach Abschnitt 16 gesetzt. Automatische Erkennung und Anordnung der Ausgaben, statisches Start-Wallpaper und Dunkelmodus aktiv.

8. Nach erfolgreichem Abschluss von `verify` erscheint eine kurze englische Zusammenfassung mit Installationsergebnis, gegebenenfalls Hardwarehinweisen und dem nächsten Schritt. Ist ein Neustart erforderlich, den Grund und die Empfehlung anzeigen. Den Zeitpunkt bestimmt der Nutzer. Kann die Sitzung sofort starten, in einem interaktiven Terminal „Start graphical login now? [y/N]“ anbieten. Nur nach ausdrücklichem Ja den konfigurierten Greeter starten. Bei Nein, Enter oder nichtinteraktivem Aufruf erfolgreich zur Shell zurückkehren und den manuellen Startbefehl anzeigen. Bei unklarem Neustartbedarf den Status als unbekannt melden und einen Neustart empfehlen. Ein Installationsfehler führt zum bestehenden Fehler- und Wiederanlaufpfad.

Minimaler Installationsinput:

```toml
schema_version = 1
user = "desktop"
packman_essentials = true
flatpak_fallback = true
```

Installer-Rückgaben: `0` Erfolg, auch mit Gerätewarnungen, `2` ungültige Eingabe, `3` nicht erfüllte Voraussetzung, `4` aktiver konkurrierender Lauf, `5` gescheitertes Modul oder Verifikation, `6` durch den Nutzer abgelehnt oder beendet. Meldungen nennen Modul, Ursache, gespeicherte Sicherung und Wiederanlaufweg. Keine geheimen Werte protokollieren.

### Konfliktregel für Installationsdateien

Beim initialen Bootstrap übernimmt chezmoi die im Manifest aufgeführten Benutzer-Dotfiles. Vor dem ersten Überschreiben einer abweichenden vorhandenen Datei ihren lokalen Inhalt und die Originalmetadaten unter `$XDG_STATE_HOME/nlz/backups/<bootstrap-id>/` sichern. Symlinks als Links sichern. Den geprüften absoluten Sicherungspfad unmittelbar auf der Konsole ausgeben. Bei Sicherungsfehler vor dem Überschreiben stoppen. Fehlende Ziele direkt anlegen, identische Dateien übernehmen.

Ein unterbrochener Erstlauf verwendet bei Wiederaufnahme dieselbe Bootstrap-ID und prüft pro Ziel den bereits erreichten Stand. Die ursprüngliche Sicherung bleibt erhalten. Erst nach erfolgreicher Übernahme und Verifikation den initialen Dotfile-Bootstrap für den Benutzer als abgeschlossen markieren. Danach gilt der chezmoi-Quellstand für die verwalteten Dotfiles. Bei erneutem Anwenden, späterer Profilinstallation und Projektupdate gleicht das Projekt die ausgewählten verwalteten Ziele ohne erneute Bootstrap-Sicherung und ohne Überschreibabfrage ab. Änderungen direkt an einer Zieldatei können dabei überschrieben werden.

Für vollständige projektverwaltete Systemdateien außerhalb der Dotfile-Verwaltung gilt weiterhin die eigene Installer-Regel: Abweichenden Bestand unter `/var/lib/nlz/backups/<lauf-id>/` sichern, Sicherung prüfen und ihren absoluten Pfad vor der Ersetzung ausgeben. Generierte Theme-Dateien unterliegen dem Adaptervertrag in Abschnitt 6.

### Terminalführung, Netzunterbrechung und Aktualisierung der Basis

Installer und `nlz` verwenden die gemeinsame Bash-Bibliothek `lib/ui.sh` für englische Statuszeilen, Bestätigungen, Fehler und Listen. Die Bibliothek kapselt fzf und die nummerierte Bash-Auswahl. Profilzustände heißen einheitlich `Available`, `Installed`, `Incomplete` und `Failed`. Bestätigungsfragen nennen die konkrete Aktion und die betroffenen Profile. Kurze Überschrift, erkennbare aktuelle Auswahl, verständliche Statuswörter und eine knappe Tastenhilfe bilden die Standardansicht. Farbe unterstützt die Orientierung. Texte bleiben bei deaktivierter Farbe, schmalem Terminal und ohne Symbolschrift verständlich. `NO_COLOR` beachten. Umgeleitete Ausgaben erhalten lesbare Textzeilen ohne Cursorsteuerung.

Fragen mit mehreren vorgegebenen Antworten bieten im interaktiven Terminal eine Liste. Für die reguläre Sitzung das bereits im Basismanifest enthaltene fzf nutzen. Pfeiltasten bewegen die Auswahl, Enter bestätigt, Esc bricht ohne Anwendung der ausstehenden Wahl ab. Bei echter Mehrfachauswahl markiert Tab einzelne Einträge, Enter bestätigt die markierte Menge. Bei leerer Mehrfachauswahl keine Aktion auslösen. Vor Verfügbarkeit von fzf sowie auf einfachen Textkonsolen bietet dieselbe Frage nummerierte Optionen per Bash, einschließlich klarer Abbruchmöglichkeit. Für mehrere Einträge sind durch Leerzeichen getrennte Nummern zulässig. Ungültige Eingaben zeigen die Liste erneut. Ohne interaktives Terminal gelten die dokumentierten nichtinteraktiven Pfade. Zypper behält für seine Transaktionen die eigene Bestätigung.


Jeder gestartete Schritt zeigt eine kurze englische Meldung mit laufender Nummer und Gesamtzahl, zum Beispiel `[2/9] Checking base system updates`. Beim Einzelmodulaufruf bezieht sich die Zählung auf die ausgeführten Schritte. Interaktive Fragen nativer Werkzeuge samt Kontext und Antwortmöglichkeiten vollständig auf dem Terminal anzeigen. Im Fehlerfall Modul, konkrete Ursache und den zum Aufruf passenden Wiederanlaufbefehl nennen. Bei Start über die heruntergeladene Startdatei lautet dieser im ursprünglichen Verzeichnis `bash i`.

Bei einem vorübergehenden Netz- oder Downloadfehler bleibt der bereits gestartete Bootstrap bzw. Installer im interaktiven Terminal offen. Er nennt die fehlgeschlagene Quelle und wartet ohne Zeitlimit auf **Retry** oder **Quit**. Erst Retry löst den nächsten Versuch aus. Gibt Zypper bereits einen geeigneten Wiederholungsdialog aus, diesen nutzen und keine zweite Abfrage darüberlegen. Quit beendet den Projektlauf geordnet. Bereits abgeschlossene Schritte bleiben verifizierbar. Ohne Terminal bei erforderlicher Eingabe mit Diagnose beenden. Diese Regel setzt voraus, dass die Startdatei bereits läuft. Scheitert der erste curl-Aufruf, kehrt die Shell zurück und der Nutzer kann denselben Einzeiler erneut aufrufen. Signatur-, Prüfsummen-, Resolver- und RPM-Transaktionsfehler sind keine temporären Downloadfehler.

Nach erfolgreichem Preflight prüft `base-update` mit aktuellen Metadaten der bestehenden freigegebenen Basisquellen den Plan für `zypper dup`. Dies geschieht vor dem Hinzufügen der Desktop-Quellen. Bei leerem Plan direkt fortfahren. Andernfalls in der nativen Transaktionsansicht Installationen, Aktualisierungen, Entfernungen und gegebenenfalls Downgrades anzeigen und einmal die Freigabe für genau diesen Plan einholen. Die native Bestätigung genügt. Ablehnung beendet den Lauf vor der Desktop-Einrichtung. Beim Wiederanlauf den aktuellen Paketstand erneut prüfen. Nur einen aktuell anstehenden Plan zur Bestätigung vorlegen. Nach erfolgreicher Transaktion unmittelbar mit den Desktop-Modulen fortfahren. Bei fehlgeschlagener RPM-Transaktion den Paketmanagerzustand prüfen und die betroffene Stufe mit Diagnose beenden. Das Basisupdate verwendet dieselben Speicher- und Snapshotprüfungen wie der Wartungsablauf. Flatpak-Aktualisierungen gehören nicht zu dieser Stufe.

### Kurzer Startbefehl ab der Textkonsole

Die englische README beginnt mit genau einer manuell eintippbaren Befehlszeile. DevOps veröffentlicht die kleine Startdatei `i` per HTTPS über die GitHub Pages des öffentlichen Projekt-Repositories. Bis zur Festlegung des GitHub-Kontos gilt die folgende Schreibweise als Vorlage:

```bash
curl -fO https://ACCOUNT.github.io/nlzOS/i && bash i
```

Bei Veröffentlichung steht in der README der tatsächliche Kontoname. Ein normaler Benutzer führt die Zeile in einem beschreibbaren Verzeichnis aus, in dem der Name `i` frei ist. curl und Bash sind Voraussetzungen des Minimalprofils und werden bei der Prüfung der Basisinstallation erfasst. Der erste Aufruf benötigt weder Git noch ein GitHub-Konto des installierenden Nutzers. Die Startdatei wird vollständig heruntergeladen, bevor Bash sie ausführt. Die Standardeingabe bleibt mit dem Terminal verbunden.

Die veröffentlichte Startdatei enthält den exakten Git-Commit und die SHA-256-Prüfsumme des dazugehörigen freigegebenen Projektarchivs. Sie lädt das Archiv in ein temporäres Verzeichnis, prüft es und stellt den Projektstand erst nach Erfolg unter `$XDG_DATA_HOME/nlz/installer/<commit>` bereit (Standardbasis `~/.local/share`). Von dort startet sie den bestehenden Bash-Installer als angemeldeter Benutzer. Beim Archivdownload gilt die interaktive Wiederaufnahme. Ein Prüfsummenfehler beendet den Vorgang vor der Systemkonfiguration. Der lokale Wiederanlaufbefehl wird vor Übergabe an den Installer ausgegeben. Ein wiederholtes `bash i` mit derselben Startdatei verwendet denselben verifizierten Stand. Ein stabiler Bootstrap wird erst nach erfolgreichem Test des zugehörigen Archivs veröffentlicht. Das README-Beispiel ist Bestandteil der Releaseprüfung. [GitHub Pages für Projekt-Repositories](https://docs.github.com/en/get-started/start-your-journey/deploying-your-website-automatically)

### Kurzer Einzeiler für ein eingerichtetes System

Der Erstinstaller bleibt unter `i`. Für Projektupdates stellt die README einen zweiten Einzeiler bereit:

```bash
curl -fO https://ACCOUNT.github.io/nlzOS/u && bash u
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

Für diese Kurzform sind logische ID und RPM-Name identisch. Quelle ist eine der zugelassenen offiziellen Tumbleweed-Quellen, die Architektur ist für das Zielsystem geeignet und die Prüfung erfolgt über die RPM-Datenbank. Sonderfälle erhalten im selben Manifest einen detaillierten Eintrag unter `[packages.<id>]`. Er enthält Paket-/App-ID, Typ, Bezugsquelle, Profile, Prüfmethode und erforderliche Aktivierung. Für Flatpaks zusätzlich Remote und Installationskontext angeben. Widersprüchliche Definitionen für dieselbe ID bei der Manifestvalidierung melden. Installationsbefund getrennt mit Tumbleweed-Stand, aufgelöstem Paket, Version, Architektur und Herkunft erfassen.

Bei jedem vollständigen Installerlauf, beim Paketmodul und beim Ergänzen eines Profils prüft der Installer die wirksame Sollmenge gegen das tatsächlich installierte Inventar. Die Sollmenge umfasst die Basis sowie bereits gewählte und neu angeforderte Profile. Die Profilwahl wird pro Gerät gespeichert. Eine unterbrochene Profilinstallation bleibt als angefordert erkennbar. Ein früherer Modul-Erfolg oder ein gleicher Manifest-Hash darf den Istvergleich nicht überspringen. Mehrfach benötigte Titel einmal installieren. Fehlende Titel mit Paketname und Profil im Terminal anzeigen, installieren und anschließend verifizieren. Ein nicht auflösbarer Eintrag nennt Profil, Paket und Quelle. Ein vollständiger Sollstand erfordert keine zusätzliche Paketinstallation. Das vorgeschaltete Basisupdate behält seinen eigenen Ablauf.

Das Entfernen eines Eintrags aus dem Manifest löst keine Deinstallation aus. Ein manuell entferntes Paket, das weiterhin zur Sollmenge gehört, wird beim nächsten Abgleich wieder ergänzt. Nach einem veröffentlichten Manifest-Commit lädt der Update-Einzeiler die neue Projektrevision. Alternativ lässt sich der Installer im aktualisierten Checkout direkt starten. Die bestehende lokale Startdatei `i` verwendet weiterhin ihre gebundene Revision.

- Quellenpriorität: geeignete offizielle RPMs, gezielt freigegebene native Pakete, Flatpak bei fehlendem geeigneten nativen Paket. Verifizierte vorgefertigte Upstream-Releases als einzeln ausgewiesene Alternative, wenn die vorherigen Bezugswege die Anforderungen nicht erfüllen. Für direkt installierte Dateien bevorzugt `/usr/local` und eindeutiges Installationsinventar. Signaturen/Prüfsummen des Upstreams prüfen, sofern bereitgestellt. Bei fehlendem verifizierbarem Bezug eine freigegebene Alternative oder dokumentierte Freigabe einholen.
- Kandidaten für den unter D05 zu verifizierenden Manifest-Eintrag sind die upstream dokumentierten stabilen OBS-Ziele `home:duxlabs-dev:dms` und `home:duxlabs-dev:dux-repo` für Tumbleweed, falls offizielle RPMs fehlen. Stabile Pakete verwenden. Quickshell, Matugen, Suchdienst und der Greeter sind auf vollständige Auflösung zu prüfen. Pakete und Repository-URLs aus dem verifizierten Manifest verwenden. Upstream-Schnellinstaller mit fremden Konfigurationsaktionen ist nicht Teil der Installation.
- Packman Essentials nur für nachweislich benötigte Codec-Pakete, mit freigegebener Bezugsquelle und explizit dokumentierten Paket-/Vendor-Zuordnungen. Keine pauschalen Anbieterwechsel. Manuelle Quellpflege durch DevOps mit Zypper, reguläre Prioritäten. Keine Version-Pins. Fehlende Paketauflösung ist ein technischer Befund und keine implizite Projektfreigabe.
- Installer und Wrapper speichern keine eigene Log-Historie. Direkte Releases werden separat manuell aktualisiert. Gleiche Konfiguration und dokumentierte Versionsstände sind reproduzierbar beschrieben. Die Rolling-Release-Paketquellen implizieren wechselnde Binärstände.

## 4. Desktop und Eingabe

Fensterbreiten beziehen sich auf die nach Panel und Abständen nutzbare Breite der Zielausgabe. Eine explizite Benutzerregel hat Vorrang vor app-spezifischem Standard und allgemeiner Halbbreite. Die Regeln gelten beim Öffnen. Eine anschließend manuell veränderte Breite bleibt beim Fokuswechsel erhalten.

| ID | Erwartetes Verhalten |
|---|---|
| DESK-01 | Scrollbares Tiling als Standard. Niri regelt Fensterbreiten je Anwendung und nutzbarer Fläche. Bei fehlender App-Regel zunächst halbe nutzbare Breite, für Terminals und Editoren ebenfalls halbe Breite, für Browser und Office bevorzugt zwei Drittel. Native Regeln erlauben Größe, Platzierung, Workspace und Ausgabe. Zusätzliche Layouts sind optional. |
| DESK-02 | Pro Ausgabe dynamische eigene Workspaces. Überblick für den aktiven Bereich, Fenster per Drag-and-drop zwischen Workspaces verschieben. Ganze Workspaces über native Aktionen umordnen. Leere dynamische Workspaces nach nativer Niri-Semantik behandeln. Ziehen ganzer Workspaces ist optional. Beim Wiederanschließen gelten die nativen Ausgabe- und Workspace-Regeln gemäß Abschnitt 17. |
| DESK-03 | Click-to-focus als Standard, umschaltbare Fokuspolitik. Fenster per Maus verschieben und über Rand/Geste bzw. Mod+rechte Maustaste skalieren. Vierfinger-Wischen nach oben öffnet den Überblick. Standard-Dreifingergesten für Scroll-/Workspace-Navigation gemäß der installierten Niri-Version dokumentieren. Touchscreen gestattet direkte Interaktion. Tastatur- und Mauspfad für Übersicht, Fokus, Launcher und Sperre bereitstellen. |
| DESK-04 | Rahmen und runde Ecken. Schnelle minimale Animationen, Richtwert 150 ms für eigene UI-Übergänge. GPU-Effekte und HDR standardmäßig aus. Fraktionale Skalierung, Bildwiederholrate, VRR und XWayland je nach Gerät/Anwendung. XWayland über native Niri-Integration mit xwayland-satellite, soweit verfügbar. Rotation, Skalierung und Refresh im Monitorprofil. Laufzeitfähige Einstellungen ohne Sitzungsneustart. |
| DESK-05 | Nach neuer Anmeldung ist app-eigene Wiederherstellung nutzbar. Systemweites Wiederöffnen und Platzieren optional, mit separat erfasstem Ergebnis. Gewöhnlicher App-Autostart über native Mechanismen. |
| SHELL-01 | Panel auf jedem Monitor zeigt lokale Workspaces und lokale Fensterinformationen. Einstellbar sind oben, unten, links, rechts sowie sichtbar, automatisch ausblenden und verborgen. Ein durchgängiges oder schwebendes Panel ist konfigurierbar. Optionaler Dock-/Taskbar-Modus. GUI für Module und Hardware-bezogene Sichtbarkeit. Standard ohne Desktop-Widgets und dauerhafte Leistungsmetriken. |
| SHELL-02 | Zentrierter Launcher mit App-Namen, Dateiname/Pfad und explizitem Befehlsmodus. Dateisuche standardmäßig im Home-Verzeichnis ohne versteckte, ausgeschlossene oder nicht lesbare Pfade. Dateinamenindex ohne Inhaltsindex. Gewählte Ergebnisse per Enter oder Klick. Gesonderter durchsuchbarer Fensterumschalter mit Vorschau, Suche nach Titel/App und Fokusaktion; native Übersicht bleibt separat. |
| SHELL-03 | Kompaktes Control Center, Einstellungen für häufige Funktionen, Benachrichtigungen und Verlauf in der Sitzung, anpassbares gemeinsames OSD, durchsuchbare Text-/Bild-Zwischenablage, Uhr und Datum, Mediencover/Titel/Fortschritt, Wallpaper-Galerie mit Vorschau und Power-Menü. Bilder der Zwischenablage über sichtbare Vorschauen und vorhandene Metadaten suchen, ohne OCR. Steuerung per Tastatur und Maus. Die Sitzung löscht ihren Zwischenablageverlauf bei Beendigung. |
| SHELL-04 | Power-Menü bietet Sperre, Abmelden, Neustart, Herunterfahren, Suspend und bei unterstütztem Profil Hibernate. Unverfügbare Hardwareaktionen sind im Panel verborgen und in Einstellungen als unverfügbar markiert. |

### Vorhandene Desktop-Bedienung

- DMS stellt Panel, Spotlight, Benachrichtigungen, Mediensteuerung, OSD und Zwischenablage bereit. Für Dateisuche die Upstream-Integration dsearch mit den Suchgrenzen aus SHELL-02 konfigurieren. Die DMS-Zwischenablage ohne Datenbankpersistenz betreiben und beim Sitzungswechsel prüfen.
- Die vorhandenen DMS-Einstellungen für Niri-Fensterregeln, Eingabe, Displays und Tastenkürzel nutzen. Das Komponentenmanifest weist gemeinsam verwalteten Vorgaben und von DMS geschriebenen Dateien jeweils einen eindeutigen Besitzer zu. Den vorhandenen DMS-/Niri-Fensterumschalter zunächst auf Titelsuche, Vorschau und Fokusaktion prüfen. Fehlt davon ein Pflichtmerkmal, den Befund vor weiterer Implementierung zur Entscheidung vorlegen.
- Für Bildschirmfreigaben die vorhandene DMS-/Niri-Option zum Ausblenden von Benachrichtigungs-Popups verwenden, soweit die Zielversion sie unterstützt. Das ScreenCast-Portal bleibt für Auswahl und Freigabe zuständig.

[DMS-Übersicht](https://duxlabs.dev/docs/2.2/dms/overview) · [Niri-Integration](https://duxlabs.dev/docs/2.2/dms/compositors) · [Clipboard](https://duxlabs.dev/docs/2.2/dms/cli-clipboard) · [Dux Search](https://duxlabs.dev/docs/2.2/dsearch/) · [Screenshots](https://duxlabs.dev/docs/2.2/dms/cli-screenshot)

### Startprofil und Eingabebelegung

Dunkel, statisches abstraktes Original-Wallpaper `assets/start-dark.webp`, 3840 × 2160, CC0, SHA-256 im Asset-Manifest. Vor erster Login-Freigabe Asset erstellen, Farbextraktion und Lesbarkeit prüfen. Noto Sans 11 pt, JetBrains Mono 11 pt, Breeze-Icons, Cursor 24 px entsprechend Hell-/Dunkelmodus. Oberes sichtbares Panel pro Monitor mit Höhe 36 logischen Pixeln. Dock aus. Abstand zwischen Fenstern 8 logische Pixel, Radius 8, Rahmen 2. Keine automatische tageszeitabhängige Modusumschaltung. Schrift, Icon-, Panel- und Cursorgrößen, Abstand und Radius zentral konfigurierbar. Symbolische Icons nutzen die Palette, reguläre App-Icons ihre eigene Gestaltung.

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

Niri-/DMS-eigene Defaults werden gegen diese Belegung geprüft. Kollisionen mit festgelegten Kombinationen werden durch eindeutigen Besitz der Bindings beseitigt. Mauswege für alle aufgeführten Aktionen dokumentieren.

## 5. Hardware, Energie und Leistung

Für die reproduzierbare CPU-Messung zwei aggregierte /proc/stat-Stände über das gesamte Messfenster erfassen. Gesamtzeit ist die Summe der Differenzen von user, nice, system, idle, iowait, irq, softirq und steal. CPU-Prozent = 100 × (Gesamtzeit − idle-Differenz − iowait-Differenz) / Gesamtzeit. guest und guest_nice nicht nochmals addieren. Ungültige Zählerdifferenzen erfordern eine neue Messung. RAM-Werte aus /proc/meminfo für den Byte-Vergleich mit 1024 multiplizieren.

| ID | Vorgabe |
|---|---|
| HW-01 | Bei Installation und jedem Boot Geräte erkennen, Benutzerprofil bei Sitzungsstart ableiten und Cache bei Geräteereignissen aktualisieren. Reihenfolge der Profile: VM bei positivem Hypervisor-Nachweis, sonst Convertible bei belegter Tabletmodus-Fähigkeit oder gemeldetem Convertible-Gehäusetyp, sonst Notebook bei Notebook-Gehäusetyp oder integriertem Deckel, sonst Desktop. Ein Akku allein dient nur zusammen mit integriertem Display als Notebook-Indiz. Geeignete Capability-Prüfung für jede Funktion. Overrides nur über Datei. Cache hält Hardwaremerkmale und Zeit der letzten Prüfung, bleibt lokal und kann bei Bedarf neu aufgebaut werden. |
| HW-02 | Neue externe Geräte beim Anschluss mit passender Aktion anbieten, etwa Datenträger öffnen, einhängen oder ignorieren. Zusätzliche lokale Festplatten erkennen und zur manuellen Einhängung anbieten. Monitor-Hotplug und Umschaltung auf geeignete Audiogeräte erfolgen automatisch. Der Nutzer bestätigt keine Treiber- oder Firmwareinstallation im laufenden Sitzungsprozess. Ausgabedateien, Profile und Skripte enthalten keine festen Geräte- oder Schnittstellennamen. |
| HW-03 | Intel, AMD und NVIDIA mit passender Distributionstreiber-/Firmwareauswahl, CPU-Microcode und stock Kernel. Offizieller NVIDIA-Treiber aus freigegebener Quelle, wenn das Geräteprofil ihn unterstützt. Hybrid standardmäßig stromsparende integrierte GPU, expliziter PRIME-Offload für geeignete Anwendungen. Prüfen mit Geräteinventar und Renderer-Nachweis. Hypervisor-Integration passend zur erkannten Plattform. Unbekannte Hardware warnen und vorhandene Plattformfähigkeit nutzen. Secure Boot und Hibernate getrennt sowie gemeinsam prüfen. Firmwareparameter oder Secure Boot nie stillschweigend ändern. |
| HW-04 | DMS-Bedienung und natives IPC für Helligkeit des internen Displays und unterstützte externe DDC/CI-Ausgaben per GUI und Hardwaretasten verwenden. Unterstützte Tastaturbeleuchtung per GUI und Tasten. Vorhandene DMS-Ausgabeprofile für Auflösung/Refresh, Rotation und Skalierung auf dem Zielstand prüfen. Dock und Ausgabewechsel gemäß Abschnitt 17 den nativen Komponenten überlassen. Touchpad mit Beschleunigung, Palm-Rejection und Gesten. Touch, Rotation und Tabletmodus nur anhand tatsächlich vorhandener und funktionierender Eingabe-/Sensorpfade aktivieren. |
| HW-05 | Webcam-Aktivität und Bildschirmfreigabe sichtbar signalisieren, soweit zuverlässige Ereignisse verfügbar sind. Webcam-Steuerung, Mikrofonwahl und globales Stummschalten bei verfügbaren Fähigkeiten. Bluetooth koppeln und wiederverbinden. Wechseldatenträger mit konfigurierbarem Automount, standardmäßig Nachfrage, und grafischem Auswerfen. Unterstützte Drucker und Scanner erkennen und konfigurieren. Keine UPS-Integration. |
| PWR-01 | Beim Sitzungsstart und Stromquellenwechsel Balanced bei Netz, Power Saver auf Akku wählen. Performance manuell verfügbar, wenn die Plattform es anbietet. Manuelle Auswahl bleibt bis zum nächsten Stromquellenwechsel. Ladestand und Ladestatus anzeigen. Keine projektseitigen Ladegrenzen. Akkuwarnungen beim Erreichen oder Unterschreiten von 15 % und 5 %, je Schwelle einmal pro Entladephase, ohne projektseitige Zwangsaktion. |
| PWR-02 | Leerlauf seit letzter Eingabe messen. Nach Ende eines Inhibitors beginnen die zuvor gehemmten Zeitgeber erneut. Netz: Sperre 10 min, Suspend 30 min. Akku: Sperre 5 min, Suspend 15 min. Aktive Medienwiedergabe mit gültigem Medieninhibitor hält den automatischen Leerlauf-Suspend und, für Video, die automatische Sperre an. Präsentationsmodus hemmt beides. Manuelle Sperre bleibt verfügbar. Deckel- und Dock-Ereignisse folgen Abschnitt 17. |
| PWR-03 | DMS-Power-Menü und integrierten IdleMonitor für Sperre, Suspend und angebotenen Hibernate nutzen. Resume über die Systemfunktionen der Distribution prüfen. Keine eigene Energiesteuerung aufbauen. Hibernate auf unterstütztem Notebook/Convertible mit persistentem Resume-Swap, funktionierendem Resume-Pfad und ausreichend Speicher für das Abbild. Im Basisinstaller als Richtgröße RAM auf volle GiB aufrunden und 1 GiB Reserve hinzufügen. Eine dedizierte Swap-Partition ist der Standard für Hibernate-Profile. Ein vorhandener Btrfs-Swapfile-Pfad ist zulässig, wenn Subvolume-Ausschluss, persistenter Resume-Pfad und physischer Resume-Offset nachgewiesen und im Runbook verzeichnet sind. Reicht der Platz nicht, verbleibt ein Hardware-/Layoutbefund zur Auflösung vor Abnahme. ZRAM zählt dabei nicht als Resume-Ziel. Fehlender Resume-Pfad auf ansonsten unterstütztem Testgerät ist ein Abnahmefehler. |
| PERF-01 | Idle-RAM unter 1.500.000.000 Byte. CPU unter 1 % der aggregierten Kapazität aller logischen CPUs. Volle Sitzung und reguläre Dienste, keine Nutzeranwendungen und kein dauerhaftes Monitoring. Statischer Wallpaper-Lauf ist verbindlich. Animierten Lauf separat mit gleichem Verfahren messen, ohne eigenen Grenzwert. |
| PERF-02 | Fünf Minuten Wartezeit nach vollständiger Anmeldung, fünf Minuten Messzeit. RAM als Median von fünf im Minutenabstand ermittelten Werten aus MemTotal minus MemAvailable. CPU über Differenz der systemweiten CPU-Zeiten über das Messfenster, Busy-Anteil des aggregierten CPU-Kontos. Prozessorzahl, Lastquelle, Swap/ZRAM, Kernel, aktive Dienste und Wallpaper-Asset dokumentieren. Standardwerkzeuge wie free, ps, btop, systemd-analyze, journalctl und /proc für manuelle Erhebung verwenden. |
| PERF-03 | Stock Kernel, Scheduler, CPU-Profilverwaltung, Treiber und OOM-Politik. systemd-oomd erst nach belegter Verbesserung. Startregel für ZRAM: Bis 16 GiB RAM ein Gerät mit 50 % des RAM, höchstens 4 GiB, darüber standardmäßig aus. Bei bis zu vier logischen CPUs LZ4 vor Zstandard versuchen, darüber Zstandard vor LZ4. Wenn beide fehlen, verfügbaren Kernelstandard prüfen. ZRAM hat höhere Priorität als persistenter Swap. Das Resume-Ziel bleibt physisch persistent. Abweichungen von der Startregel anhand der Messwerte begründen. TRIM für SSDs. Keep-alive, Journal und Caches mit Distributionsverhalten. HDDs erhalten keine Sondertuning-Regeln. Boot durch Verzögerung nichtkritischer Dienste verbessern. CUPS bleibt aktiv, libvirt wird im Profil Virtualization bei Bedarf aktiviert, Docker im Profil Development ausschließlich manuell. Datei-Preload bleibt standardmäßig aus. Nur bei belegtem Zeitgewinn für häufig genutzte Apps als Option umsetzen, maximal 5 % des vor dem Lauf verfügbaren Speichers. Anwendungsprozesse werden hierfür nicht geöffnet. Animationseffekte und unnötige Boot-Dienste haben Vorrang als Optimierungsziel vor Änderungen an Datenintegrität oder Pflichtdiensten. |

## 6. Wallpaper und Live-Theming

### Verhalten

- DMS stellt Wallpaper-Auswahl, Vorschau und das Verhalten der Farbquelle bei Ausgabewechseln über seine nativen Funktionen bereit. Unterstützte Optionen für statische und animierte Bilder pro Shell-Version dokumentieren. Eine bewusste erneute Auswahl in DMS dient zur manuellen Korrektur.
- Aktive Wallpaper bleiben am ausgewählten Dateipfad verfügbar. Vor dem Löschen prüft der Nutzer manuell, ob eine Ausgabe das Bild verwendet, und wechselt gegebenenfalls zuerst das Wallpaper. Das nachträgliche Verschieben oder Löschen einer aktiven Quelldatei liegt außerhalb des Entwicklungs- und Abnahmeumfangs. Es erfordert weder eine zusätzliche lokale Kopie noch eine Dateiüberwachung.
- Bei der Benutzereinrichtung `~/Pictures/Wallpapers` als persönlichen Wallpaper-Ordner anlegen, sofern er fehlt. Vorhandene Bilder erhalten. Unterstützt DMS einen konfigurierbaren Startordner, diesen Pfad als anfängliche Vorgabe setzen. Andernfalls die native Auswahl verwenden und den Pfad im Bedienhandbuch nennen. Das mitgelieferte Startbild separat unter den installierten Projekt-Assets verfügbar halten und seinen stabilen Pfad dokumentieren. Erneute Auswahl des Startbilds läuft über denselben Bestätigungs- und Theme-Ablauf wie bei persönlichen Bildern.
- Manuelle Hell-/Dunkel-Auswahl. Jede bestätigte Wallpaper- oder Modusänderung erzeugt eine frische Matugen-Palette mit dem gewählten unterstützten Schema und automatisch aus dem Bild abgeleiteter Intensität. Standard ist das von der installierten Matugen-Version dokumentierte Standardschema und die automatische Intensität. Animationen verwenden den ersten vollständig dekodierbaren Frame als deterministische Farbprobe. Farbübergänge ohne Farb-Animation. Verarbeitung unmittelbar nach Bestätigung ohne festen maximalen Laufzeitwert.
- Vertrag der Palette ist eine projektseitig versionierte Liste semantischer Rollen. Mindestens `background`, `on_background`, `surface`, `on_surface`, `primary`, `on_primary`, `outline`, `error`, `on_error`. Farben sind opake `#RRGGBB`-Werte. Standardflächen bleiben opak, soweit darstellbar. Für normale Texte projektverwalteter Oberflächen 4,5:1 Kontrast als Abnahmegrenze. Bei unzureichendem Kontrast die vorgesehene native Kontrastoption oder semantische Gegenfarbe prüfen und einen verbleibenden Pflichtfehler dokumentieren. Stabile semantische ANSI-Farben, dynamischer Terminal-Hintergrund und -Vordergrund. Browser nur Rahmen, Tabs und Werkzeugleisten. Webseitenfarben bleiben gleich. Lock- und Dialogfarben ändern sich live, soweit vom konkreten Vertrag gefordert oder nativ unterstützt. Der Freigabe-Auswahldialog bleibt verpflichtend live gestaltet.
- Der Greeter erhält ausschließlich validierte Farbrollen und Farbwerte aus DMS und Matugen. Die Übergabe enthält ausschließlich Farbdaten.

### Registry und Ausführung

- `themes/registry.toml` enthält je Integration ID, installierte Variante, Status (`required`, `candidate`, `optional`), Pflichtflächen, zuständigen DMS- oder App-Anschluss, erforderliche Konfiguration, Dateibesitz und Reload-Nachweis. Eigene Templates und Adapter werden nur bei einem belegten Pflichtbedarf eingetragen. Für ausgenommene Anwendungen setzt das Anwendungsmanifest den Theme-Status `exempt` mit Verweis auf Abschnitt 1. Dafür entfällt der Pflichtadapter. `candidate` erfasst Zed während der Prüfung. Für alle weiteren interaktiven Standardanwendungen gilt der Live-Vertrag aus Abschnitt 16. Für Zed gilt bis zur dokumentierten Einstufung nach Abschnitt 1 die bestehende individuelle Ersatzregel. Für alle themingpflichtigen interaktiven Standardanwendungen sind Funktion und Live-Theming Pflicht. Wenn eine andere App dieselbe Funktion mit besserer Live-Integration nachweisbar erfüllt, wird sie vor einem dauerhaften Theme-Sonderfall bevorzugt und im Manifest eingetragen.
- Vorhandene DMS-/Matugen-Anschlüsse und native App-Konfiguration zuerst nutzen. Für GTK und Qt die von DMS erzeugten Farbdateien verwenden. Kitty bindet die DMS-Theme-Dateien über die dokumentierten Includes ein. Für Dolphin und Neovim die dokumentierten Integrationen erproben. Ein eigener Adapter oder ein eigenes Template ist erst erforderlich, wenn ein konkreter Pflichtfall mit der vorhandenen Integration nachweislich offen bleibt. Eigene Adapter schreiben benötigte Farbdateien atomar und verwenden die native Reload-Schnittstelle. Die Live-Abnahme prüft je Pflichtanwendung ein laufendes Fenster.
- Jeder bestätigte Theme-Wechsel verwendet einen einfachen Anwendungslauf. Projektseitige Wiederholungsversuche, Fehlerbenachrichtigungen, Rückabwicklung und Wiederaufnahme nach einem Absturz entfallen. Eine Korrektur erfolgt bei Bedarf manuell in DMS oder in der betroffenen Anwendung. Die Live-Theming-Pflicht in der Abnahme gilt für die dafür vorgesehenen Anwendungen.

### Proof of Concept vor Umsetzung der Adapter

- Pflichtflächen sind DMS, Niri, Kitty und Firefox. Gesondert den ScreenCast-Auswahldialog prüfen. Für Firefox zuerst DMS mit Pywalfox als dokumentierte Integration auf laufenden Farbwechsel prüfen. Material Fox ist die zweite von DMS dokumentierte Option. Die Ersteinrichtung darf den dokumentierten Neustart erfordern. Die Abnahme späterer Farbwechsel erfolgt in derselben laufenden Browserinstanz mit zwei Testbildern und unverändertem Webseiteninhalt. Für Brave Origin kann der Projektinhaber seinen bestehenden Workflow optional als einzelnen Benutzer-Hook in DMS oder über Matugen `post_hook` einbinden. Der dokumentierte Matugen-Hook ist der Referenzweg. Der Hook bleibt standardmäßig ungesetzt und ist keine Voraussetzung für die Browserinstallation oder die Basisfreigabe.
- Für unter anderem Zed, Qt5/6, KDE, GTK, Electron, Flatpak und Portal-Dialoge pro tatsächlich ausgelieferter Variante Testbefund führen. Die Zed-Theme-Datei ist ein Prüfansatz. Tests reichen vom einzelnen Fenster bis zu repräsentativen Dialogen. Für die tatsächlich als Pflicht eingestuften Flächen ist je Oberfläche ein eigener Nachweis erforderlich.

## 7. Anwendungen und CLI

Für jede Anwendung führt das Manifest genau ein Installationsprofil und die funktionale Abnahme auf. Varianten über RPM und Flatpak erhalten getrennte Pfade und Reload-Belege, sofern beide tatsächlich ausgeliefert werden. Zed wird mit installiertem Development-Profil geprüft, ONLYOFFICE mit der Allround-Basis. Ein Testprotokoll einer Basisinstallation darf Zed als außerhalb dieser Installation ausweisen.

Die folgende Liste fixiert Funktionsumfang und Referenzprodukte. Das Paketmanifest legt nach Zielsystemprüfung die Paket-IDs und Bezugswege fest. Standardanwendung jeweils eine, mit Firefox als Standardbrowser und Brave Origin als zweitem Browser. Alle Standardzuordnungen per GUI und Konfiguration änderbar. Optionale Profile werden manuell gewählt.

| Funktion | Referenzprodukt und prüfbares Verhalten | Theme-Anschluss |
|---|---|---|
| Passwortmanager | Proton Pass ist der Standard-Passwortmanager. Der Installer installiert die offizielle Proton Pass CLI (Befehl `pass-cli`) als Pflichtkomponente der Allround-Basis und prüft ihre Aufrufbarkeit als Zielbenutzer. Fehlschlag unterbricht die Installation gemäß Modulvertrag. | CLI über Terminal |
| Terminal | Kitty, GPU-beschleunigt auf geeigneter Hardware | Pflicht, native Farben-IPC, semantische ANSI-Farben |
| Shell und Prompt | Kitty startet in der Allround-Basis standardmäßig eine interaktive Zsh mit Completion, Vorschlägen, Highlighting und kompaktem Starship-Prompt. Textkonsole und interaktive SSH-Anmeldung verwenden weiterhin die bestehende Login-Shell des Benutzerkontos. Der Installer setzt die Shell ausschließlich in der Kitty-Konfiguration. | Projektseitige Prompt-Konfiguration, übernimmt Terminalpalette |
| Dateimanager | Dolphin mit Tabs, Vorschau, SMB/NFS/SFTP-Zugriff | Qt6/Qt5 nach Paketstand, Dateiliste und Dialog |
| Terminal-Dateimanager | Yazi | Laufende Instanz bzw. Terminalpalette prüfen |
| Browser | Firefox als Standard, Brave Origin (stabiler Origin-Kanal) als zweiter Pflichtbrowser der Basis. Bezugsquelle und Paket-ID im Manifest auf x86-64-Tumbleweed prüfen. | Firefox über DMS-Integration, Brave Origin über optionalen Benutzer-Hook |
| Editor | Kate mit Tabs und Syntaxhervorhebung | Qt-Verhalten und Editorpalette separat |
| Terminaleditor | Neovim | Geöffnete Instanz mit nativer Integration prüfen |
| IDE (Entwicklungsprofil) | Zed | Pflichtanwendung des jeweiligen Profils, Live-Test und gegebenenfalls D01-Freigabe |
| Office | ONLYOFFICE Desktop Editors | Basis-Pflichtanwendung, von Theme-Anforderungen ausgenommen |
| PDF | Okular mit Formularen und Annotationen | Qt-Anschluss prüfen |
| Bilder | Gwenview mit Vorschau und einfacher Bearbeitung | Qt-Anschluss prüfen |
| Video | mpv mit Tastatursteuerung | OSD, soweit unterstützt |
| Lokale Musik | Audacious | Installierte Toolkit-Variante prüfen |
| Archive | Ark mit Dolphin-Integration | Dateiauswahl und Dialoge |
| Screenshot | Native DMS-Funktion über `dms screenshot` und Niri-Tastenkürzel | Region, Ausgabe und aktives Fenster |
| Aufnahme | GPU Screen Recorder als erste Wahl, wf-recorder als Alternative, falls Region/Ausgabe sowie Codec, Containerformat und Qualität damit vollständig konfigurierbar sind | Hilfsoberfläche, Vorschau und Dialog prüfen |
| Rechner | KCalc | Qt-Anschluss prüfen |
| Systemmonitor | btop und KDE System Monitor | Nur auf Aufruf, keine permanente Anzeige |
| Virtuelle Maschinen (Profil Virtualization) | KVM/QEMU, libvirt, virt-manager | GTK-Anschluss, native Autorisierung |
| Container (Entwicklungsprofil) | Rootful Docker | Nur manuelle Daemon-Aktivierung |
| Pakete | Zypper und Flatpak CLI | Kein GUI-Softwarestore |
| Drucken und Scannen | CUPS und SANE, Druckeinstellungen über system-config-printer, einfacher Scan über Skanlite | Einrichtungsdialog und nutzbarer Scan prüfen |
| Snapshot-Verwaltung | Snapper, bestehende GUI bevorzugt. Snapper-GUI bzw. verfügbares openSUSE-Snapper-Frontend zuerst prüfen | Root-Snapshot anlegen und Wiederherstellung einer Testdatei. Systemrollback über die native Bootloader-Integration gemäß Abschnitt 11 |

CLI-Satz: ripgrep, fd, eza, bat, fzf, zoxide, dust, duf, procs, fastfetch, jq, yq, delta, lazygit, tealdeer, hyperfine, just, direnv, curl, wget, rsync, unzip, 7zip und shellcheck. Standardwerkzeuge erhalten. Git gehört zur Basis. Build-Werkzeuge für eigene Projekte des Nutzers gehören ausschließlich ins optionale Entwicklungsprofil, große Toolchains auf Abruf. Kein dedizierter Bildeditor oder Mail-Client. E-Mail über Webmail. Keine vorinstallierten Spiele-Clients, Gaming-Werkzeuge oder Wine. Technische Gaming-Kompatibilität durch funktionierende Grafikbeschleunigung, XWayland und das geeignete Anzeigeverhalten wahren.

## 8. Dienste, Netzwerk und Peripherie

Bei fehlgeschlagenem VPN-Aufbau oder abgebrochener Portalwahl endet nur die betreffende Aktion. Der Screencast-Test prüft zusätzlich, dass nach Abbruch kein neuer Stream existiert und der Aktivitätsindikator nach Ende des letzten Streams erlischt. Beim Wechsel des Wiedergabegeräts den vorhandenen Mikrofon-Mute-Zustand erhalten.

| ID | Vorgabe |
|---|---|
| NET-01 | DMS als Bedienoberfläche für NetworkManager verwenden. WLAN auflisten, verbinden, Signal und Sicherheitsstatus anzeigen. Kabelnetz bevorzugen. Projektvorgabe für gleichartige Default-Routen ist Ethernet vor WLAN. GUI für manuelle IP, Gateway, DNS und einfache Diagnostik von Verbindungsstatus, Route und Namensauflösung. Verbindungsparameter und Geheimnisse in nativen NetworkManager-Profilen. |
| NET-02 | DMS für VPN-Import und Bedienung verwenden. WireGuard und OpenVPN in NetworkManager einrichtbar und verbindbar. Für OpenVPN den passenden NetworkManager-Plugin im Manifest erfassen. Keine vorkonfigurierten Tunnel oder Zugangsdaten. Weitere VPN-Plugins optional. SMB, NFS und SFTP funktionsfähig; Avahi/mDNS bedarfsweise, kein konfigurierter zusätzlicher Dauer-Discovery-Dienst. SSH-Client aktiv nutzbar. |
| NET-03 | DMS bedient BlueZ für Pairing, Reconnect, wiederhergestelltem zuletzt gewählten Betriebszustand, Batterieanzeige bei Meldung, manueller Profil-/Codec-Wahl bei verfügbaren Optionen. Bluetooth-Dateitransfer optional. KDE Connect installieren und auf Verbindung mit einem kompatiblen Prüfgerät testen. |
| AUDIO-01 | DMS bedient PipeWire und WirePlumber mit globalem Ausgaberegler, Mikrofonwahl und Mute. GUI und Tasten setzen Wiedergabe auf 0–100 %. Das OSD zeigt den angewendeten Wert und den Mute-Zustand. Externe Audio-Clients behalten eigene Regelung. Keine persistierten eigenen App-Routen oder Effekte. |
| AUDIO-02 | Voreinstellung beim Anstecken oder Verbinden geeigneter Kopfhörer automatisch auf das neue funktionsfähige Standardgerät umschalten. Ein nicht nutzbarer oder reiner Eingabeknoten wird ignoriert. Bei mehreren zeitgleich geeigneten Geräten zuerst kabelgebundene/USB-Kopfhörer, dann Bluetooth-Kopfhörer, dann andere externe Ausgänge, dann interner Ausgang. Bei zeitlich getrennten Ereignissen hat ein neu verfügbarer geeigneter externer Ausgang Vorrang. Manuelle Wahl gilt bis zum nächsten geeigneten Geräteereignis. Nach Abziehen auf den zuvor gewählten verfügbaren Ausgang, sonst auf die Prioritätsliste zurückfallen. Mikrofonwahl unabhängig von Wiedergabe behandeln. |
| MEDIA-01 | Übliche freie und proprietäre Codecs einschließlich H.264, H.265, AAC, MP3, Opus, VP9 und AV1 als gezielte Prüfgruppe für Wiedergabe. Geeignete GPU-Beschleunigung bevorzugen, Software-Fallback prüfen. Region oder Ausgabe aufnehmen, Codec, Containerformat und Qualität wählbar. Gemeinsames Portal zeigt Auswahl für Bildschirm und Fenster, erhält live die Palette und respektiert Abbruch. |
| MEDIA-02 | Dateiauswahl über das native oder konfigurierte Portal, soweit von der App unterstützt. FileChooser über KDE-Backend und allgemeines GTK-Fallback, ScreenCast über GNOME. Pro Funktion explizite Zuordnung und Test aus nativem Prozess sowie Flatpak-Kontext, wenn Flatpak ausgeliefert wird. Native App-eigene Dialoge im Befund ausweisen. |
| DEV-01 | CUPS dauerhaft betriebsbereit, Netzwerkdrucker und erweiterte Einstellungen. SANE und einfacher grafischer Scan. Geräteerkennung und Basiseinrichtung für unterstützte Modelle. Nicht vorhandene Peripherie als separaten Teststatus führen. |

## 9. Boot, Sperre und Sicherheitszustand

Authentifizierungsabnahme umfasst pro vorgesehenem Pfad eine erfolgreiche Passwortanmeldung und einen fehlgeschlagenen biometrischen Versuch mit anschließendem Passwort-Fallback. Eine schon entsperrte Sitzung oder ein zwischengespeicherter sudo-Zeitstempel darf den Prüfschritt nicht vorwegnehmen. Belege enthalten Status und Pfad, keine Passwörter, Schlüssel oder biometrischen Vorlagen.

- nlzOS übernimmt den von der Tumbleweed-Installation eingerichteten Bootloader. Auf UEFI ist systemd-boot mit openSUSE-`sdbootutil` und Snapper-Integration vorgesehen. Bereits eingerichtete UEFI-Systeme mit GRUB2 oder GRUB2-BLS behalten ihren Bootloader. Für Legacy-BIOS dient GRUB2. Der Preflight erfasst den aktiven Bootloader und prüft die für ihn vorgesehene native Snapshot-Integration. Bootloader-Wechsel und Änderungen an der EFI-Partition sind keine Installationsschritte. Secure Boot auf kompatiblen UEFI-Plattformen verwenden, bei deaktivierter Firmwarefunktion den erforderlichen manuellen Schritt dokumentieren. Projektinstaller deaktiviert Secure Boot nie. Signatur und tatsächliche Ladefähigkeit eines verwendeten proprietären GPU-Treibers kontrollieren. Bei Konflikt zwischen Secure Boot und Hibernate konkrete Hardware, Kernel, Treiber und Fehler melden, mit dokumentierter Auflösungsentscheidung vor Profilfreigabe.
- `greetd` und DankGreeter als einzige grafische Anmeldung, kein Autologin. Ein interaktiver Desktopbenutzer gleichzeitig. Passwort über native PAM-Richtlinien mit Distributionsverhalten bei Fehlversuchen. Für Anmeldung und Entsperren die dokumentierten Fingerabdruckfunktionen von DankGreeter und DMS verwenden. Voraussetzung sind ein kompatibler Sensor, fprintd, die PAM-Integration der Distribution und ein eingeschriebener Finger. Passwort in beiden Pfaden verfügbar halten. sudo und Polkit verwenden ihre native PAM-Richtlinie ohne projektspezifische biometrische Erweiterung. FIDO2 optional. Greeter lädt die letzten validierten Farbwerte und einen fest installierten sicheren Default beim ersten Login.
- DMS-Sperre über sichere Wayland-Sitzungssperre. Jeder Ausgang einschließlich neu angeschlossener Ausgänge bleibt gesperrt. Uhr und Passwort, unterstützter Fingerabdruck und einfache Mediensteuerung, gleiches Layout pro Ausgabe. Wallpaper unscharf, keine Benachrichtigungen auf gesperrter Sitzung. Die native Reaktion nach Deckelöffnung und Aufwachen gemäß Abschnitt 17 dokumentieren.
- GNOME Keyring als Secret Service, PAM-Entsperrung bei Passwortanmeldung. Bei biometrischer Anmeldung bleibt ein passwortgebundener Keyring gesperrt, bis das Benutzerpasswort dafür vorliegt. OpenSSH-Agent als optional aktivierbarer systemd-Benutzerdienst, ohne automatisch hinzugefügte private Schlüssel.
- Firewall und AppArmor standardmäßig inaktiv entsprechend Auftrag. Firewall manuell aktivierbar. Kein automatisch geöffneter eigener Netzwerkdienst. Native Dienste und ihre Listen-Ports im Betriebsbericht aufführen. SSH-Server als manuelles Opt-in, standardmäßig inaktiv. Aktiviertes Projektprofil mit Key-only und Root-Login aus. LUKS2 optional, standardmäßig unverschlüsselt, bei Aktivierung mit Passphrase und Wiederherstellungscredential. TPM2 optional mit gültigem Fallback.
- `sudo` und Shell-integrierter Polkit-Agent. Veränderte Berechtigungen eng auf die erforderlichen nativen Aktionen begrenzen. Rootful Docker mit `docker`-Gruppe für den Zielnutzer gemäß Auftrag. DevOps dokumentiert, dass diese Gruppenmitgliedschaft root-äquivalente Rechte verleiht. Standardautorisierung für libvirt. CUPS und Systemdienste mit nativen Benutzern und Rechten. Greeter und Theme aus validierten lokalen Daten. Keine Root-Shell in der Sitzung, keine Klartextgeheimnisse im Repo oder Journal. Telemetrie und Journal gemäß Anwendungs-/Distributionsdefaults.

## 10. Konfiguration und Git-Synchronisation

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
| `/var/lib/nlz/` | Systemseitiger Installationsstate und eng begrenzte Greeter-Palettenübergabe |
| Native App-Pfade | Über Includes oder ausgewiesene Schlüssel integrieren. Konkrete Pfade, Rechte und Schreiber aus dem Komponentenmanifest. |

Wenn XDG-Variablen fehlen, Standardpfade des Benutzers anwenden. Flüchtige Sitzungsdaten liegen in der Benutzer-Runtime. Eigene private Konfiguration und Zustand nur für den Eigentümer les- und schreibbar. Greeter-Palette von privatem Benutzerzustand getrennt mit minimalen Leserrechten. Ein einziger Validator für GUI-Speicherung und manuelles Reload. Unbekannte eigene Schlüssel, Versionskonflikte, ungültige Typen oder widersprüchliche Werte führen zur atomaren Ablehnung. Letzte gültige Änderung bleibt aktiv. GUI schreibt gültige Änderungen sofort und löst die Laufzeitwirkung aus. Dateiedits eigener Komponenten werden durch `nlz config reload` aktiviert. Native Auto-Reload-Ausnahmen pro Komponente dokumentieren. Migration und Reset manuell nach Vorlage und Sicherung, ohne Sitzungsneustart für laufzeitfähige Einstellungen.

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
- Benutzerbefehle: `nlz config validate [PATH]`, `nlz config reload`, `nlz sync status`, `nlz sync push`, `nlz sync pull`. `config validate` verändert keinen Zustand. Reload meldet angewendete oder abgelehnte Version. Der Sync-Status zeigt den lokalen Git-Zustand und das konfigurierte Remote. Die Programme geben `0` bei Erfolg, `2` bei Eingabe-/Validierungsfehler und `1` bei Betriebsfehler zurück.

### Gemeinsame DMS-Vorgaben und lokale Ausnahmen

chezmoi verteilt die gemeinsamen DMS-Einstellungen als `~/.config/dms/config.d/10-project.json` aus dem öffentlichen Dotfiles-Repository. Die optionale Datei `~/.config/dms/config.d/90-local.json` enthält ausschließlich gerätespezifische Abweichungen. Sie gehört dem Nutzer auf diesem Gerät und ist aus Zielverwaltung und Export ausgeschlossen. Der Installer lässt sie bei Einrichtung, Wiederanlauf und Projektupdates bestehen. Es wird kein exakter Verzeichnisabgleich verwendet, der unbekannte Drop-ins entfernen würde.

DMS lädt die Drop-ins nach der Hauptdatei in lexikografischer Reihenfolge. Ein in beiden Dateien definierter Schlüssel erhält den Wert aus der lokalen Datei. Nach Entfernen des lokalen Schlüssels gilt wieder der aktuelle Projektwert, sofern kein weiteres Drop-in ihn überschreibt. Bei der Erstinstallation wird das Verzeichnis vor dem ersten DMS-Start angelegt. Bei einer bereits laufenden Sitzung wird der dokumentierte einmalige DMS-Neustart zur Aktivierung des neu angelegten Verzeichnisses berücksichtigt.

Bei ausdrücklich lokalen Anpassungen den Schlüssel in der lokalen Datei setzen. Bei GUI-Änderungen den tatsächlichen Schreibpfad auf dem paketierten Stand nachweisen. Die Sync-Integration übernimmt freigegebene Änderungen der gemeinsamen Vorgaben aus ihrer Quelldatei. Ein zusammengeführter effektiver Wert aus der lokalen Datei darf dadurch nicht im öffentlichen Repository landen. [DMS – Drop-in Settings Files](https://duxlabs.dev/docs/2.2/dms/managing)

### Git-Vertrag

1. Ein einziges öffentliches chezmoi-Repository auf GitHub ist die maßgebliche Quelle für portable Benutzer-Dotfiles und Desktop-Einstellungen. Die persönlichen Einstellungen des Projektinhabers sind die ausgelieferten Standardwerte. Für die Integration sind zwei öffentliche Repositories vorgesehen: `ACCOUNT/nlzOS` für Systeminstaller und Integration, `ACCOUNT/dotfiles` für den distributionsübergreifenden chezmoi-Quellstand auf `main`. Das Hauptprojekt referenziert nur URL und den für eine frische Installation geprüften Commit. Die in Abschnitt 10 gezeigte TOML-Datei ist ein Schemabeispiel. Operative Defaults, App-Dotfiles und benutzerspezifische Templates werden ausschließlich aus der zentralen Quelle ausgeliefert. Die lokal benötigten Checkouts und angewendeten Dateien sind Arbeitskopien.
2. Beim Erstlauf den geprüften öffentlichen Dotfile-Stand ohne Anmeldung abrufen und die Bootstrap-Regel aus Abschnitt 3 anwenden. Auf eingerichteten Geräten bleibt das öffentliche Dotfiles-Repository das Sync-Ziel. Der lokale Wiederanlauf einer Installerrevision darf einen weiterentwickelten Dotfile-Stand nicht zurücksetzen. Bei einem validierten GUI-Edit oder einer expliziten Übernahme portabler Änderungen aus einer Zieldatei den zentral verwalteten Quellstand aktualisieren. Für schreibende Geräte eine autorisierte Git-Identität und GitHub-Schreibberechtigung einrichten und `push_enabled` aktivieren. Git-Autor- und Committeradresse sind öffentliche Commit-Metadaten. Dafür eine zur Veröffentlichung bestimmte Adresse wie die GitHub-Noreply-Adresse verwenden. Weitere Geräte übernehmen freigegebene Änderungen ausschließlich nach manuellem `nlz sync pull`. Hardwarezustand, Clipboard, Browserprofile, entschlüsselte Inhalte und erzeugte Theme-Dateien bleiben lokal.
3. Lokale Änderungen sind auch offline möglich. `nlz sync push` veröffentlicht auf ausdrücklichen Aufruf. `nlz sync pull` prüft und integriert den Remote-Stand per Fast-forward und wendet ihn über chezmoi an. Anmeldung, Konfigurationsänderungen und Wiederverbindung starten keinen Push oder Pull. Bei Divergenz oder ungültigem Remote-Stand anhalten. Nach manueller Klärung den betreffenden Befehl erneut aufrufen. Git-Zugangsdaten bleiben bei OpenSSH oder Keyring.

### Sensible Werte in der öffentlichen Konfiguration

Pro Geheimnis genau einen Bezugsweg im Komponentenmanifest angeben. Bevorzugt speichert die Konfiguration eine Proton-Pass-Referenz mit neutralem Bezeichner. Ein dafür vorgesehener Prozess löst sie bei Bedarf über `pass-cli` auf. Persönliche E-Mail-Adressen, Passwörter und Tokens dürfen weder als Klartextwert noch als Teil eines Dateinamens, Referenznamens, Logs oder Commit-Kommentars veröffentlicht werden. Git-Zugang und Proton-Pass-Anmeldung werden lokal eingerichtet. Die Installation von pass-cli ist auch ohne vorhandene Vault-Sitzung verpflichtend. Der Benutzer meldet sich zur Nutzung seines Vaults separat an.

Für Anwendungen, die eine sensible Konfigurationsdatei benötigen, ist eine mit chezmoi/age verschlüsselte Quelldatei vorgesehen. Entschlüsselungsidentitäten werden geräteseitig außerhalb von Git bereitgestellt. Nur die verschlüsselte Quelle darf in den Git-Index gelangen. Lokal benötigten Klartext mit nutzerbeschränkten Rechten ablegen und beim Sync ausschließen. Ohne Vault-Anmeldung oder passenden Schlüssel bleibt die öffentliche Grundinstallation nutzbar. Nur die betroffene optionale Integration meldet fehlenden Zugriff und ist nach Bereitstellung erneut anwendbar. Projektinstaller und Systemupdates benötigen keinen Zugang zum persönlichen Vault.

## 11. Updates, Snapshots und Wiederherstellung

Der Wartungswrapper aktualisiert RPMs und optional Flatpaks. Für eine neue Projektrevision wird der veröffentlichte Update-Einzeiler mit `u` bewusst erneut aufgerufen. Das vorhandene lokale `bash i` setzt die in dieser Startdatei referenzierte Revision fort. Der Bootstrap meldet vor Änderungen die bisher installierte und die aufgerufene Projektrevision. Für Benutzer-Dotfiles wendet das Projekt den chezmoi-Quellstand an. Für geänderte Systemdateien gilt die separate Installer-Sicherungsregel aus Abschnitt 3.

Update, Erstinstallation und Profilinstallation verwenden dieselbe hostweite Sperre für schreibende Projekt-Paketaktionen. Bei freiem System, aber belegter nativer Paketmanagersperre Ursache und Wiederanlaufweg ausgeben. Nach einem erfolgreichen RPM-Update mit Flatpak-Teilfehler darf die Wiederholung die bereits erfolgreiche RPM-Transaktion nicht rückgängig machen. Zweiteilige Ergebnisse separat ausweisen.

- Stock openSUSE-Subvolumes, Zstandard für Root und Home, native Zypper/Snapper-Integration. Native Default-Retention des festgehaltenen Tumbleweed-Stands, laufende automatische Bereinigung. Home und Timeline nicht snapshotten. Root-Pakettransaktionen sollen ein natives pre/post-Paar erzeugen. Gibt es native Integration, verwendet der Wrapper diese und erzeugt kein eigenes zweites Paar. GUI für Anlegen und dateibezogene Wiederherstellung über vorhandene Snapper-/Polkit-Schnittstellen. Root-Rollback über das Bootmenü und Snapper mit anschließender Systemprüfung.
- `nlz update [--flatpak]` wird durch den Nutzer gestartet. Ausschluss einer parallelen Projektaktualisierung, Prüfung von Root- und Boot-Speicher, verfügbaren Btrfs-Ressourcen, Paketmanagerzustand und fehlenden Quellfreigaben. Vor Änderungen den nativen Resolver die Transaktion berechnen lassen. Bekannte Download-/Installationsgröße und vorhandene Daten-/Metadaten-Reserve prüfen. Als Projektsicherheitsreserve vor schreibendem Lauf mindestens 2 GiB nutzbarer Root-Restplatz über der geschätzten positiven Belegung vorsehen. Bei unbekannter Größenabschätzung Ursache melden und die Prüfung im Runbook mit nativen Tools durchführen. Keine automatischen Repository- oder Vendor-Wechsel. Dann `zypper dup` mit nativer Bestätigung, nach Erfolg optional Flatpak-Update. Neustartbedarf anhand nativer Zustandsabfrage und Kernelwechsel melden. Bei nicht sicher bestimmbarem Neustartbedarf diesen Status ausweisen.
- Update-Rückgaben: `0` vollständig erfolgreich, `2` Eingabefehler, `3` Preflight blockiert, `4` RPM-Transaktion fehlgeschlagen, `5` RPM erfolgreich und Flatpak fehlgeschlagen. Bei fehlgeschlagener RPM-Stufe Flatpak überspringen. Journal und Terminal geben Teilschritte und den Snapshot-Bezug an. Distributionstimer für Snapper-Aufräumen und TRIM belassen. Keine zeitgesteuerten Updateprüfungen oder -installationen. Wartung ansonsten manuell. Stock-Paketcache, Standardpfade für Docker/libvirt, Distributionsregeln für Kernelretention und Btrfs. SMART-/NVMe-Diagnostik manuell per CLI.
- Das Runbook dokumentiert die Snapshot-Auswahl im Menü des vorhandenen Bootloaders. Bei systemd-boot Snapshot-IDs aus `snapper -c root list` mit den durch `sdbootutil list-entries` erfassten Boot-Einträgen abgleichen. Einen bekannten Root-Snapshot aus dem Menü starten, den gestarteten Stand prüfen und mit der nativen Snapper-Integration per `snapper rollback` dauerhaft übernehmen. Nach dem nächsten regulären Neustart den aktiven Root-Stand erneut prüfen. Flatpaks, direkt installierte Dateien und andere Btrfs-Ausschlüsse nur im Rahmen tatsächlich festgestellter Einhängungen und Snapshots wiederherstellbar. Bei alten Root-Snapshots neben neuerem Home App-Kompatibilität prüfen. Keine garantierte Anwendungskonsistenz aktiver Workloads. Keine zusätzliche Recovery-Distribution.
- Manueller rsync-Sicherungs- und Wiederherstellungsablauf nur für persönliche Dateien und eigene Benutzerkonfiguration auf unverschlüsseltem externem Medium. Sicherungsquelle und Ziel vor Ausführung prüfen, keine automatische Zielbereinigung. Wiederherstellung zuerst in ein leeres Prüfzieldirectory und Vergleich per Prüfsumme. Physischer Schutz des Mediums. Restore nach manueller Neuinstallation. Systemzustand, Container-Volumes, VMs und Ausfall der Backup-Platte sind außerhalb des Sicherungsumfangs. Git-Konfigurationssync ersetzt kein Backup.

`dms system update` ist ein Prüfkandidat für die Ausführung hinter `nlz update`. Vor einer Übernahme auf dem Zielstand den bestehenden Vertrag für `zypper dup`, Snapper, optionales Flatpak-Update, Fehlerstatus und Wiederanlauf belegen. Bis dahin gilt der oben beschriebene Update-Ablauf. [DMS System updater](https://duxlabs.dev/docs/dms/cli-system-updater)

## 12. Entwicklungsplan für Codex und DevOps

Die Arbeitspakete sind in empfohlener Reihenfolge aufgeführt. Jedes Paket hat ein prüfbares Ergebnis. Die fachlichen Anforderungen stehen in den referenzierten Abschnitten. Abschnitt 13 enthält die verbindlichen Abnahmekriterien. Frühere Stichproben können einen Integrationsweg bestätigen. Die vollständige Abnahme eines Tests erfolgt auf der dort vorgesehenen Umgebung und mit seinem vollständigen Umfang.

### Reihenfolge und Abhängigkeiten

| Paket | Arbeitspaket | Baut auf | Zustand nach dem Schritt |
|---|---|---|---|
| AP-01 | Referenzumgebung und frühe Machbarkeit | Vorhandene Minimalinstallation | Reproduzierbare Test-VM und dokumentierte Integrationsbefunde |
| AP-02 | Installationskern und Paketmanifest | AP-01 | Sicherer Preflight, Basisupdate und nachweisbarer Paket-Istabgleich |
| AP-03 | Erste grafische Sitzung und Dotfile-Bootstrap | AP-02 | Anmeldung in Niri/DMS und nutzbares Kitty mit Zsh auf der Test-VM |
| AP-04 | Desktop-Bedienung mit Niri und DMS | AP-03 | Alltagstaugliche Shell mit Eingabe, Launcher, Panel und Zwischenablage |
| AP-05 | Allround-Anwendungen, Systemdienste und Portale | AP-04 | Nutzbare Allround-Basis mit Browsern, Office, Medien und Freigaben |
| AP-06 | Wallpaper und Live-Theming | AP-05 | Verifizierter Farbwechsel über die vorhandenen App-Anschlüsse |
| AP-07 | Convertible, Hardware und Energie | AP-05 | Nativer Gerätebetrieb auf dem Convertible dokumentiert |
| AP-08 | Konfiguration, manueller Sync und sensible Werte | AP-03 und AP-05 | Zwei Testumgebungen können portable Einstellungen gezielt austauschen |
| AP-09 | Nachinstallierbare Softwareprofile | AP-02, AP-04 und AP-05 | Development, Gaming und Virtualization sind unabhängig nachinstallierbar |
| AP-10 | Einzeiler, Projektupdates und Wiederherstellung | AP-02, AP-03, AP-06, AP-08 und AP-09 | Erstinstallation, Projektabgleich, Systemupdate und Rollback sind im Test nachvollziehbar |
| AP-11 | Gesamtabnahme und Übergabe | AP-01 bis AP-10 | Konsistenter Lieferstand mit Abnahmebericht und Betriebsanleitung |

AP-06 bis AP-09 können nach ihren jeweiligen Voraussetzungen getrennt bearbeitet werden. Ergibt AP-01 oder ein späterer Test eine technische Lücke, kennzeichnet Codex die betroffenen Tests und deren Folgearbeiten. Arbeiten mit erfüllten Voraussetzungen können weitergehen. Für Änderungen am Pflichtumfang entscheidet der Auftraggeber anhand des Befunds nach Abschnitt 14.

### AP-01 · Referenzumgebung und frühe Machbarkeit

**Bezug:** Abschnitte 1, 2, 14 und 16. DevOps stellt die isolierte Tumbleweed-Test-VM und, soweit verfügbar, das Convertible bereit. Codex hält Minimalstand, Paketquellen, eventuell vorhandene Konfiguration und Testprofile fest und legt die Repository-Grundstruktur an. Auf x86-64 zuerst die Bezugswege für Niri, DMS, den Greeter, Matugen, Firefox, Brave Origin und `pass-cli` prüfen. Paket-ID, Quelle und Version festhalten.

Eine provisorische Niri/DMS-Sitzung auf der Test-VM verwenden, um die vorgesehenen Upstream-Pfade früh zu prüfen. Priorität haben der Firefox-Live-Wechsel, der Freigabedialog, die native DMS-Bedienung und der Fensterumschalter. Zed im Development-Kontext sowie Fingerabdruck und Hibernate auf verfügbarer Zielhardware vorziehen, wenn die Voraussetzungen vorliegen. Pro Versuch die nötige Konfiguration und das beobachtete Ergebnis festhalten. Eine Probe darf mit manuell eingerichteten Paketen erfolgen und dient als Input für die eigentliche Implementierung.

**Ergebnis:** Wiederherstellbarer VM-Ausgangspunkt, Paketkandidaten mit Herkunft und erste Machbarkeitsbefunde. Für hardwareabhängige Proben die verfügbare Ausstattung oder den offenen Nachweis vermerken. Dieses Paket bereitet die späteren AT-Tests vor.

### AP-02 · Installationskern und Paketmanifest

**Bezug:** Abschnitte 2, 3, 11 und 18. Codex implementiert den lokalen Installer-Einstieg, TOML-Validierung, die nummerierte Bash-Bedienung, Preflight, Modulstatus, Exit-Codes und die Sperre gegen gleichzeitige Paketaktionen. Paketmanifest mit Quellenprüfung, Basis- und Profileinträgen auswerten. Installierte Pakete anhand des tatsächlichen Inventars prüfen. Pfade für Systemdateien und Benutzerdateien im Komponentenmanifest erfassen.

Das Basisupdate mit nativer Zypper-Bestätigung und den vorgesehenen Snapshot-Prüfungen anbinden. Erst auf einer isolierten VM mit kleinem Manifest ausführen. Leeren und abgelehnten Updateplan sowie einen erfolglosen Lauf prüfen. Die Paketverwaltung so anbinden, dass spätere Profil- und Projektupdates denselben Istabgleich nutzen können.

**Ergebnis:** Ein reproduzierbarer lokaler Lauf führt von einer geprüften Minimalinstallation zu einem verifizierten Paketstand. **Federführender Test:** AT-45.

Die paketbezogenen Teilfälle aus AT-02 und AT-53 können hier bereits vorgeprüft werden.

### AP-03 · Erste grafische Sitzung und Dotfile-Bootstrap

**Bezug:** Abschnitte 2 bis 4, 9, 10 und 16. Über die Module für System, Nutzerkonfiguration und Sitzung erstmals vom Installer in eine grafische Niri/DMS-Sitzung gelangen. DankGreeter, Passwortanmeldung, Kitty und die vorgesehenen Standards für Sprache, Tastatur und Startgestaltung einrichten. Niri- und DMS-Grundkonfiguration aus dem öffentlichen chezmoi-Quellstand beziehen. DMS-Zieldateien und lokale Drop-ins entsprechend ihrer Besitzregeln behandeln.

Bei vorhandenen Dotfiles den initialen Sicherungsfall und seinen Wiederanlauf prüfen. Beim zweiten regulären Lauf den installierten Zustand anhand der tatsächlichen Dateien und Dienste verifizieren. In Kitty Zsh mit Starship starten und den Login-Shell-Eintrag kontrollieren.

**Ergebnis:** Erster bedienbarer VM-Stand mit grafischer Anmeldung und Terminal. **Federführende Tests:** AT-02, AT-47 und AT-49.

### AP-04 · Desktop-Bedienung mit Niri und DMS

**Bezug:** Abschnitte 4 und 18. Vorgaben für Tiling, Fensterregeln, Maus- und Tastaturbedienung sowie Panel konfigurieren. Native Niri- und DMS-Bedienwege für Launcher, Fensterumschalter und Desktopfunktionen verwenden. Dateisuche über `dsearch`, DMS-Zwischenablage ohne Datenbankpersistenz sowie `dms screenshot` integrieren. Je Funktion die vorgesehene UI-Aktion oder Tastenkombination praktisch ausführen.

Beim Fensterumschalter Titelsuche, Vorschau und Fokusaktion gemeinsam prüfen. Einen offenen Teil der bestehenden Pflicht als konkreten Befund weitergeben. Bei mehreren Ausgaben kann die VM die grundsätzliche Workspace-Bedienung vorprüfen. Die Ergebnisse des physischen Dockwechsels folgen in AP-07.

**Ergebnis:** Die grafische Sitzung lässt sich über die vorgesehenen Tastatur- und Mauswege bedienen. **Federführende Tests:** AT-04, AT-07 bis AT-10.

### AP-05 · Allround-Anwendungen, Systemdienste und Portale

**Bezug:** Abschnitte 7 bis 9. Allround-Basis im Manifest vervollständigen. Firefox, Brave Origin, Office, Dateiverwaltung, Editoren, PDF, Medien, Archiv und die festgelegten Hilfsprogramme in der ausgelieferten Paketvariante prüfen. `pass-cli` als Zielbenutzer ohne Vault-Anmeldung verifizieren. Systemdienste und Portal-Zuordnung nach Spezifikation einrichten.

DMS für Netzwerk, VPN, Bluetooth und Audio verwenden. Native Paket- und Diensteinbindungen für Drucker, Scanner, KDE Connect, Dateifreigaben, Aufnahme und Codecs konfigurieren. Bildschirm- und Fensterfreigabe mit beiden Browsern zunächst funktional prüfen. Den Farbtest am geöffneten Screencast-Dialog übernimmt AP-06.

**Ergebnis:** Die installierte Standardausstattung ist funktional im Desktop erreichbar. **Federführende Tests:** AT-20, AT-21, AT-23, AT-24 und AT-52.

### AP-06 · Wallpaper und Live-Theming

**Bezug:** Abschnitte 6, 7, 16 und 18. Startbild, Wallpaper-Verzeichnis, DMS-/Matugen-Konfiguration und Theme-Registry einrichten. Nacheinander DMS, Niri und Kitty prüfen, anschließend Firefox und die themingpflichtigen Anwendungs- und Portalflächen. Pro Anwendung zuerst den dokumentierten DMS- oder Toolkit-Anschluss prüfen. Einen eigenen Adapter erst bei einem belegten Pflichtbedarf vorsehen. Für Zed kann die kontrollierte Testinstallation aus AP-01 dienen. AP-09 prüft später den tatsächlichen Bezug über das Profilmenü.

Bei der Abnahme Farbwechsel in derselben geöffneten Fensterinstanz nachweisen. Ausnahmen im Manifest zuordnen und Brave Origins optionalen Benutzer-Hook entsprechend Abschnitt 6 behandeln. Manuelle Anwendung und die dokumentierten nativen DMS-Auswahlwege prüfen.

**Ergebnis:** Theme-Registry mit Anschluss, Dateibesitz, Test und Ergebnis je Pflichtfläche. **Federführende Tests:** AT-11 bis AT-15, AT-22, AT-37 und AT-42.

### AP-07 · Convertible, Hardware und Energie

**Bezug:** Abschnitte 4, 5, 8, 9, 16 und 17. Die in AP-05 eingerichtete Basis auf verfügbare Zielhardware anwenden. Hardwareprofile und Overrides prüfen. Auf dem Convertible vorhandene Fähigkeiten für Touch, Tabletmodus, DDC/CI, Grafik und Deckelaktionen erfassen. Skalierung, Bildwiederholrate und XWayland auf den vorgesehenen Profilen prüfen. Niri und DMS übernehmen Docking, Fensterzuordnung und Ausgabewechsel nach ihrem nativen Verhalten. Den Ablauf mit abgezogenem und erneut angeschlossenem Monitor beobachten.

DMS-Energie- und Sperrfunktionen gemeinsam mit den zugrunde liegenden Systemdiensten prüfen. DankGreeter und Sperrbildschirm mit Passwort sowie auf geeigneter Hardware mit Fingerabdruck getrennt testen. Passwort-Fallback, Keyring und die vorgesehenen Rechte prüfen. Suspend und unterstützten Hibernate mit dem tatsächlich vorhandenen System- und Swap-Stand testen. Hardware- und Docking-Prüfungen dokumentieren den beobachteten Stand.

**Ergebnis:** Hardwarebericht für VM und Convertible mit einzelnen Befunden je verfügbarer Fähigkeit. **Federführende Tests:** AT-05, AT-06, AT-16 bis AT-19, AT-25, AT-26, AT-36, AT-39, AT-40, AT-43 und AT-56.

### AP-08 · Konfiguration, manueller Sync und sensible Werte

**Bezug:** Abschnitte 3 und 10. Zentrale Konfiguration validieren und anwenden. Mit zwei isolierten Benutzerumgebungen prüfen, welche DMS- und App-Dateien chezmoi verwaltet, welche DMS selbst schreibt und welche gerätelokal bleiben. `nlz sync status`, `nlz sync push` und `nlz sync pull` entlang des manuellen Git-Vertrags umsetzen. Die Übernahme einer GUI-Änderung anhand des tatsächlich geschriebenen Wertes prüfen.

Im isolierten Testremote eine portable Änderung veröffentlichen und auf das zweite Gerät übernehmen. Abweichende Historie, `90-local.json`, Vault mit und ohne Zugriff sowie verschlüsselte Quelldateien mit Testwerten prüfen.

**Ergebnis:** Reproduzierbarer Zweigeräteablauf für portable Einstellungen mit geprüften Dateigrenzen. **Federführende Tests:** AT-28, AT-29, AT-50 und AT-51.

### AP-09 · Nachinstallierbare Softwareprofile

**Bezug:** Abschnitte 3, 7 und 18. `nlz profiles` und den Launcher-Eintrag an den Paket-Istabgleich aus AP-02 anbinden. Das Menü mit `lib/ui.sh`, fzf und nummerierter Bash-Auswahl umsetzen. Auswahl, Abbruch, teilinstalliertes Profil und erneute Ausführung prüfen.

Development mit Zed und Docker, Gaming mit Steam/Proton und Virtualization mit KVM/QEMU, libvirt und virt-manager separat erproben. Die Tests für das jeweilige Profil aus Abschnitt 18 verwenden. Prüfen, wie ein neuer Eintrag im Manifest auf Basisgeräten und bei aktivierten Profilen ergänzt wird.

**Ergebnis:** Profile sind getrennt nutzbar, gemeinsam auswählbar und nach einer Unterbrechung fortsetzbar. **Federführende Tests:** AT-03, AT-32, AT-53 und AT-54.

### AP-10 · Einzeiler, Projektupdates und Wiederherstellung

**Bezug:** Abschnitte 3, 11 und 14. Die beiden Startdateien `i` und `u` sowie die Freigabeartefakte auf die bisher getesteten lokalen Installer-Einstiege setzen. Commit und Prüfsumme des Archivs und die gebundene Revision beim Wiederanlauf prüfen. Auf einem isolierten Teststand zunächst von einer Minimalinstallation starten. Anschließend auf einer eingerichteten Basis einen zweiten Projektstand mit neuem Manifest anwenden.

Den Betriebsablauf für `nlz update` mit Zypper, Snapper und optional Flatpak prüfen. Projektabgleich und Systemupdate in den vorgesehenen getrennten Aufrufen verifizieren. Auf der UEFI-Test-VM mit systemd-boot einen Snapshot aus dem Bootmenü starten und den dauerhaften Rollback sowie den externen rsync-Restore erproben. Wird ein weiteres Bootprofil getestet, dasselbe Wiederherstellungsziel mit dessen nativem Menü prüfen. Abschlussmeldungen, Neustartempfehlung und optionalen Start des Greeters in den Abläufen prüfen.

**Ergebnis:** Getestete Installations- und Wartungspfade für Erstlauf, Wiederanlauf, neue Projektversion, natives Rollback und Daten-Restore. **Federführende Tests:** AT-30, AT-31, AT-41, AT-44, AT-46, AT-48 und AT-55.

### AP-11 · Gesamtabnahme und Übergabe

**Bezug:** Abschnitte 1, 13, 14 und 16. Auf den vorgesehenen Referenzprofilen den freizugebenden Lieferstand frisch installieren. Ersten Login, vollständigen Allround-Ablauf, Sprache und Tastatur, Bootzeit, Offline-Login und Ressourcenverbrauch prüfen. Die Ergebnisse der vorigen Pakete auf Änderungen am finalen Lieferstand abgleichen und betroffene Tests wiederholen. Nicht gemessene Hardwarefähigkeiten und genehmigte Ausnahmen nach Abschnitt 13 dokumentieren.

DevOps führt Installationsinventar, Quellen, Geräteprofile und Messwerte zusammen. Codex liefert die zum Stand passenden Runbooks, Manifeste und Tests. Der Auftraggeber entscheidet über Pflichtabweichungen und die Freigabe.

**Ergebnis:** Ein identifizierbarer Stand mit ausgefülltem Abnahmebericht und den Liefergegenständen aus Abschnitt 14. **Federführende Tests:** AT-01, AT-27, AT-33 bis AT-35 und AT-38.

### Übergabe zwischen Codex-Iterationen

1. Die Voraussetzungen des nächsten Arbeitspakets mit dem tatsächlich vorhandenen Stand abgleichen. Den Auftrag in die kleinste zusammenhängende Änderung mit einem prüfbaren Ergebnis teilen. Beispiel für AP-02: Eingabevalidierung und Preflight, dann Paket-Istabgleich, dann bestätigtes Basisupdate.
2. Über den normalen Einstieg des aktuellen Arbeitspakets prüfen. Die zugehörige Konfiguration, das Manifest oder Runbook im selben Schritt nachführen. Eine Prüfung mit Ersatzdaten im Ergebnis als solche kennzeichnen.
3. Den Übergabestand mit Paket-ID, Git-Commit oder Arbeitsstand, Testumgebung, ausgeführten Befehlen, Testergebnissen, offenen Nachweisen und dem nächsten konkreten Schritt dokumentieren. Damit kann die nächste Codex-Iteration am realen Stand fortsetzen.
4. Bei einem technischen Fehler zuerst den reproduzierbaren Befund sichern und innerhalb der vereinbarten Anforderungen weiterarbeiten. Wenn die Lösung einen anderen Pflichtumfang voraussetzt, die betroffene Anforderung und Entscheidung festhalten. Für die Produktfreigabe gelten die Statusregeln aus Abschnitt 13.


### Startauftrag für die erste Codex-Iteration

> Bearbeite AP-01 aus dem nlzOS-Entwicklungsauftrag. Erfasse zuerst den vorhandenen Stand beider Repositories und der Tumbleweed-Testumgebung. Richte dann den reproduzierbaren VM-Ausgangspunkt ein und prüfe die Bezugswege sowie die für AP-01 vorgesehenen nativen Integrationen. Dokumentiere je Probe die eingesetzte Version, den Ablauf und das Ergebnis. Nutze diese Befunde als Ausgangspunkt für AP-02.

## 13. Manuelle Abnahmematrix

Sammeltests erhalten im ausgefüllten Protokoll je eigener Pflichtfläche und je Gerät separate Ergebniszeilen. Der Gesamtstatus ist bestanden, wenn sämtliche anwendbaren Pflichtzeilen bestanden sind. Einheiten, rohe Messwerte und Median mitliefern. Screenshots allein genügen für einen vorgeschriebenen Live-Wechsel nur zusammen mit dem Nachweis derselben geöffneten Instanz.

Eine Zeile pro Test und Profil mit Voraussetzungen, Tumbleweed-Stand, Versionen, konkreten Schritten, beobachtetem Ergebnis, Status, Beleg und Prüfer ausfüllen. Status sind **bestanden**, **fehlgeschlagen**, **nicht geprüft** und **nicht anwendbar**. Für **nicht anwendbar** die nachweislich fehlende Voraussetzung angeben. Anwendbare verpflichtende Fälle in der Erstfreigabe müssen bestanden sein. Bedingte Funktionen werden bei verfügbarer Fähigkeit einzeln geprüft. Optionaler Fehlschlag wird mit Befund dokumentiert. Die Akzeptanztests werden manuell ausgeführt. Eingebaute Validierung und einmalige DevOps-Prüfbefehle ersetzen den Abnahmebericht nicht.

| Test-ID | Prüfhandlung | Pass-Kriterium |
|---|---|---|
| AT-01 | Auf einer vorhandenen bootfähigen Minimalinstallation den Standardaufruf sowie getrennte Läufe mit gültiger und ungültiger TOML-Datei prüfen, ersten grafischen Login durchführen. | Gültiger Lauf vollständig und ohne Partitionsänderungen. Ungültiger Input stoppt vor Schreiben. Dunkler Erststart, vorgesehenes Wallpaper, englische Systemsprache, deutsche Tastatur ohne Dead Keys und übernommene Zeitzone, kein Wizard. |
| AT-02 | Nach einem erfolgreichen Modul Folgefehler auslösen, neu starten, Wiederholung ausführen und eine verwaltete Komponente nachträglich entfernen. | Abbruch an Fehlerstelle. Verifizierte Schritte werden sinnvoll übersprungen. Abweichende Komponente wird erkannt und ergänzt. Ein unterbrochener initialer Dotfile-Bootstrap erhält die ursprüngliche Sicherung. |
| AT-03 | Installationen und Dienste mit Manifest vergleichen. Nicht freigegebene Quelle oder Paketauflösungsfehler separat prüfen. | Quellen und installierte Versionen vollständig belegbar. Ungültige Quelle führt zu Diagnose. CUPS aktiv. Im jeweiligen Zusatzprofil Docker manuell und libvirt bei Bedarf. |
| AT-04 | Mindestens drei verschiedenartige Apps öffnen, Breiten/Regeln anwenden, Fenster horizontal scrollen und Größen ändern. Tastaturfokus, Klickfokus und Fokusänderung prüfen. | Native Regeln für Breite, Größe, Ziel-Workspace und Ausgang erfüllen das definierte Verhalten. Maus und Tastatur bieten die beschriebenen Aktionen. |
| AT-05 | Zwei Ausgänge und mehrere Workspaces verwenden. Fenster via Drag-and-drop umziehen, einen Workspace nativ umordnen und eine Ausgabe erneut anschließen. | Workspace-Bedienung nachgewiesen. Die native Zuordnung beim Wiederanschluss ist dokumentiert. |
| AT-06 | Drei-/Vierfinger-Gesten, Touch oder Maus, fraktionale Skalierung, verfügbare Refresh-Raten und einen X11-Client prüfen. | Erwartete Eingabeaktionen und unverdeckte Koordinaten. Profile gelten live. XWayland funktioniert für Testclient. VRR und HDR separat entsprechend Status ausweisen. |
| AT-07 | Abmelden und erneut anmelden. Beispiel-Apps mit eigener Sitzungswiederherstellung prüfen. | Native Wiederherstellung weiter verfügbar. Optionales systemweites Wiederöffnen und Platzieren wird separat beobachtet und beeinflusst Freigabe nicht. |
| AT-08 | Panel an jedem Ausgang und in allen vereinbarten Modi prüfen. Hardwaremodul ohne passendes Gerät testen. | Lokale Informationen pro Ausgang, GUI-konfigurierbare Modul- und Layoutzustände, kein permanenter Performancewert. Nicht vorhandene Funktion im Panel verborgen, in Einstellungen erkennbar. |
| AT-09 | App, Testdatei und expliziten lokalen Befehl im Launcher aufrufen. Fenster anhand Titel suchen und aus Vorschauliste fokussieren. | Alle Aufrufarten funktionieren per GUI und Tastatur. Suche indexiert Dateinamen und Pfade. Thumbnail und gewähltes Fenster passen zusammen. |
| AT-10 | Benachrichtigung, Verlauf, Lautstärke-OSD, Medienanzeige, Controls, Datum/Uhrzeit und Zwischenablage ausprobieren. Text und Bild ablegen, suchen und Sitzung schließen. | Bedienelemente und Verlauf reagieren. Bildvorschau und Textsuche liefern passenden Inhalt. Zwischenablageverlauf ist nach neuer Sitzung leer. |
| AT-11 | Wallpaper ansehen, abbrechen, bestätigen, Referenz-Ausgabe wechseln und animiertes Asset verwenden. Hell/Dunkel wechseln. | Erst Bestätigung verändert dauerhaften Zustand. Referenz ist maßgeblich. Frisch erzeugte Palette folgt Bild oder repräsentativem Frame und Modus. Kontrast und ANSI-Vertrag erfüllt. |
| AT-12 | DMS, Niri und Kitty mit laufender Sitzung zwischen zwei Testpaletten wechseln. | Vereinbarte sichtbare Rollen wechseln ohne Sitzungs-/App-Neustart. |
| AT-13 | Firefox mit der dokumentierten DMS-Integration und laufendem Fenster prüfen. Brave Origin separat öffnen und Web-Nutzung prüfen. Bei bereitgestelltem Hook dessen Wirkung separat erfassen. | Firefox übernimmt die Palette live im selben Fenster. Die Webseitenfarben bleiben erhalten. Brave Origin funktioniert unabhängig vom optionalen Hook. |
| AT-14 | Zed, ONLYOFFICE und die restliche App-/Toolkit-Matrix mit ihrem tatsächlichen Paketformat prüfen. | Funktionsprüfung je Pflicht-App bestanden. Live-Nachweis für jede Oberfläche im Geltungsbereich von Abschnitt 16. Für ONLYOFFICE genügt die Funktionsprüfung. Bei Zed gilt die Einstufung gemäß Abschnitt 1 und 6. |
| AT-15 | Eine unterstützte Palette manuell erneut in DMS auswählen und den regulären Adapterlauf beobachten. | Die Auswahl lässt sich regulär anwenden. Projektseitige automatische Fehlerbehandlung gehört nicht zur Abnahme. |
| AT-16 | Convertible inventarisieren, neu starten, Touch bedienen, Rotation und Tabletmodus mit Sensoren prüfen. Hardwarecache und Datei-Override prüfen. | Richtiges Profil und gleiche Identitäten. Touchkoordinaten stimmen auf unterstützten Ausrichtungen. Geänderte Fähigkeiten werden ereignisgetrieben sichtbar. |
| AT-17 | Grafikbeschleunigung und auf passender Hardware PRIME-Offload, Secure Boot, Monitor-Dock und DDC/CI testen. | Passender Renderer und Modus nachvollziehbar. Bei nicht verfügbarem Gerät eigener Teststatus. |
| AT-18 | Netz-/Akkuwechsel, manuelle Profilwahl, beide Leerlaufpfade und Akkuwarnschwellen messen. Medien- und Präsentationshemmung prüfen. | Profile, Zeitwerte und Warnungen gemäß Abschnitt 5. Keine projektseitige Zwangsaktion allein wegen Warnschwelle. |
| AT-19 | Deckel schließen und öffnen, mit und ohne aktive externe Ausgabe. Suspend und Hibernate auf unterstütztem Profil prüfen. | Nativen Deckel-, Sperr- und Suspend-Ablauf dokumentieren. Resume aus persistentem Swap und Secure-Boot-Zustand belegen. |
| AT-20 | WLAN, Ethernet, Umschaltung, manuelle IP/DNS, WireGuard, OpenVPN und SMB/NFS/SFTP mit Testzielen prüfen. | Bedienung und Datenpfad funktionieren, Ethernet erhält passende Präferenz. Keine vorkonfigurierten Tunnel. |
| AT-21 | USB-/Kabel- und Bluetooth-Audio, Rückfall, Mikrofon/Mute, Codec, Reglergrenzen und OSD prüfen. | Geeignetes Ausgabegerät gemäß Priorität. 0–100 % über Projektbedienung. Wiederverbindung und verfügbare Bluetooth-Optionen funktionieren. |
| AT-22 | Bildschirm und einzelnes Fenster in Firefox und Brave Origin teilen. Dialog abbrechen und erneut teilen. Palette bei geöffnetem Auswahldialog wechseln. FileChooser separat testen. | Richtige Auswahl, datenschutzgerechter Abbruch, sichtbarer Live-Farbwechsel des Auswahldialogs. Funktionsgerechtes Portal ohne doppelten Dialog. |
| AT-23 | Region und Anzeige aufnehmen, Codec, Format, Qualität variieren. Prüfsammlung für Codecs per GPU und Softwarepfad wiedergeben. | Dateien öffnbar und gewünschte Eigenschaften nachweisbar. Software-Fallback funktional. |
| AT-24 | Drucker und Scanner erkennen, Testseite und Scan erstellen, Geräte auswerfen, KDE Connect koppeln. Datenschutzindikatoren prüfen. | Je vorhandener kompatibler Peripherie ist die Funktion nachgewiesen. Zuverlässig meldende Kamera- und Sharing-Zustände erscheinen als Indikator. |
| AT-25 | DankGreeter und DMS-Sperre getrennt mit Passwort sowie, bei kompatiblem und eingerichtetem Sensor, mit Fingerabdruck prüfen. sudo, Polkit und Keyring separat prüfen. | Anmeldung und Sperre bieten Passwort und die native biometrische Funktion, soweit verfügbar. sudo und Polkit funktionieren nach nativer Richtlinie. Passwort entsperrt Keyring. Ein Fingerabdruck allein entsperrt den passwortgebundenen Keyring nicht. |
| AT-26 | Gesperrten Desktop mit weiterem Ausgang, Mediensteuerung und Benachrichtigung prüfen. Sicherheits- und Dienstzustand auflisten. | Kein Desktopinhalt oder Benachrichtigungen auf gesperrten Ausgaben. Unterstützte Mediensteuerung und Layout. Dienst-, Firewall-/MAC-, SSH-/LUKS- und Rechtezustand wie spezifiziert. |
| AT-27 | Manuelles Idle-Protokoll jeweils mit statischem und animiertem Wallpaper ausführen. | Statisch unter beiden Grenzwerten. Animation mit eigenem Messblatt. Vollständiges Geräte- und Dienstinventar liegt vor. |
| AT-28 | Gültige GUI-Änderung, externen gültigen und ungültigen Edit, manuellen Reload und Reset in einer Testsitzung ausführen. | Gültige Änderungen und Persistenz, ungültige Datei vollständig abgewiesen. Keine Sitzungsneuanmeldung für laufzeitfähige Werte. |
| AT-29 | Offline ändern, manuell pushen und auf dem zweiten Gerät manuell pullen. Zusätzlich nach Anmeldung und Wiederverbindung sowie bei divergierendem oder ungültigem Remote prüfen. | Nur ausdrückliche Aufrufe übertragen Daten. Gültiger Fast-forward wird angewendet. Fehler und Divergenz stoppen den betreffenden Aufruf. |
| AT-30 | Update-Speicher-/Statusprüfung, natives pre/post-Paar, Flatpak-Teilfehler und Snapshot-GUI isoliert prüfen. Bootloader und Snapshot-ID erfassen. Den Snapshot im Bootmenü auswählen, starten und dauerhaft übernehmen. Regulär neu starten. | Keine doppelten Snapshot-Paare. Ergebnis und Neustartbedarf sind korrekt. Der gewählte Snapshot startet. Nach dem nächsten regulären Neustart läuft der zurückgesetzte Root-Stand, die Teständerung in Home ist erhalten. |
| AT-31 | Benutzerdateien und Konfiguration mit rsync auf externes Medium sichern und in leeres Prüfzieldirectory zurückspielen. | Dateiinhalt und dokumentierte Metadaten stimmen. Runbook beschreibt Sicherungsgrenzen und Wiederherstellungsweg. |
| AT-32 | Standardeinstellungen, Profilanwahl, Standard-Apps und Funktionsstichprobe für jede Anwendung aus Abschnitt 7 prüfen. | Alle Anwendungen des jeweils gewählten Profils installiert und aufrufbar, mit passender Standardzuordnung. Apps und CLI-Lieferumfang entsprechen Manifest, einschließlich freigegebener Alternativen. |
| AT-33 | Quellzuordnung, Build-Inventar, Dateibesitz und laufende Projektservices kontrollieren. | Kein eigener periodischer Pollingdienst. Native Ausnahmen, jeweilige Schreibpfade und Rechte dokumentiert. Projekt-README und DevOps-Runbook stimmen mit dem getesteten Stand überein. |
| AT-34 | Frische Basis mit abweichender Sprache und Tastatur konfigurieren. Nach Neustart Konsole, Greeter, Niri, Sperre, Kitty, Firefox und Office prüfen. | Englische Meldungen und Menüs, QWERTZ und unmittelbar ausgegebene Akzentzeichen gemäß Abschnitt 16. Tastaturtest im geschützten Prüffeld ohne Verwendung echter Zugangsdaten. |
| AT-35 | Boot und Anmeldung auf Convertible und Referenz-VM nach dem Protokoll in Abschnitt 16 messen. Einen weiteren Start mit getrennter Netzwerkverbindung prüfen. | Beide Zeitgrenzen eingehalten. Offline ist die Sitzung lokal bedienbar. Einzelwerte, Median und langsamste Startabhängigkeiten liegen vor. |
| AT-36 | Vier Erkennungsfälle und den Fallback aus Abschnitt 16 manuell mit Geräteinventaren prüfen. Auf Convertible und VM tatsächlich starten. | Je Fall genau ein erwartetes Profil. Capabilities, ausgeblendete Bedienelemente, Gastintegration und Änderungen durch Hotplug sind nachvollziehbar. |
| AT-37 | Mit geöffneten Standardanwendungen zwei deutlich verschiedene Wallpaper im selben Farbmodus bestätigen. App-Oberflächen sowie TUI direkt vergleichen. | Jede betroffene Anwendung übernimmt die neue Palette im vorhandenen Fenster. Im Manifest ausgenommene Anwendungen erhalten einen entsprechenden Testvermerk. |
| AT-38 | Den Allround-Arbeitsablauf aus Abschnitt 16 mit dem Standardprofil ausführen. | Alle Arbeitsergebnisse sind verwendbar. Gleichzeitig geöffnete Anwendungen bleiben bedienbar und Eingaben und Dokumentänderungen erhalten. |
| AT-39 | Auf dem Convertible im Tabletmodus eine mehrseitige Prüf-PDF öffnen, per Finger lesen, scrollen, eine sichtbare Markierung oder Freihandnotiz anbringen, speichern und erneut öffnen. | Die richtige Seite ist erreichbar, die Annotation sitzt an der gewählten Stelle und bleibt nach erneutem Öffnen erhalten. Ein Stift ist für diesen Test keine Voraussetzung. |
| AT-40 | Auf dem Convertible einen externen Monitor an- und abdocken, erneut anschließen und denselben Ablauf bei geschlossenem Deckel beobachten. | Native Ausgabe-, Workspace-, Fenster- und Deckelreaktionen sind für den geprüften Stand dokumentiert. |
| AT-41 | Installationsabschluss mit erforderlichem Neustart und mit sofort startbarer Sitzung prüfen. Im zweiten Fall die Eingaben Ja, Nein und einen nichtinteraktiven Aufruf getrennt prüfen. | Englische Zusammenfassung nennt Ergebnis, zutreffende Hardwarehinweise und nächsten Schritt. Bei Neustartbedarf erscheint die Empfehlung und die Konsole bleibt bedienbar. Bei sofort startbarer Sitzung öffnet nur die ausdrückliche Bestätigung den grafischen Login. |
| AT-42 | Ein eigenes Bild in `~/Pictures/Wallpapers` ablegen, über die native DMS-Auswahl anwenden und anschließend das installierte Startbild erneut auswählen. | Bei nativ unterstütztem Startordner öffnet die Auswahl initial im persönlichen Ordner. Andernfalls ist dieser über den dokumentierten nativen Auswahlweg erreichbar. Beide Wechsel wenden die passende Palette an. Das persönliche Bild bleibt erhalten. |
| AT-43 | Unterschiedliche Wallpaper setzen und eine Ausgabe ab- und wieder anschließen. Anschließend in DMS manuell ein neues Wallpaper auswählen. | Native Reaktion von DMS auf Ausgabe- und Farbquellenwechsel ist dokumentiert. Die manuelle Auswahl startet den regulären Theme-Wechsel. |
| AT-44 | Auf der Minimalinstallation ohne lokalen Checkout oder vorinstalliertes Git die veröffentlichte README-Zeile als normaler Nutzer abtippen. Fehlgeschlagenen Bootstrap-Download, fehlerhafte Archivprüfsumme und Wiederanlauf separat prüfen. | Die veröffentlichte Zeile führt interaktiv zum normalen Installer. Ein fehlgeschlagener Download startet kein Skript. Ein fehlerhaftes Archiv löst keine Systemänderung aus. Nach Unterbrechung ist derselbe Projektstand wiederverwendbar. |
| AT-45 | Standardlauf mit leerem Updateplan, mit abgelehntem und mit bestätigtem Basisupdate ausführen. Nach erfolgreichem Basisupdate unterbrechen und erneut starten. | Kompakte englische Fortschrittsmeldungen und vollständige native Rückfragen sichtbar. Nur ein anstehender Plan erfordert Zustimmung. Bei Ablehnung keine Desktop-Installation, nach Erfolg Fortsetzung. Beim Wiederanlauf wird der tatsächliche Paketstand geprüft. |
| AT-46 | Während eines Archiv- und eines Paketdownloads das Netz trennen. Verbindung wiederherstellen, zunächst warten und dann Retry wählen. Quit separat prüfen. | Terminal bleibt offen. Erst Nutzereingabe setzt den Download fort. Quit beendet den Lauf geordnet mit Wiederanlaufhinweis. Eine ungültige Prüfsumme führt zum endgültigen Fehlerpfad. |
| AT-47 | Mit abweichender vorhandener .zshrc bootstrappen, Sicherung und ausgegebenen Pfad prüfen, den Erstlauf unterbrechen und wiederaufnehmen. Nach erfolgreichem Abschluss die Zieldatei ändern und erneut anwenden. | Die initiale Sicherung enthält das Original. Beim späteren Abgleich entspricht die Datei dem chezmoi-Quellstand, ohne zusätzliche Sicherung oder Nachfrage. Bei Fehler der initialen Sicherung bleibt das Original erhalten. |
| AT-48 | Im isolierten Test zwei veröffentlichte Projektstände A und B verwenden. A installieren, B veröffentlichen, reguläres Paketupdate ausführen, lokales Startskript A wiederholen und zuletzt den öffentlichen Update-Einzeiler für B aufrufen. | Paketupdate und lokaler Wiederanlauf belassen die Projektrevision bei A. Der öffentliche Aufruf installiert B und gleicht Benutzer-Dotfiles über chezmoi ohne erneute Bootstrap-Sicherung ab. |
| AT-49 | Vor der Basisinstallation die Login-Shell eines Testkontos erfassen. Nach Erstinstallation und Wiederholung Kitty über Super+Enter starten. Aktiven Shell-Prozess und Starship-Prompt prüfen. Zusätzlich an der Textkonsole und bei aktiviertem SSH-Server interaktiv anmelden. | Kitty startet Zsh mit Starship bereits im Basisprofil. Der Login-Shell-Eintrag entspricht in beiden Läufen dem Ausgangswert. Die interaktiven Anmeldungen verwenden die zuvor konfigurierte Shell. |
| AT-50 | Zwei isolierte Nutzerumgebungen gegen denselben Test-Quellstand einrichten. Einen Alias auf A ändern, committen, übertragen und auf B anwenden. Eine Testintegration jeweils mit verfügbarem und gesperrtem Vault sowie mit verfügbarem und fehlendem age-Schlüssel prüfen. | Alias und freigegebene Defaults stimmen überein. Ein späterer Bootstrap-Wiederanlauf bewahrt den synchronisierten Stand. Testgeheimnisse und private Test-E-Mail fehlen im Git-Inhalt, in Commit-Metadaten und im Journal. Ohne Zugriff bleibt die Basissitzung nutzbar. |
| AT-51 | Auf zwei Geräten denselben gemeinsamen Wert setzen. Auf Gerät A lokal überschreiben, den gemeinsamen Wert auf Gerät B ändern und synchronisieren. Auf A den lokalen Schlüssel entfernen. GUI-Edit jeweils mit und ohne lokalen Override prüfen und geänderte Datei protokollieren. | A behält zunächst seinen lokalen Wert und folgt nach Entfernen des Overrides dem neuen Projektwert. Erneutes chezmoi-Anwenden bewahrt die lokale Datei. Der öffentliche Git-Diff enthält ausschließlich gemeinsame Einstellungen. Der tatsächliche GUI-Schreibpfad ist je Fall belegt. |
| AT-52 | Basisinstallation ohne aktive Proton-Pass-Sitzung durchführen. Als Zielbenutzer `pass-cli --version` ausführen und mit dem Installationsinventar vergleichen. Auf einem isolierten Teststand einen fehlgeschlagenen CLI-Installationsschritt prüfen. | Die Basisinstallation liefert eine aufrufbare Proton Pass CLI ohne erforderliche Vault-Anmeldung. Eine fehlende oder unbrauchbare CLI verhindert den erfolgreichen Installationsabschluss. |
| AT-53 | Auf einem eingerichteten System eine neue Manifestrevision mit je einem zusätzlichen RPM in der Basis und in einem inaktiven Profil anwenden. Den Lauf wiederholen, das Basispaket manuell entfernen und erneut abgleichen. Schließlich den Titel aus der Liste streichen und nochmals abgleichen. | Der erste Lauf ergänzt nur das fehlende Basis-RPM. Der zweite meldet einen erfüllten Sollstand. Nach manueller Entfernung wird das gelistete Paket erneut installiert. Nach Streichen des Eintrags bleibt das installierte Paket erhalten. |
| AT-54 | Bootstrap und nlz-Kommandos auf der Minimalbasis ohne Compiler ausführen. Profilauswahl mit fzf, ohne fzf, bei deaktivierter Farbe und bei Ausgabeumleitung prüfen. Mehrere Einträge wählen, ohne Markierung Enter drücken, eine ungültige Nummer eingeben und die Auswahl mit Esc abbrechen. | Alle projektseitigen Aktionen laufen direkt als Skripte. Gemeinsame Menüs zeigen Optionen und Bestätigung verständlich an. Nur bestätigte Einträge werden angewendet. Leere Auswahl und Abbruch verändern keine Profile. Umgeleitete Ausgabe enthält keine Cursorsteuerung. |
| AT-55 | Update-Einzeiler auf einer unvollständigen Erstinstallation und danach auf einer eingerichteten Basis mit neuem Manifestpaket prüfen. Abgleich unterbrechen und mit derselben Datei u fortsetzen. | Unvollständige Erstinstallation verweist auf i. Auf eingerichteter Basis ergänzt u das fehlende Paket, aktualisiert Projektkomponenten und überspringt das Basisupdate. Der Wiederanlauf nutzt dieselbe Revision. |
| AT-56 | Auf dem ausgelieferten Stand native DMS-Bedienung für Bildschirmfoto (Region, Ausgabe, aktives Fenster), Helligkeit, Ausgabeprofile, Netzwerk, VPN, Audio und Bluetooth prüfen. Zusätzlich einen DMS-Popup während einer Bildschirmfreigabe auslösen. | Die vorhandenen Bedienwege und nötigen Systemkomponenten sind belegt. Die Screenshot-Dateien entsprechen der Auswahl. Das Verhalten der Popup-Ausblendung und geräteabhängiger Funktionen ist dokumentiert. |

## 14. Liefergegenstände und technische Freigabepunkte

Der Lieferstand benennt den Git-Commit des Projekts. Manifest, Bootstrap-Archiv, Abnahmebericht und Runbook müssen auf denselben Lieferstand verweisen. Abweichende Tumbleweed-Stände zwischen Installationslauf und späterem Update-Test explizit kennzeichnen.

Zum Abschluss im englischsprachigen Monorepository liefern:

1. Setup-Anleitung, TOML-Beispiel, Modulverträge und Exit-Codes für DevOps.
2. Paket-, Komponenten- und Theme-Manifeste mit tatsächlich geprüften Quellen, Paket-IDs, Konfigurationspfaden, Datei-Eigentümern, Signatur-/Hashprüfung und dokumentiertem Stand. Geliefertes Wallpaper mit Asset-Datei, Lizenz und SHA-256.
3. Architektur- und Schnittstellenbeschreibung einschließlich Paket- und Dienstreihenfolge, Login-/Lock-Pfad, System- und Nutzerrechten, Ereignisquellen, App-Plattformen und Fehlerbehandlung.
4. Bedien- und Betriebsanleitung für Desktop, Update, Repo-Pflege, Hardwareprofil, manuelle Entfernung, Wiederanlauf, Snapshot-Boot und dauerhaftes Rollback mit dem vorhandenen Bootloader sowie externen Daten-Restore.
5. Abnahmematrix und Geräteinventar mit konkreten Befunden, Paketstand und genehmigten app-spezifischen Ausnahmen. Für jede angeforderte, außerhalb der Referenzprofile liegende Hardwareklasse den Nachweisstatus angeben.

Zuerst auf dem Zielstand ermitteln: exakte Paket- und Repository-Auflösung, Live-Wechsel über die Firefox-DMS-Integration und Funktionsnachweis für Brave Origin, Live-Design des Freigabedialogs, DMS-Funktionsabdeckung, Theme-Verhalten von Zed und Funktionsumfang von ONLYOFFICE, Secure Boot/Hibernate, tatsächliche Fingerabdruckfähigkeit und Idle-Werte. Diese Ergebnisse müssen vor Produktfreigabe vorliegen. Ein OSD- oder Shell-Farbwechsel ist ein eigener Befund und kann keinen fehlenden Browser-, Portal- oder App-Nachweis ersetzen. Wenn ein Pflichtpunkt technisch scheitert, enthält der Änderungsantrag betroffene ID und Oberfläche, Version, Schritte, Ergebnis, vorgelegte Integration oder Ersatzregel und Auswirkung. Ohne Genehmigung gilt weiterhin die ursprüngliche Anforderung.

## 15. Nachvollziehbarkeit

AT-34 bis AT-47 führen die späteren Produktentscheidungen fort: Sprache/Startzeit/Profile/Live-Theming/Allround (34–38), Touch/Docking (39–40), Installationsabschluss (41), Wallpaper und Farbquelle (42–43), Bootstrap/Update/Retry/Dateikonflikt (44–47).

| Quelle | Umsetzung im Auftrag |
|---|---|
| README.md | Abschnitte 1–3, 12 und 14 |
| 01-desktop.md | Abschnitte 2 und 4, AT-04 bis AT-10 |
| 02-hardware.md | Abschnitt 5, AT-16 bis AT-19 und AT-27 |
| 03-appearance-apps.md | Abschnitte 4, 6 und 7, AT-11 bis AT-15 und AT-32 |
| 04-connectivity-security.md | Abschnitte 8 und 9, AT-20 bis AT-26 |
| 05-storage.md | Abschnitte 3 und 11, AT-30 und AT-31 |
| 06-configuration-installation.md | Abschnitte 2, 3 und 10, AT-01 bis AT-03, AT-28 und AT-29 |
| 07-acceptance.md | Abschnitte 12–14, AT-01 bis AT-47 |

| Beschluss | Normativer Abschnitt |
|---|---|
| D01 Live-Theming einschließlich App-Ersatzfreigabe | 1 und 6 |
| D02 Convertible-Referenzgerät | 1 und 5 |
| D03 Niri und DMS verbindlich | 1 und 2 |
| D04 Theme-Anwendung und manuelle Korrektur | 6 |
| D05 Paketquellen und Updates | 3 und 11 |
| D06 Natives Workspace- und Docking-Verhalten | 4 und 17 |
| D07 Geräte und Energie | 5 |
| D08 Lautstärkegrenzen | 8 |
| D09 Git-Synchronisation und MIT-Lizenz | 2 und 10 |
| D10 Storage und Wiederherstellung | 3 und 11 |
| D11 Netzwerk, Portale und Authentifizierung | 8 und 9 |
| D12 Erstausstattung | 4 |

### Offizielle Unterlagen zur technischen Prüfung

- Niri zu Workspaces, Überblick und Kompatibilität. [Workspaces](https://github.com/niri-wm/niri/wiki/Workspaces) · [Overview](https://github.com/niri-wm/niri/blob/main/docs/wiki/Overview.md) · [XWayland](https://github.com/niri-wm/niri/wiki/Xwayland)
- Niri zu ScreenCast und Portal-Abhängigkeiten. [Screencasting](https://github.com/niri-wm/niri/blob/main/docs/wiki/Screencasting.md) · [Important Software](https://github.com/niri-wm/niri/wiki/Important-Software)
- DMS zu unterstütztem Tumbleweed-Vertriebsweg und zum Greeter. [DMS – Installation](https://duxlabs.dev/docs/dms/installation/) · [DankGreeter](https://github.com/AvengeMedia/dank-greeter)
- Browser, Hooks und DMS-Systemintegration. [DMS Application Theming](https://duxlabs.dev/docs/2.2/dms/application-themes) · [Matugen Templates und Hooks](https://github.com/InioX/matugen/wiki/) · [Brave Origin für Linux](https://brave.com/origin/linux/) · [DMS Lock Screen Authentication](https://duxlabs.dev/docs/dms/lock-screen-authentication) · [DankGreeter Authentication](https://duxlabs.dev/docs/dms-greeter/authentication) · [DMS System Diagnostics](https://duxlabs.dev/docs/dms/cli-doctor)
- App-Dokumentation für visuelle Einstellungen. [Zed – Themes](https://zed.dev/docs/themes) · [ONLYOFFICE – View settings](https://helpcenter.onlyoffice.com/docs/userguides/document-editor/tools-and-settings/navigation)
- Distributionsunterlagen für Paketwartung und Rücksetzung. [openSUSE – Zypper](https://doc.opensuse.org/documentation/tumbleweed/zypper/) · [openSUSE – Updates and reverts](https://doc.opensuse.org/documentation/tumbleweed/updating_upgrading_reverting/)
- openSUSE zu bootfähigen Snapshot-Einträgen und deren Aktualisierung bei Rollback. [sdbootutil-Architektur](https://github.com/openSUSE/sdbootutil/blob/main/ARCHITECTURE.md) · [Snapper-Integration](https://github.com/openSUSE/sdbootutil/blob/main/10-sdbootutil.snapper)
- Btrfs zu zulässigen Swapfiles und Berechnung des Resume-Offsets. [BTRFS – Swapfile](https://btrfs.readthedocs.io/en/latest/Swapfile.html)


## 16. Zielabgleich und ergänzende Entwicklungsanforderungen

Bei der Startzeitmessung pro Lauf Start- und Endereignis, Entschlüsselungsdauer und Ergebnis separat festhalten. Die Grenze gilt für den Median der fünf vollständigen Messungen je Referenzprofil. Einen langsamen, aber korrekt erfassten Start in die Berechnung aufnehmen. Ein technischer Messfehler wird begründet protokolliert und der Lauf ersetzt.

Diese Fassung konkretisiert den Allround-Einsatz, die Geschwindigkeit und die vier Geräteprofile. Die Entscheidungen D01–D12 gelten weiter. Für die folgenden Eigenschaften sind die hier beschriebenen Sollwerte und Testverfahren verbindlich.

| Ziel | Befund zur Fassung 1.0 | Anforderung in Fassung 1.1 |
|---|---|---|
| Tumbleweed und scrollendes Tiling | Als Basis und Standardlayout festgelegt | AT-01 und AT-04 bis AT-06 bleiben maßgeblich. |
| Schlanker Softwarestack | Idle-Grenzen waren vorhanden. Zusätzliche Hintergrunddienste konnten ohne begründeten Bedarf hinzukommen. | Jede im Standardprofil aktive Unit im Dienstinventar einem Pflichtmerkmal, Hardwaremerkmal oder einer Distributionsabhängigkeit zuordnen. Bei der Abnahme auch aktivierte Timer, Sockets und Benutzer-Autostarts erfassen. Für projektseitige Dienste ohne Zuordnung Aktivierung entfernen und Funktionsprüfung wiederholen. |
| Desktop, Laptop, Convertible und VM | VM war ein möglicher Testort. Die Profilwahl unterschied nur drei Klassen. | Vier Profile und definierte Rückfallentscheidung. Convertible und VM mit Laufzeitbeleg, Desktop und Notebook zusätzlich mit reproduzierbaren Inventarfällen. |
| Schneller Boot | Optimierungsrichtung ohne messbaren Zielpunkt | Kaltstart und Anmeldung getrennt messen. Kriterien und Testlast siehe unten. |
| Live-Theming im Alltagsbetrieb | Mehrere Anwendungszeilen forderten lediglich eine Prüfung. | Nachweis für jede themingpflichtige Standardanwendung mit eigener sichtbarer Bedienoberfläche. |
| Englische Systemsprache und deutsche Tastatur ohne Dead Keys | Bisher wurden Sprache und Tastatur vom Basissystem übernommen. | Explizite Erstkonfiguration und zeichenbasierter Test vor und nach Anmeldung. |
| Allround-Einsatz | Anwendungen waren einzeln beschrieben. | Zusammenhängender Arbeitsablauf einschließlich Dokumentaustausch, Medien und Gerätezustandswechsel. |

### Sprache und Tastatur

Systemdefault ist `LANG=en_US.UTF-8`. Installer stellt die Locale bereit und entfernt widersprechende projektverwaltete Sprachvorgaben. Systemdienste, Sitzung und mitgelieferte grafische Anwendungen verwenden Englisch, einschließlich benötigter englischer Sprachressourcen. Zeitzone bleibt die des Zielgeräts. Grafische Eingabe verwendet das XKB-Layout `de` mit Variante `nodeadkeys` im Greeter, in Niri und bei gesperrter Sitzung. Die Linux-Textkonsole erhält die auf dem installierten Tumbleweed verfügbare äquivalente Belegung, bevorzugt `de-latin1-nodeadkeys`. DevOps prüft deren Existenz und protokolliert den tatsächlichen Namen. Bei passwortbasierter Entschlüsselung die Konsolenbelegung ins initramfs übernehmen und in einem Testsystem mit Testpassphrase prüfen. Abnahme mit physischer oder durchgereichter deutscher Tastatur. Z/Y, ä/ö/ü, ß und AltGr+Q müssen die erwarteten Zeichen erzeugen. Die Zirkumflex-Taste gefolgt von a muss sofort das Zirkumflexzeichen und anschließend ein separates a ergeben. Bei Wiederholung vollständige Projektdateien gemäß Sicherungsregel behandeln. Initial gesetzte native Nutzerpräferenzen gemäß Komponentenmanifest behandeln.

### Startzeit und Interaktivität

Referenz sind das vereinbarte Convertible sowie eine KVM/QEMU-VM mit 4 vCPU, 8 GiB RAM, Virtio-Blockgerät auf SSD und lokalem Display. Je Profil fünf vollständige Starts nach Herunterfahren. Einrichtungsarbeiten und Updates müssen abgeschlossen sein. Statisches Wallpaper, Standarddienste und gleiche Geräteausstattung verwenden. Messung per durchgehender Videoaufnahme oder mit synchronisierten Zeitmarken, ergänzend das systemd-Bootprotokoll für die Ursachenanalyse. Der **Median vom Start des Kernels durch den aktiven Bootloader bis zur ersten angenommenen Tasteneingabe im Greeter beträgt höchstens 20 Sekunden**. Firmware, Bootmenü-Wartezeit und eine interaktive Entschlüsselung getrennt ausweisen. Für das verschlüsselte Profil die Zeit der manuellen Passphraseingabe abziehen. Der **Median von der Bestätigung gültiger Zugangsdaten bis zur ersten im über Super+Enter geöffneten Terminal sichtbaren Eingabe beträgt höchstens 5 Sekunden**. Dazu direkt nach Anmeldebestätigung in kurzen regelmäßigen Abständen die Bedienbarkeit prüfen und die erste erfolgreiche Aktion werten. Pflichtdienste, Sperre und Geräteerkennung bleiben aktiviert. Überschreitung führt zur Analyse des kritischen Pfades und zur Wiederholungsmessung. Bereitschaft für eine lokale Anmeldung ist unabhängig von der Erreichbarkeit des Git-Remotes, eines Netzlaufwerks oder eines Update-Servers.

### Geräteerkennung und Profiltests

Priorität hat ein gültiger expliziter Profil-Override, danach gilt HW-01. Overrides können das gewünschte Profil setzen. Das Vorhandensein physischer Fähigkeiten wird getrennt geprüft. Testinventare im Repository enthalten synthetische, geräteunabhängig lesbare Erkennungsmerkmale und die erwarteten Ergebnisse.

| Eingang | Erwartete Einstufung | Zu prüfende Folge |
|---|---|---|
| Workstation ohne Deckel, mit externer USB-Stromversorgung oder UPS | Desktop | Kein Notebook-Deckelmenü. Externe Ausgänge werden normal erkannt. |
| Notebook mit integriertem Display und Deckel ohne Tabletmodus | Laptop | Netz-/Akkuprofile gemäß D07. Native Deckelaktion gemäß Abschnitt 17 beobachten. |
| Convertible mit Touchscreen und Convertible-Gehäusetyp oder Tabletmodus-Ereignis | Convertible | Touch, Lage, Tabletmodus und Fingerabdruck jeweils separat prüfen. Nichterkannter Fingerabdruckscanner darf Touch nicht beeinflussen. |
| Erkannter Hypervisor mit virtuellem Display und weitergereichtem USB-Gerät | VM | Passende Gastintegration bereitstellen. Bildschirmauflösung nach Größenänderung prüfen, sofern vom virtuellen Grafikgerät unterstützt. USB-Fähigkeit separat erkennen. |
| Unbekannter Gehäusetyp, ohne Deckel, Akku oder Virtualisierungsmerkmal | Desktop als Fallback | Warnung mit Auswahlgrund, bedienbare Grundsitzung, Datei-Override wirksam. |

Bootinventar gegen reale Ereignisse testen. Ein während ausgeschalteter Maschine entferntes Gerät darf nach dem nächsten Start keine veraltete Bedienaktion hinterlassen. Doppelte Hotplug-Ereignisse ergeben nur einen aktiven Eintrag. Fehler eines einzelnen Geräts lassen die übrigen erkannten Geräte bedienbar. Physische Treiber-, Sensor- und Resume-Freigaben gelten nur für die tatsächlich getesteten Geräte.

### Live-Theming und Allround-Abnahme

Für jede themingpflichtige grafische Standardanwendung im Anwendungsmanifest die tatsächlich sichtbaren Flächen benennen und deren Änderung belegen. Mindestens Hauptoberfläche und Bedienelemente prüfen, zusätzlich anwendungseigene Dialoge, sofern sie im Standardablauf vorkommen. TUI-Anwendungen dürfen die geprüfte Terminalpalette erben. CLI-Werkzeuge ohne eigene Farboberfläche erhalten den begründeten Status „über Terminal abgedeckt“. Dokumentinhalt, PDF-Seiten, Bilder, Video und Webseiten behalten ihre Inhaltsfarben. Für einen gültigen Nachweis zwei unterschiedliche Akzentpaletten im selben Hell-/Dunkelmodus verwenden. Geöffnete Dokumente, Auswahl und nicht gespeicherte Benutzereingaben müssen erhalten bleiben. Ein bloßer Wechsel zwischen Hell und Dunkel erfüllt dieses Kriterium nicht. Fehlt einer austauschbaren Anwendung die Fähigkeit, eine funktional gleichwertige Alternative mit bestandenem Live-Test im Manifest dokumentieren. Die Ausnahme für Spiele, Office und vergleichbare alternativlose Titel richtet sich nach Abschnitt 1. Ein ungeprüfter Kandidat erfüllt die Abnahme nicht.

Allround-Test mit einer frischen Nutzersitzung und lokalen Prüfdaten durchführen. In Firefox eine Referenzseite öffnen, in ONLYOFFICE ein Dokument bearbeiten und als PDF exportieren, das PDF in Okular kommentieren, in Dolphin und im Terminal dieselbe Datei finden, eine Kopie in einem Archiv ablegen und wieder entpacken. Währenddessen eine lokale Audiodatei wiedergeben, zwischen Arbeitsflächen wechseln, eine Bildschirmfreigabe starten und beenden und das Wallpaper bestätigen. Dokument sichern, schließen, erneut öffnen und den Inhalt vergleichen. Auf dem Convertible zusätzlich Touch und Netz-/Akkuwechsel im selben Ablauf prüfen. Für die VM statt des Akkuwechsels das Gastfenster skalieren. Abnahmebericht enthält die Resultate pro Handlung, Laufzeitfehler und den Ressourcenbefund aus dem separaten standardisierten Idle-Test.


## 17. Tablet-Nutzung und Docking

Im Tabletmodus sind Lesen, Scrollen und Annotieren die zentralen Arbeitsabläufe. Touch-Ziele sowie den Wechsel zwischen Scroll- und Annotationsmodus anhand einer mehrseitigen PDF prüfen. Die Markierung darf beim Scrollen nicht versehentlich ausgelöst werden.

Beim An- und Abdocken gilt das native Verhalten der eingesetzten Niri- und DMS-Version einschließlich Ausgabeerkennung, Workspace- und Fensterplatzierung sowie Anpassung des Wallpapers. Deckelereignisse, an Docking gekoppelte Sitzungsaktionen und Energiesparzustände folgen den nativen Komponenten einschließlich der Systemdienste, auf die diese zurückgreifen. nlzOS liefert hierfür keine eigene Zustandsmaschine, Fensterzuordnung oder Korrekturlogik. Der Abnahmebericht dokumentiert den beobachteten Ablauf auf dem Convertible.

Für Lastsituationen wurde keine Rangfolge zwischen Audio, Eingabelatenz, Workspace-Wechsel und Anwendungsstart festgelegt. Die bestehenden Boot-, Idle- und Allround-Kriterien bleiben der verbindliche Maßstab.

## 18. Installation, nachladbare Softwareprofile und native Farbgestaltung

Ein Softwareprofil gilt nach erfolgreicher Installation und Verifikation aller zugehörigen Komponenten als installiert. Nach einem Teilfehler weist das Menü das Profil als unvollständig aus. Bereits vorhandene Pakete werden beim Wiederanlauf verifiziert, fehlende Bestandteile ergänzt. Unabhängig installierte Profile behalten ihren Status.

Die Erstinstallation läuft nach einem Aufruf ohne Profilwahldialog bis zur fertigen Allround-Basis durch. Normale Autorisierung für privilegierte Änderungen bleibt möglich. Die Basis umfasst Browser, Office, Medien, Desktopwerkzeuge, Git für den Konfigurationssync und technische Grafikkompatibilität. Zed, Docker und grundlegende Entwicklungswerkzeuge gehören ins Profil Development. Spieleclients und zusätzliche Spielelaufzeiten gehören ins Profil Gaming. Die Gruppenzuordnung für Docker erfolgt erst bei Installation des Entwicklungsprofils. Gast-Erkennung und passende Gastintegration gehören zur Basis. Die VM-Hostwerkzeuge KVM/QEMU, libvirt und virt-manager werden über das Profil Virtualization ergänzt.

Der Launcher-Eintrag „Software Profiles“ und der Befehl `nlz profiles` öffnen jederzeit dasselbe Menü. Eine einfache Terminalansicht genügt. Sie zeigt verfügbare Profile, enthaltene Pakete, Installationsstatus und Fehler. Auswahl und Bestätigung rufen dieselben idempotenten Paketmodule wie der Installer auf. Das Menü bleibt nach Abbruch oder Neustart erneut aufrufbar. Wiederholte Auswahl prüft und ergänzt den tatsächlichen Paketstand. Persönliche Einstellungen und andere Profile bleiben erhalten. Für Zed gelten die vereinbarten Live-Tests bei installiertem Entwicklungsprofil.

DMS und Matugen bestimmen in ihrer stabilen ausgelieferten Version die Farbtöne und die Stärke der Flächentönung. Projektadapter übernehmen die vorhandenen semantischen Farbrollen. Die native DMS-Auswahl bestimmt die Darstellung der Vorschau. Keine eigens entwickelte Galerie, simulierte Terminalvorschau oder zusätzliche Farbmischung. Wenn die native Auswahl sofort anwendet, gilt die ausdrückliche Bildauswahl als Bestätigung. Bloßes Navigieren durch Bilder darf keine irreversible Änderung auslösen.

**Abnahme**: Eine frische Minimalinstallation mit dem Standardaufruf einrichten und bis zum ersten Login prüfen. Entwicklungs- und Gaming-Pakete sind nur nach entsprechender Profilwahl vorhanden. Den Launcher-Eintrag nach erneuter Anmeldung öffnen, ein Profil hinzufügen und denselben Vorgang wiederholen. Paketliste, Dienste und vorhandene Benutzerdateien vergleichen. In der nativen DMS-Auswahl zwei Wallpaper derselben Modusvariante anwenden und die von Matugen gelieferten Rollen mit den Farben der angebundenen Anwendungen vergleichen.


### Einfache Softwareprofile

Das Menü bietet drei unabhängig kombinierbare Einträge. Eine Auswahl installiert das jeweilige Paketbündel in einem Schritt. Das Menü zeigt den Inhalt vor der Bestätigung an.

| Profil | Inhalt und Verhalten | Abnahme |
|---|---|---|
| Development | Ein gemeinsames Profil für Zed, Docker und grundlegende Entwicklungswerkzeuge. Sprachspezifische SDKs bleiben manuell nachinstallierbar. | Zed öffnet das Testprojekt, der Docker-Daemon startet auf manuellen Aufruf. Eine erneute Profilwahl prüft die Installation ohne doppelte Einträge. |
| Gaming | Steam-Client und das von Steam verwaltete Valve Proton. Als schlanker Spiele-Launcher dient die vorhandene DMS-App-Suche. Für installierte Spiele werden benutzereigene XDG-Anwendungseinträge mit der Steam-App-ID verwendet. Steam übernimmt Installation, Anmeldung und Ausführung. Die Profilinstallation aktiviert keinen Steam-Autostart. | Ein installiertes kompatibles Windows-Spiel über seinen Namen im DMS-Launcher finden und bei zuvor beendetem Steam starten. Start über Proton und Rückkehr zum Desktop prüfen. Herkunft und Einrichtung des Spieleintrags dokumentieren. |
| Virtualization | KVM/QEMU, libvirt und virt-manager für den Betrieb eigener VMs. libvirt bei Bedarf aktivieren. | Auf einem Host mit geeigneter Hardwarevirtualisierung eine Test-VM über virt-manager starten und beenden. Separat eine frische Basisinstallation als Gast betreiben und die Gastintegration ohne installiertes Hostprofil prüfen. |

Steam-Konto und Spielauswahl liegen beim Nutzer. Eine aktuelle, von Steam angebotene stabile Proton-Version ist der Ausgangspunkt. Titelspezifische Kompatibilitätswahl bleibt in Steam. Der Spiele-Launcher übernimmt Farben und Bedienung des vorhandenen DMS-Launchers. Prüfgrundlage für die Kompatibilitätskomponente ist [Valve Proton](https://github.com/ValveSoftware/Proton).
