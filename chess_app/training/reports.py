"""Generate German reports from the same artifacts used by the app."""
from collections import Counter
from datetime import datetime
from statistics import mean

from .corpus import ROOT, read, save

METHODS = {"random":"Zufällig", "material":"Material", "book":"Nur Buch",
           "profile":"Stilregeln", "style":"Stil, Fehler und Buch", "hybrid":"Gradient Boosting, Fehler und Buch"}
LABELS = {"opening":"Eröffnung", "middle":"Mittelspiel", "end":"Endspiel",
          "white":"Weiß", "black":"Schwarz"}
PIECES = dict(p="Bauer", n="Springer", b="Läufer", r="Turm", q="Dame", k="König")
RISKS = dict(exposed="Ziel angegriffen und ungedeckt", king_open="Weniger Bauern am König",
             bad_trade="Riskanter Tausch", ignored="Lose Figur weiter gefährdet",
             allow_mate="Matt in eins zugelassen", miss_gain="Materialchance ausgelassen",
             miss_mate="Eigenes Matt in eins ausgelassen")


def pct(v):
    return f"{100*v:.1f} %".replace(".", ",")


def pairs(counter, labels=None):
    return ", ".join(f"{(labels or {}).get(k,k)} ({v})" for k,v in Counter(counter).most_common())


