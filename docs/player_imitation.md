# Von historischen Partien zur persönlichen Gegner-KI

## Stand und Ziel

Momo v1 ist ein trainierter Gegner. Der folgende Abschnitt beschreibt das implementierte Verfahren. Die anschließenden Abschnitte dienen als Leitfaden für weitere Profile und zukünftige Experimente. Alle Messwerte stehen im [Analysebericht](../data/players/momo/reports/analyse.md). Die [README](../README.md) beschreibt die Befehle zum Trainieren und Wiederherstellen.

## Umsetzung für Momo

1. `corpus.py` liest lokale PGNs aus `data/players/momo/raw` mit der vorhandenen strikten SAN-Prüfung. Bei diesem Korpus stimmten die Reihenfolge der Datei und die Sortierung nach Datum und Endzeit überein. Nach der Prüfung auf Dubletten werden die ältesten 143 Partien für das Training, die nächsten 18 zur Abstimmung und die jüngsten 18 zum Test verwendet. Die Kennungen stehen in `evaluation.json`. Nur eigene Züge bilden Zielwerte. Die allgemeinen historischen Statistiken in `style.json` beschreiben alle 179 Partien und sind keine Eingabe des Vorhersagemodells.
2. `style.py` aggregiert die ersten 20 Halbzüge der Trainingspartien nach Brett, Zugrecht, Rochade und möglichem En passant. Der Eintrag enthält Spielerfarbe, UCI-Häufigkeiten und vorangegangene gegnerische Züge. Für die Wahrscheinlichkeit zählen die Zughäufigkeiten der Stellung. Vier virtuelle Beobachtungen aus dem Grundmodell glätten die Verteilung. Ein allein beobachteter Zug erhält damit ein Fünftel Buchgewicht. Die Verteilung bleibt auch bei einer unbekannten Stellung vollständig definiert.
3. `features.py` erzeugt zu jeder Entscheidung eine Zeile pro legalem Kandidaten. Dazu zählen Figur, Felder, Umwandlung, Entwicklung, Schach, Material, Mobilität der gezogenen Figur, Königsschutz, gefährdete Figuren, unmittelbare Mattchancen und die Veränderung der lokalen Positionsbewertung. Merkmale für einen Kandidaten entstehen auf einer Brettkopie. Sie verwenden keinen späteren Zug der historischen Partie. Der Cache ist pro Partie und Spielerfarbe abgelegt. Bei Änderungen der Merkmalsdefinition muss die Cache-Version erhöht werden.
4. `learn.py` trainiert mit scikit-learn einen GradientBoostingClassifier mit 85 Bäumen bis Tiefe drei. Pro Stellung erhält der tatsächlich gespielte Zug Gewicht 0,5 und alle Alternativen zusammen ebenfalls 0,5. Erzwungene Züge zählen in der Evaluation mit, tragen aber nichts zum Lernen der Unterscheidung bei. Das baumbasierte Verfahren benötigt keine Standardisierung. Die Modellwerte werden innerhalb der legalen Zuggruppe per Softmax in Wahrscheinlichkeiten umgewandelt.
5. Für die Fehlermuster werden nur offene Entscheidungen gezählt, bei denen mindestens ein Kandidat das jeweilige Merkmal erfüllt und ein anderer es vermeidet. Die Gewichtung vergleicht die geglätteten logarithmischen Chancen der tatsächlichen Wahl mit einer gleichverteilten Wahl in denselben Stellungen. Die Merkmale umfassen ungedeckte Zielfelder, ignorierte Angriffe, riskante Tausche, verringerten Bauernschutz, ausgelassene Materialgewinne sowie zugelassene und übersehene Mattzüge in einem Halbzug. Ein riskanter Tausch wird anhand angreifender und deckender Figuren angenähert. Absichten sind daraus nicht erkennbar.
6. `policy.py` kombiniert die gelernten Kandidatenwerte mit dem Fehlerprofil und anschließend dem Buch. Temperatur und Gewicht der Fehlermerkmale wurden auf der Validierungsmenge nach Log Loss gewählt. Für v1 ergaben sich 1,0 und 0,05. Das stärkste Verfahren der Validierung wurde vor der Testauswertung festgelegt. Alle sechs Verfahren erhalten dieselben Teststellungen. Die Überschneidung der ersten Züge ist die Summe der Minima von beobachteter und prognostizierter Häufigkeitsverteilung. Bei Schwarz werden dabei die Antworten auf die im Test vorkommenden ersten Züge gemittelt.
7. Die numerischen Baumdaten, Buch und Profile stehen in einer versionierten JSON-Datei. Der Export wird mit der scikit-learn-Ausgabe abgeglichen. Der konstante Basiswert fällt beim Softmax weg. Flask lädt das aktive Modell ohne Trainingsbibliotheken. Die Auswahl erfolgt zufällig nach den berechneten Gewichten. In `config.py` steuern `MOMO_TEMPERATURE` (0,05 bis 5), `MOMO_SEED` und `MOMO_SECONDS` die zusätzliche Temperatur, reproduzierbare Auswahl und das Zeitbudget. Der Standardwert von einer Sekunde wird während der Merkmalsberechnung und Baumauswertung geprüft. Ein Zeitablauf löst einen gemeldeten, legalen Ersatzzug aus. Die normale Auswahl nutzt keine externe Engine.
8. `quality.py` wertet die Stellung vor und nach jedem eigenen Zug mit Stockfish separat aus. Zugverluste entsprechen dem positiven Anteil der Differenz aus Spielersicht. Mattwerte sind eine eigene Kategorie. Die Analyse verwendet isolierte Stellungen mit FEN und kann historische Wiederholungen nicht vollständig bewerten. Der kleine Suchaufwand führt zu Messrauschen. Die Stockfish-Messungen dienen der Diagnose. Für Zugwahl und Fehlermodell werden die im Spiel verfügbaren Merkmale benutzt. Der Dialog über einen groben Fehler setzt ein nachweisbar verpasstes eigenes oder vermeidbares gegnerisches Matt in eins voraus.

