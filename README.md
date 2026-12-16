# Rochade

Rochade ist eine deutschsprachige Schach-Webanwendung mit zwei lokalen Gegnern. Nova verwendet eine klassische Suche. Momo wählt seine Züge anhand eines trainierten Spielermodells. Flask liefert die Oberfläche aus. Alle Schachregeln laufen auf dem Server mit python-chess. SQLite speichert die Partien auf deinem Rechner. Nach der Einrichtung braucht das Spiel weder Internet noch einen API-Schlüssel.

## Schnellstart

Für eine neue Installation brauchst du Python ab 3.11 mit pip und venv. Getestet wurde mit Python 3.12 unter Windows. Führe die Befehle im Projektordner aus.

**Windows in PowerShell**

```powershell
.\start.bat
```

**macOS oder Linux**

```sh
sh start.sh
```

Die Skripte richten bei Bedarf die virtuelle Umgebung ein, installieren die festgelegten Paketversionen und starten Flask. Für den ersten Paketdownload ist Internet nötig. Öffne [http://127.0.0.1:5000](http://127.0.0.1:5000) und lasse das Terminal geöffnet. Mit Strg+C beendest du den Server im Startterminal.

Im eingerichteten Windows-Arbeitsordner liegt Python 3.12 projektlokal unter `.tools/python`. Die vorhandene `.venv` benutzt diesen Interpreter. Für den direkten Start ohne Installationsschritt genügt hier `.\.venv\Scripts\python.exe app.py`. Eine kopierte oder verschobene virtuelle Umgebung kann absolute Pfade enthalten. Richte auf einem anderen Rechner eine neue Umgebung ein.

## Manuelle Einrichtung

Prüfe mit `python --version` die Version. Auf manchen Systemen heißt der passende Befehl `python3` oder `py -3.12`.

```sh
python -m venv .venv
```

Aktivierung unter Windows in PowerShell

```powershell
.\.venv\Scripts\Activate.ps1
```

Aktivierung unter macOS oder Linux

```sh
source .venv/bin/activate
```

Danach auf allen Systemen

```sh
python -m pip install -r requirements.txt
python app.py
```

Der Server bindet ausschließlich an 127.0.0.1, der Debugger ist aus. Beim ersten Start entstehen das Verzeichnis `instance` und die Datenbank `instance/rochade.sqlite3`.

## Spielen

1. Wähle Nova mit einer der drei Spielstärken oder Momo mit seinem persönlichen Modell. Wähle Weiß, Zufällig oder Schwarz. Drücke **Partie starten**. Wenn du Schwarz spielst, zieht dein Gegner zuerst.
2. Tippe auf die Figur und dann auf das Ziel oder ziehe sie mit Maus oder Finger. Punkte markieren freie Ziele, Ringe Schlagzüge. Bei einer Umwandlung wählst du die gewünschte Figur. Für die Rochade ziehst du den König auf sein Zielfeld.
3. Der König leuchtet bei Schach rot auf. Die letzten beiden Zugfelder bleiben markiert. Neben den Profilen erscheinen geschlagene Figuren und der positive Materialsaldo in Bauerneinheiten. Der Doppelpfeil am Brett dreht die Ansicht. Das Lautsprechersymbol schaltet die Zuggeräusche um.
4. Über die Pfeile oder einen Eintrag im **Zugverlauf** siehst du vergangene Stellungen. Springe ans Ende zurück, um zu ziehen. Die internationale SAN verwendet K, Q, R, B und N für König, Dame, Turm, Läufer und Springer.
5. **Zurücknehmen** entfernt den letzten eigenen Zug mit der Antwort. **Neu starten** übernimmt die Einstellungen. **Neue Partie** öffnet die Auswahl erneut. Beim Ersetzen einer laufenden Partie geht deren Fortsetzung verloren. Exportiere sie vorher bei Bedarf über das Downloadsymbol.
6. **Remis reklamieren** erscheint bei einem berechtigten Anspruch durch dreifache Wiederholung oder die 50-Züge-Regel, auch wenn ein legaler nächster Zug den Anspruch begründen würde. Fünffache Wiederholung und die 75-Züge-Regel wirken automatisch. Schachmatt hat Vorrang. Patt, fehlendes Mattmaterial und Aufgabe beenden ebenfalls das Spiel.
7. Beendete Partien findest du unter **Partien**. Dort kannst du sie Zug für Zug ansehen und als PGN herunterladen. Laufende Partien werden beim Neuladen wiederhergestellt. Ein ausstehender Computerzug wird erneut angefordert.

## Momo

Wechsle bei einer laufenden Partie über **Neue Partie** zur Gegnerwahl. Unter **Momo → Profil & Einstellungen** findest du die Auswertung, das Trainingsdatum, den Modellstand und die Häufigkeit der Sprüche. Das Profil ist auch während einer Partie über **Profile** erreichbar. Der Avatar und alle Sprüche sind fiktiv. Die Auswahl Deaktiviert, Selten, Normal oder Häufig bleibt im Browser gespeichert. Du kannst die Texte in [dialogues.json](data/players/momo/dialogues.json) ändern und die Seite neu laden.

Das mitgelieferte Modell v1 ist bereits trainiert. Für das Spielen reichen die normalen Anforderungen. Die historischen Werte beziehen sich auf alle 179 Partien. 143 davon dienten dem Lernen, je 18 der Validierung und dem unabhängigen Test. Der historische Elo-Mittelwert beschreibt den Spieler über verschiedene Bedenkzeiten. Für die Spielstärke des Bots liegt keine Elo-Messung vor.

- [Validierungsbericht](data/players/momo/reports/validierung.md)
- [Stilanalyse, Stockfish-Auswertung und Modellvergleich](data/players/momo/reports/analyse.md)
- [Trainingsverfahren und technische Grenzen](docs/player_imitation.md)

### Weitere Partien hinzufügen

Für das Nachtrainieren in der aktivierten virtuellen Umgebung einmalig die zusätzlichen Pakete installieren. Unter Windows kannst du in den Befehlen auch direkt `.\.venv\Scripts\python.exe` anstelle von `python` verwenden.

```sh
python -m pip install -r requirements-training.txt
python -m chess_app.training.install_stockfish
python -m chess_app.training.train_player --player momo --add "weitere.pgn"
```

Die Datei muss UTF-8-kodiert sein und den ursprünglichen Kontonamen in White oder Black enthalten. Pro Partie werden ein Event-Header, die übrigen PGN-Standardfelder, beide Elo-Werte, Bedenkzeit und vollständige SAN mit Ergebnis erwartet. Mehrere Dateien können mit weiteren `--add`-Optionen ergänzt werden. Der Import kopiert neue Dateien unter ihrem SHA-256-Namen nach `data/players/momo/raw`. Die Originale bleiben erhalten. Bei einem Ausschluss enthält der Validierungsbericht Dateiname, Partie und Grund. Neue Daten werden nur durch diesen separaten Befehl für das Modell verwendet. Der Browser-Import dient dem privaten Archiv.

### Neu trainieren, fortsetzen und wiederherstellen

Führe in einem zweiten Terminal jeweils den passenden Befehl aus. Die Webanwendung kann währenddessen laufen.

```sh
python -m chess_app.training.train_player --player momo
python -m chess_app.training.train_player --player momo --nodes 8000 --threads 1
python -m chess_app.training.train_player --player momo --depth 10
python -m chess_app.training.train_player --player momo --no-stockfish
python -m chess_app.training.train_player --player momo --restore 1
```

Der erste Befehl verwendet 4.000 Knoten je Stellung und einen Thread. Nach einer Unterbrechung denselben Befehl mit demselben Budget wiederholen. Die Analyse meldet Fortschritt und geschätzte Restzeit. Bereits ausgewertete Stellungen werden aus SQLite gelesen. Der Cache unterscheidet Engine, Budget, Threads und FEN. Merkmale werden pro Partie als numerische NPZ-Datei zwischengespeichert. Maximal vier Threads sind zulässig. Eine gesetzte Tiefe hat Vorrang vor der Knotenzahl.

Das optionale Installationsmodul verwendet die [offizielle Stockfish-18-Veröffentlichung](https://github.com/official-stockfish/Stockfish/releases/tag/sf_18) mit festgelegten SHA-256-Prüfsummen für Windows x64, Linux x64 sowie macOS Intel und Apple Silicon. In diesem Workspace liegt Stockfish 18 bereits unter `.tools/sf18`. Bei einem anderen System oder blockiertem Download kannst du eine [offizielle Binärdatei](https://stockfishchess.org/download/) entpacken und den ausführbaren Pfad mit `--stockfish "Pfad/zur/Datei"` übergeben oder `STOCKFISH_PATH` setzen. Fehlt Stockfish, laufen Statistik und Modelltraining ohne Centipawn-Auswertung. Im Spiel startet kein externer Engine-Prozess.

Jeder abgeschlossene Trainingslauf legt unter `data/players/momo/models/vN` ein neues Modell samt Profil, Validierung und Messergebnissen ab. `profile.json` aktiviert die Version für neue Spiele. **Neue Partie** oder Neuladen aktualisiert die Auswahl. Bestehende Spiele behalten ihre Version. Der letzte Befehl oben aktiviert v1 wieder. Die Dateien in `reports` dokumentieren weiter den letzten Trainingslauf. Bei fehlendem Modell ist Momo gesperrt. Nova bleibt verfügbar.

Rohdaten und verarbeitete Stellungen liegen nur im lokalen Datenordner und sind in Git ausgeschlossen. Sichere sie getrennt, wenn du das Projekt umziehst. Für den Spielbetrieb brauchst du das aktive Profil, die JSON-Modelle und die Spruchdatei. Entferne keine Modellversion, solange Partien davon abhängen.

## Spielerprofile und PGN

Lege unter **Profile → Profil anlegen** den Namen aus dem PGN-Feld `White` oder `Black` an. Wähle anschließend das Profil, eine UTF-8-Datei mit der Endung `.pgn` und **PGN importieren**. Das Limit von 2 MiB gilt einschließlich der Formulardaten. Mehrere Partien pro Datei sind möglich.

```pgn
[Event "Verein"]
[White "Lea"]
[Black "Max"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 1-0

[White "Max"]
[Black "Lea"]
[SetUp "1"]
[FEN "7k/8/8/8/8/8/p7/7K b - - 0 42"]
[Result "0-1"]

42... a1=Q+ 0-1
```

Das Profil **Lea** erhält hier Beispiele als Weiß und Schwarz. Der Name muss je Partie genau einer Seite entsprechen. Groß- und Kleinschreibung werden beim Zuordnen ignoriert. Prüfe bei einem Umbenennen, ob die bisherigen Beispiele weiterhin zur gleichen Person gehören.

Der Importer prüft die Ausgangsstellung, Zugnummern, SAN, Varianten, Ergebnisangaben und die Zuordnung. Ein Fehler verwirft den gesamten Upload mit einer Meldung. Identische Ausgangsstellung, Spielerfarbe und UCI-Zugfolge gelten innerhalb eines Profils als Duplikat. Die erste gespeicherte Fassung bleibt bestehen. Kommentare, Varianten und Bewertungszeichen gelangen weder in die Trainingsdaten noch in den Export. Die Hauptlinie und die Kopfdaten bleiben erhalten.

Die Daten sind in drei Tabellen organisiert. `profiles` beschreibt Personen, `games` enthält Partien mit Ausgangs-FEN und vollständiger UCI-Folge und `examples` enthält pro Profilzug die Stellung davor, den Zug, die Zugnummer, Farbe und das Ergebnis. Beim Löschen eines Profils werden seine Importe und Beispiele mitgelöscht. Das lokale Spiel gegen Nova bleibt erhalten.

## Architektur und KI

| Pfad | Aufgabe |
| --- | --- |
| `app.py`, `config.py` | Lokaler Start, Datenbankpfad, Zeit- und Uploadlimit |
| `chess_app/__init__.py`, `database.py` | Flask-Anwendung, Sitzungen, SQLite-Schema |
| `chess_app/game_service.py` | Wiederaufbau, Regeln, SAN, Material und Ansicht |
| `chess_app/routes.py`, `profiles.py` | Spiel- und Profil-API, Export |
| `chess_app/pgn_importer.py` | PGN-Validierung und Trainingsbeispiele |
| `chess_app/engines/` | Engine-Schnittstelle, Suche und Stellungsbewertung |
| `templates/`, `static/` | HTML, CSS, JavaScript, lokale SVGs |
| `tests/` | Regeln, API, Engine, Import und optionaler Browsertest |
| `chess_app/training/`, `chess_app/momo.py` | Datenprüfung, Analyse, Training und Modellverwaltung |
| `data/players/momo/` | Rohdaten, abgeleitete Daten, Berichte, Sprüche und Modelle |
| `docs/player_imitation.md` | Verfahrensbeschreibung und Evaluation |

Nova verwendet Negamax mit Alpha-Beta-Suche, iterativer Vertiefung und Zugpriorisierung. Schlagzüge, Umwandlungen und Rochaden erhalten bei der Reihenfolge besonderes Gewicht. Bauern zählen 100, Springer 320, Läufer 330, Türme 500 und Damen 900 Punkte. Tabellen bewerten Felder, Entwicklung und Königssicherheit einschließlich des Bauernschutzes. Matt zählt mit Distanz zum Matt, erzwungenes Remis zählt null.

| Stärke | Maximale Tiefe in Halbzügen | Auswahl |
| --- | ---: | --- |
| Anfänger | 1 | Zufällig unter bis zu acht Zügen innerhalb von 90 Punkten zum besten Zug |
| Normal | 3 | Beste vollständig abgeschlossene Suchtiefe |
| Fortgeschritten | 5 | Gleiche Suche mit höherer Zieltiefe |

Die Suche prüft eine Frist von höchstens zwei Sekunden. Bei Ablauf spielt sie den besten Zug der letzten vollständigen Tiefe oder einen vorsortierten legalen Ersatzzug. Aufbereitung, HTTP und Animation kommen zur Suchzeit hinzu. Die Berechnung läuft in einer separaten Flask-Anfrage. Die Oberfläche blockiert weitere Züge währenddessen. Der Server prüft beim Schreiben erneut die aktive Partie-ID und Versionsnummer. Konkurrierende Änderungen erhalten HTTP 409.

### API im Überblick

Alle Pfade beginnen mit `/api`. Verwende dasselbe Sitzungscookie. Änderungen verwenden JSON, der Dateiimport verwendet ein Multipart-Formular. Fehler liefern ein JSON-Objekt mit dem Feld `error`.

| Methode und Pfad | Eingabe oder Rückgabe |
| --- | --- |
| GET `/current` | Aktive Partie oder Startvorschau |
| GET `/momo` | Verfügbarkeit, öffentliche Statistiken, Testmetriken und Dialoge |
| POST `/games` | `color` aus white, black, random und `level` aus easy, normal, hard, momo. Beim Ersetzen auch bisherige `id` und `version` |
| GET `/games` | Archiv der Sitzung |
| GET `/games/<id>` | Spielzustand, optional `?ply=0` für die Ausgangsstellung |
| GET `/games/<id>/legal` | Legale UCI-Züge mit Schlagkennzeichen |
| POST `/games/<id>/move` | `version` und `uci`, etwa `e2e4` oder `a7a8n` |
| POST `/games/<id>/ai`, `/undo`, `/claim`, `/resign` | Jeweils `version` am entsprechenden Partiepfad |
| GET `/games/<id>/pgn` | PGN-Download |
| GET oder POST `/profiles` | Auflisten oder mit `name` anlegen |
| PATCH oder DELETE `/profiles/<id>` | Mit `name` umbenennen oder löschen |
| POST `/profiles/<id>/import` | PGN im Formularfeld `file` |

## Tests

In der aktivierten Umgebung

```sh
python -m pytest -q
python -m compileall -q app.py config.py chess_app tests
python -m pip check
```

Die Tests verwenden temporäre Datenbanken. Für die vollständigen Trainingstests installiere `requirements-training.txt` und Stockfish wie oben beschrieben. Die Korpusprüfung benötigt die lokal erzeugten Daten im Ordner `processed`. Der optionale End-to-End-Test benötigt lokal installiertes Microsoft Edge und zusätzlich das Python-Paket Playwright. Es gehört nicht zu den Laufzeitabhängigkeiten.

```sh
python -m pip install playwright
python -m tests.browser_smoke
```

Der Browsertest startet eine eigene Flask-Instanz auf einem freien lokalen Port und prüft unter anderem Ziehen, Touch-Umwandlung, KI-Antwort, Neustart, Archiv und Profilimport.

## Häufige Probleme und Grenzen

- **PowerShell blockiert die Aktivierung** – Verwende `.\start.bat` oder rufe `.\.venv\Scripts\python.exe` direkt auf.
- **Modul fehlt** – Prüfe mit `python -c "import sys; print(sys.executable)"` die aktive Umgebung und installiere die Anforderungen dort erneut.
- **Port 5000 belegt** – Nutze die bereits laufende Ausgabe, falls es Rochade ist, oder beende den anderen Server in dessen Terminal.
- **Archiv leer** – Öffne die gleiche Adresse im gleichen Browserprofil. Das signierte Sitzungscookie ordnet Daten zu. Nach Löschen oder Ablauf des Cookies sind sie über die Oberfläche nicht mehr zugeordnet. Sichere wichtige Partien als PGN. Tabs im selben Profil teilen eine Partie. Für zwei unabhängige Spiele verwende zwei Browserprofile.
- **PGN abgelehnt** – Prüfe UTF-8, eindeutige Spielernamen, Standardschach, vollständige FEN, kanonische SAN einschließlich Schachzeichen und eine Abschlussmarke wie `1-0`, `0-1`, `1/2-1/2` oder `*`. Ein Stern kennzeichnet ein unbekanntes oder offenes Ergebnis. Importe sind schreibgeschützt. Ungewöhnliche PGN-Dialekte, maskierte Anführungszeichen in Headern und mehr als 16 Ebenen an Varianten werden nicht unterstützt.
- **Spielstärke** – Beide Gegner können Taktiken übersehen. Die Gegner reklamieren selbst kein optionales Remis. Es gibt keine Schachuhr oder Onlinekonten.
- **Lokale Daten** – Die SQLite-Datei enthält auch den Sitzungsschlüssel. Schütze sie und verwende den eingebauten Entwicklungsserver nur lokal. Der Rechner muss nicht im Netzwerk freigegeben werden.
- **Grenzen von Momo** – Nur wenige Partien stammen aus jedem Zeitformat. Mehr Daten können die Schätzung seltener Entscheidungen und die Trennung nach Zeitformat verbessern.

## Ressourcen

Die lokalen SVG-Figuren stammen von Colin M. L. Burnett und wurden mit [python-chess](https://python-chess.readthedocs.io/en/v1.11.2/svg.html) ausgegeben. Angaben und Lizenztext liegen in [static/pieces/README.txt](static/pieces/README.txt) und [static/pieces/GPL.txt](static/pieces/GPL.txt). Die weiteren Illustrationen und Bedienelemente liegen direkt im Projekt.