def write_reports(root=ROOT):
    reports = root / "reports"
    validation = read(reports / "validation.json")
    games = read(root / "processed/games.json")
    profile = read(root / "profile.json")
    version = profile["version"]
    evaluation = read(root / "models" / f"v{version}" / "evaluation.json")
    s, q = profile["style"], profile["quality"]
    c, elo = s["counts"], s["elo"]
    stamp = datetime.fromisoformat(profile["trained"])
    warnings = [g["source"] for g in games if g["date"]+"T"+g["time"] > stamp.isoformat()[:19]]
    out = ["# Datenprüfung für Momo", f"Training v{version} vom {stamp.date()}",
           f"Geprüft wurden {validation['total']} PGN-Einträge. Davon sind {len(games)} gültig. "
           f"Ausgeschlossen wurden {len(validation['excluded'])}.",
           f"{validation['colors'].get('white',0)} Partien mit Weiß und {validation['colors'].get('black',0)} "
           f"mit Schwarz ergeben {s['decisions']} eigene Entscheidungen. "
           f"{validation['positions']} Partien weichen von der Grundstellung ab.",
           "Der Import prüft die sieben PGN-Standardfelder, beide Elo-Angaben, Bedenkzeit, Zuordnung, "
           "Standardvariante, SetUp und FEN, SAN und legale Fortsetzungen sowie die Ergebnisangaben. "
           "Eine Aufgabe oder Zeitüberschreitung lässt sich am Brett allein nicht verifizieren. "
           "Für Duplikate zählen Ausgangsstellung und vollständige Hauptlinie.",
           f"Bei {len(validation['optional'])} Partien fehlen Endzeit oder Beendigungsgrund."]
    if warnings:
        out.append("**Zeitangabe prüfen** – Bei " + ", ".join(warnings) +
                   " liegt die Kombination aus Date und EndTime nach dem Trainingszeitpunkt in UTC. "
                   "Die Felder können unterschiedliche Tagesgrenzen verwenden. Die legalen Zugdaten "
                   "bleiben enthalten. Die Sortierung übernimmt die Angaben aus der Datei.")
    for item in validation["excluded"]:
        out.append(f"- {item['source']} – {item['reason']}")
    out += ["## SHA-256 der Quelldateien"] + [f"- {file} – {digest}" for file,digest in validation["files"].items()]
    (reports / "validierung.md").write_text("\n\n".join(out)+"\n", encoding="utf8")
    out = [f"# Momo · Analyse und Modell v{version}", "## Historische Partien",
           f"{s['games']} Partien vom {elo[0][0]} bis {elo[-1][0]} mit durchschnittlich "
           f"{s['avg_plies']} Halbzügen. Die Elo-Angaben stammen aus verschiedenen Zeitformaten. "
           f"Der gemeinsame Mittelwert von {s['avg_elo']} ist keine Elo-Schätzung für den Bot."]
    for side in ("white","black","results"):
        r = Counter(c.get(side,{}))
        out.append(f"**{LABELS.get(side,'Gesamt')}** – {r['W']} Siege, {r['D']} Remis und {r['L']} Niederlagen.")
    out.append("Partieenden nach Header – "+pairs(c["termination"])+".")
    for tc, n in Counter(c["time"]).most_common():
        values = [v for _,v,t in elo if t == tc]
        out.append(f"- {tc} Sekunden, {n} Partien, Elo von {values[0]} auf {values[-1]}, Mittel {mean(values):.0f}")
    out.extend(["## Eröffnungen und Gelegenheiten", "Weiß begann mit "+pairs(s["first"])+"."])
    for first, responses in list(s["replies"].items())[:4]:
        out.append(f"Auf 1. {first} folgte "+pairs(responses)+".")
    out.append("Häufigste Folgen über sechs Halbzüge – "+pairs(dict(list(s["lines"].items())[:3]))+".")
    out.append(f"In {c['castling']['eligible']} Partien war mindestens einmal eine Rochade legal. "
               f"Momo rochierte {s['castle_count']} Mal. Mittlere Zugnummer der Rochade – {s['castle_move'] or 'entfällt'}.")
    out.append("Die Eröffnung umfasst die ersten zehn Zugnummern. Bei höchstens 26 Punkten "
               "Nichtbauernmaterial beider Seiten zählt die Stellung bereits als Endspiel. "
               "Die restlichen Stellungen gehören zum Mittelspiel. Häufigkeiten hängen vom verfügbaren "
               "Material ab. Für Schlagzüge und Schachgebote steht die Zahl der Gelegenheiten dabei.")
    for stage in ("opening","middle","end"):
        a = Counter(c.get(stage,{}))
        n = a["moves"]
        if not n:
            continue
        out.extend(["## "+LABELS[stage], f"{n} Entscheidungen. Figuren – "+pairs(c[stage+"_pieces"],PIECES)+".",
            "Häufige Ziele – "+pairs(dict(Counter(c[stage+"_dest"]).most_common(5)))+".",
            f"{a['capture']} Schläge bei {a['capture_possible']} Gelegenheiten, {a['exchange']} Schläge "
            f"auf das letzte gegnerische Zielfeld. {a['check']} Schachgebote bei {a['check_possible']} Gelegenheiten. "
            f"{a['repeat']} erneute Züge derselben Figur, {a['develop']} Springer- oder Läuferzüge von der Grundreihe.",
            f"Im Mittel wurden nach dem Zug {a['center_control']/n:.2f} der vier Zentrumsfelder kontrolliert. "
            f"Am König standen {a['king_shield']/n:.2f} eigene Bauern auf Nachbarfeldern. "
            f"{a['attack']} Züge griffen mit der gezogenen Figur gegnerische Nichtbauern an.",
            f"In {a['threat']} Stellungen war mindestens eine eigene Figur angegriffen und ungedeckt. "
            f"In {a['resolved']} Fällen war danach keine mehr gefährdet. {a['offered']} Mal stand eine "
            "Nichtbauernfigur nach einem ruhigen Zug ungedeckt im Angriff. Das ist ein möglicher Hinweis "
            "auf ein Opfer oder Versehen. Die Absicht ist unbekannt.",
            f"{a['king']} Königszüge, {a['promotion']} Umwandlungen, {a['mate']} Mattzüge und {a['stalemate']} Pattzüge."])
    r = Counter(s["end_advantage"])
    out.append(f"Bei mindestens drei Punkten Vorsprung zu einer eigenen Endspielentscheidung gewann Momo "
               f"{r['W']} von {r.total()} Partien, spielte {r['D']} remis und verlor {r['L']}. "
               "Materialvorsprung allein garantiert keinen Gewinn.")
    out.append("## Entscheidungsqualität")
    if q["available"]:
        z = q["all"]
        out.append(f"{q['engine']}. Perspektive von Momo vor und nach jedem Zug. "
                   f"Mittlerer Verlust {z['cpl']} Centipawns über {z['scored']} vergleichbare Züge. "
                   f"{z['n']-z['scored']} Fälle mit Mattwerten sind separat erfasst. "
                   "Ungenauigkeiten beginnen bei 50, Fehler bei 100 und grobe Fehler bei 200 Centipawns. "
                   "Kurze Suchen können taktische Folgen übersehen.")
        for stage, a in {"all":z, **q["phases"]}.items():
            t = Counter(a["types"])
            out.append(f"**{LABELS.get(stage,'Gesamt')}** – Ø {a['cpl']} cp, {t['inaccuracy']} Ungenauigkeiten, "
                       f"{t['mistake']} Fehler, {t['blunder']} grobe Fehler. Die Suche fand nach "
                       f"{t['mate_missed']} Entscheidungen kein zuvor gesehenes eigenes Matt mehr "
                       f"und nach {t['mate_allowed']} erstmals ein gegnerisches Matt.")
        out.append(f"Bei {z['hang']} Fehlern schlägt die beste ermittelte Antwort eine ungedeckte Figur außer Bauern. "
                   f"In {z['ignored']} Fällen blieb bei einem Fehler eine bedrohte Figur ungedeckt. "
                   f"{z['lost_lead']} materielle Vorsprünge ab drei Punkten verschwanden spätestens nach der besten "
                   f"gefundenen Antwort. In {z['winning']} Stellungen mit mindestens +300 cp oder eigenem Matt "
                   f"traten {z['bad_winning']} Fehler ab 100 cp oder verlorene Mattchancen auf.")
    else:
        out.append(q["reason"])
    out.extend(["## Unabhängige Vorhersageprüfung", f"Chronologische Aufteilung in {evaluation['split']} Partien "
                f"mit {evaluation['decisions']} Entscheidungen für Training, Validierung und Test. "
                f"Im Training gab es {evaluation['candidates']} legale Kandidaten. Auswahl nach Log Loss der Validierung. "
                "Kleinere Werte für Rang und Log Loss sind besser. Gleichstände werden anteilig gezählt.",
                "| Verfahren oder Teilmenge | Züge | Top 1 | Top 3 | Top 5 | Rang | Log Loss |\n"
                "|---|---:|---:|---:|---:|---:|---:|"])
    rows = {METHODS[k]:v["all"] for k,v in evaluation["test"].items()}
    rows.update({LABELS[k]:v for k,v in profile["metrics"].items() if k != "all"})
    out[-1] += "".join(f"\n| {k} | {v['n']} | {pct(v['top1'])} | {pct(v['top3'])} | {pct(v['top5'])} | "
                       f"{v['rank']:.2f} | {v['loss']:.3f} |" for k,v in rows.items())
    out.append("Die Teilmengen beziehen sich auf das gewählte Verfahren **"+METHODS[profile["method"]]+"**.")
    for side, overlap in profile["agreement"]["opening_overlap"].items():
        out.append(f"Überschneidung der Verteilungen des ersten eigenen Zugs mit {LABELS[side]} – {pct(overlap)}.")
    out.append("## Risikomuster auf den Teststellungen")
    out.append("Vergleich der beobachteten Quote mit der erwarteten Wahrscheinlichkeit des Modells. "
               "Es zählen nur Stellungen, in denen beide Möglichkeiten legal waren. "
               "Die taktischen Merkmale sind Näherungen und nicht mit Stockfish-Verlusten gleichzusetzen.")
    for name, a in profile["agreement"]["errors"].items():
        out.append(f"- {RISKS[name]} – beobachtet {pct(a['actual'])}, Modell {pct(a['predicted'])}, "
                   f"{a['n']} Gelegenheiten")
    out.append("Die Stichprobe enthält nur wenige unabhängige Testpartien. Besonders seltene "
               "Eröffnungen, Mattchancen und Endspiele bleiben unsicher. Die Trefferquoten messen "
               "einzelne Entscheidungen in historischen Stellungen. Sie belegen keine persönliche "
               "Identität und keine gleich starke Spielweise über vollständige neue Partien.")
    (reports / "analyse.md").write_text("\n\n".join(out)+"\n", encoding="utf8")


if __name__ == "__main__":
    write_reports()