Die aktuelle Stichprobe umfasst nur knapp zwei Wochen. Weder eine zeitliche Gewichtung noch separate Modelle pro Bedenkzeit wurden auf diesem kleinen Korpus eingesetzt. Für neue Daten sollte die Auswertung je Format und Zeitraum wiederholt werden. Die unten beschriebene SQLite-Struktur gehört zum allgemeinen Profilimport im Browser. Momos Trainingsdaten sind davon getrennt und werden über die lokale Befehlszeile aktualisiert.

Ziel ist eine bedingte Verteilung über die nächsten legalen Züge einer bestimmten Person. Wenn der Spieler in einer Stellung meistens einen soliden Abtausch wählt, soll dessen Wahrscheinlichkeit hoch sein, auch wenn eine schärfere Fortsetzung etwas stärker wäre.

## 1. Leitfaden für weitere Profile und Datensätze

Verwende Partien, deren Verwendung mit dem Spieler geklärt ist. Halte die Dateien lokal. Lege für die betreffende Person ein Profil an. Prüfe bei verschiedenen Benutzernamen zunächst die Identität und vereinheitliche die Namen vor dem Import. Vermische gleichnamige Spieler nicht. Für zukünftige Datensätze empfiehlt sich eine Tabelle explizit geprüfter Aliasnamen.

Das SQLite-Schema trennt die Quellen und die Beispiele.

| Feld | Inhalt |
| --- | --- |
| `examples.player_id` | Referenz auf das Profil |
| `examples.game_id` | Referenz auf die vollständige Partie |
| `examples.fen` | Stellung direkt vor der Entscheidung |
| `examples.uci` | Tatsächlich gespielter Zug einschließlich Umwandlung |
| `examples.move_number` | Volle Zugnummer aus der Stellung, auch bei einer Start-FEN |
| `examples.color` | Spielerfarbe white oder black |
| `examples.result` | Ergebnis aus Sicht von Weiß oder Stern für unbekannt |
| `games.initial`, `games.moves` | Ausgangsstellung und Reihenfolge aller Halbzüge |
| `games.headers` | Kopfdaten etwa für Datum, Bedenkzeit und Wertungszahlen |

Der Import legt nur die Entscheidungen der zugeordneten Person an. Zum Rekonstruieren einer Partie die Ausgangs-FEN laden und alle Züge in Reihenfolge wiedergeben. Vor jedem Profilzug FEN, Farbe, volle Zugnummer und Legalität des Zielzugs prüfen. Eine FEN allein enthält keine Wiederholungshistorie. Für Wiederholungsmerkmale deshalb den rekonstruierten Zugstapel verwenden.

Vor dem Training Verteilungen nach Farbe, Zeitkontrolle, Jahr, Gegnerstärke und Länge prüfen. Blitz und klassische Partien können getrennte Profile oder ein Kontextmerkmal erfordern. Unbekannte Werte separat markieren. Offene Ergebnisse für ergebnisbezogene Statistiken auslassen. Sehr kurze Partien und mögliche Verbindungsabbrüche bei der Bewertung der Spielstärke gesondert betrachten.

## 2. Trainings-, Validierungs- und Testdaten trennen

1. Gruppiere identische Hauptlinien und bekannte Wiederveröffentlichungen eines Spiels vor der Aufteilung. Vergleiche dafür die normalisierte Startstellung und die gesamte Zugsequenz auch über Dateien und Profile hinweg.
2. Teile vollständige Partien auf, beispielsweise 70 % Training, 15 % Validierung und 15 % Test. Alle Beispielzeilen einer Partie bleiben zusammen. Bei zuverlässigen Datumsangaben können die jüngsten Partien als Testmenge dienen. Bei wenigen Partien verwende gruppierte Kreuzvalidierung und berichte die Streuung.
3. Speichere die Partie-IDs jeder Gruppe zusammen mit einer Korpusversion. Erzeuge Spiegelungen oder andere abgeleitete Beispiele erst innerhalb der Trainingsgruppe.
4. Erzeuge Häufigkeitstabellen, Eröffnungsprofile, Merkmalsnormalisierung und eine etwaige Stärkekalibrierung nur aus Trainingspartien. Wähle Modell, Temperatur und Mischgewichte mit dem Validierungssatz. Werte den zurückgehaltenen Testsatz erst nach Abschluss dieser Entscheidungen aus.

Ein zufälliges Aufteilen einzelner Positionen würde fast identische Nachbarstellungen in verschiedene Mengen bringen. Auch das tatsächliche Ergebnis, spätere Züge, nachträglich vergebene Eröffnungsnamen und Kommentare verraten Zukunftsinformationen. Solche Daten dienen ausschließlich der Auswertung. Für die Vorhersage sind nur vor dem Zug verfügbare Informationen zulässig.

## 3. Merkmale und Spielstil

Starte mit transparenten Statistiken und einem einfachen Vergleichsmodell. Erfasse pro Entscheidung die Alternativen, damit eine häufige Gelegenheit nicht mit einer Vorliebe verwechselt wird.

- **Eröffnung** – Zähle pro Farbe und Zugpräfix die Antworten. Ergänze einen Positionsschlüssel aus Figuren, Zugrecht, Rochaderechten und legaler En-passant-Möglichkeit, damit Zugumstellungen zusammenlaufen. Behalte die vollständige FEN für Regelprüfungen. Gehe bei dünn besetzten Präfixen auf allgemeinere Häufigkeiten zurück.
- **Brett und Kontext** – Kodiere Figurentyp und Farbe je Feld, Zugrecht, Materialdifferenz, Bauernstruktur, Entwicklung, Königsschutz, offene Linien und verfügbare Rochaden. Ergänze nur bekannte Zeitkontrollen und vor der Partie bekannte Wertungszahlen. Bei Spiegelung auf Spielerperspektive auch Zugkoordinaten, Rochaderechte und En passant konsistent abbilden.
- **Kandidaten** – Erzeuge die legalen Züge mit python-chess. Beschreibe je Kandidat Figur, Start und Ziel, Schlag, Schach, Umwandlung, Verteidigung bedrohter Figuren, Raumgewinn und Änderung der Königssicherheit. Berechne Merkmale der Folgestellung für jeden Kandidaten identisch.
- **Aggressivität und Verteidigung** – Miss den Anteil gewählter Schachgebote, Bauernvorstöße, Opfer, Abtäusche und Sicherungszüge jeweils unter Stellungen, in denen solche Optionen vorhanden waren. Definiere die Kriterien vor der Messung. Ein Schlag allein belegt keine aggressive Spielweise.
- **Figuren und Phasen** – Vergleiche die Zuganteile von Springern, Läufern und anderen Figuren mit ihrem Anteil unter legalen Kandidaten. Teile Eröffnung, Mittelspiel und Endspiel mit einer dokumentierten Regel aus Zugnummer und Restmaterial ein. Werte etwa Damenwechsel, Turmaktivität und Königszentralisierung je Phase aus.
- **Ungenauigkeiten und Stärke** – Vergleiche alle Kandidaten mit derselben festgelegten Referenzsuche aus Sicht des Spielers. Erfasse die Differenz zur besten Bewertung, getrennt nach Phase, Stellungskomplexität und Bedenkzeit. Mattbewertungen separat behandeln. Eine flache Suche ist ein unsicherer Maßstab. Prüfe auffällige Beispiele und kalibriere auf zurückgehaltenen Partien, bevor du Aussagen zur Stärke triffst.

## 4. Wahrscheinlichkeiten und Supervised Learning

Für einen ersten Versuch lässt sich die Häufigkeit eines legalen Zugs mit einer allgemeinen Zugverteilung glätten. Bei `n` Beobachtungen einer Stellung und `k` Beobachtungen des Zugs ergibt sich mit einem positiven Glättungsgewicht `a` die Wahrscheinlichkeit `(k + a * Basiswahrscheinlichkeit) / (n + a)`. Die Basisverteilung muss auf die legalen Züge der Stellung normiert sein. So bleiben auch ungewohnte Stellungen spielbar.

Als nächsten Schritt trainiere ein überwachtes Modell, das für jedes Paar aus Stellung und legalem Kandidaten einen Wert berechnet. Das Ziel ist der im Beispiel gespeicherte UCI-Zug. Beginne mit einem linearen Modell und nutze negative Log-Likelihood als Verlustfunktion. Gruppiere die Kandidaten derselben Entscheidung für den Softmax. Ein neuronales Modell ist erst sinnvoll, wenn Datenmenge und Vergleichsmessungen dies rechtfertigen.

Bei einem festen Ausgabevokabular müssen auch Unterverwandlungen unterscheidbar sein. Setze die Werte aller illegalen Züge vor dem Softmax auf minus unendlich. Prüfe in Training und Anwendung, dass der Zielzug beziehungsweise der gewählte Zug in der aktuellen legalen Menge liegt. Wenn nur ein Zug legal ist, hat er Wahrscheinlichkeit eins.

Mische bei ausreichenden Beobachtungen die Eröffnungsstatistik und die Modellausgabe. Gib dem Buch mit wachsender Stichprobe mehr Gewicht. Kalibriere eine Temperatur über die Validierungsdaten. Kleine Werte konzentrieren die Verteilung, größere Werte erhöhen die Vielfalt. Ziehe einen Zug aus der normierten Verteilung. Ein fester Zufallsstartwert macht Testläufe reproduzierbar.

## 5. Integration

Die gemeinsame Methode ist `BaseEngine.choose_move(board, config) -> chess.Move`. Nova verwendet `MinimaxEngine`. Momo verwendet `PlayerImitationEngine` mit derselben Schnittstelle und der erweiterten Methode `decide`, die auch Ereignisse für die Oberfläche liefert. Für Tests kann die Flask-Konfiguration `ENGINE` bei Nova eine andere Instanz liefern.

Für die spätere Auswahl pro Partie werden Engine-Typ, Profil-ID und Modellversion dauerhaft zur Partie gespeichert. Der Server prüft die Zugehörigkeit zur Sitzung und lädt ausschließlich lokal erzeugte, geprüfte Modellartefakte mit passender Merkmalsversion. Das Modell darf keinen veränderlichen Spielzustand zwischen Partien teilen.

Die Engine erzeugt die legalen Kandidaten für die erhaltene Brettkopie, berechnet die Merkmale und Wahrscheinlichkeiten und gibt ein einzelnes `chess.Move` zurück. Die Spielroute prüft die Legalität und die Partieversion erneut. Bei fehlendem Modell, inkompatiblen Merkmalen, ungültigen Wahrscheinlichkeiten oder Zeitüberschreitung muss die Anwendung dies sichtbar melden. Eine Partie gegen die Standard-KI darf nur als solche angeboten werden.

## 6. Bewertung

Vergleiche das Profil mit einer gleichverteilten legalen Auswahl, einer allgemeinen Häufigkeitstabelle und der bestehenden Minimax-KI auf identischen Teststellungen.

| Messung | Fragestellung |
| --- | --- |
| Top-1- und Top-3-Trefferrate | Wie oft liegt der menschliche Zug unter den wahrscheinlichsten Kandidaten? |
| Mittlerer negativer Logarithmus der Wahrscheinlichkeit | Wie viel Wahrscheinlichkeit erhält die echte Entscheidung? |
| Kalibrierung | Treten mit 30 % vorhergesagte Ereignisse ungefähr in 30 % der Fälle ein? |
| Jensen-Shannon-Divergenz | Wie ähnlich sind Eröffnungswahl, Figurenpräferenzen und Zugtypen je Phase? |
| Bewertungsverlust und Fehlerraten | Stimmen typische Ungenauigkeiten und Spielstärke überein? |
| Spielserien und verblindete Beurteilung | Erkennen vertraute Spieler den Stil auch über mehrere Züge hinweg? |

Berichte die Werte getrennt nach Farbe, Phase, bekannten und unbekannten Eröffnungen sowie mit und ohne erzwungene Züge. Berechne Unsicherheitsintervalle durch erneutes Ziehen ganzer Partien. Eine ähnliche Gewinnquote allein reicht für die Bewertung der persönlichen Spielweise nicht aus.
