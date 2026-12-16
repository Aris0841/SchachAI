"""Offline trainer for Momo. Version bundles are immutable after publication."""
import argparse
import hashlib
from datetime import datetime, timezone
from pathlib import Path

from .corpus import ROOT, read, save, split, validate_files
from .features import extract
from .quality import analyze
from .style import prepare


def add_source(path, root=ROOT):
    data = path.read_bytes()
    data.decode("utf-8-sig")
    if path.suffix.lower() != ".pgn":
        raise ValueError("PGN-Datei erforderlich")
    digest = hashlib.sha256(data).hexdigest()
    raw = root / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    if any(hashlib.sha256(p.read_bytes()).hexdigest() == digest for p in raw.glob("*.pgn")):
        print("Datei bereits vorhanden.")
        return
    with (raw / (digest + ".pgn")).open("xb") as file:
        file.write(data)


def activate(root, version):
    folder = root / "models" / f"v{version}"
    profile = read(folder / "profile.json")
    if read(folder / "model.json")["version"] != profile["version"]:
        raise ValueError("Modell und Profil passen nicht zusammen.")
    save(root / "profile.json", profile)
    print(f"Momo v{version} aktiviert.")


def publish(root, style, quality, model, evaluation):
    base = root / "models"
    version = max([int(p.name[1:]) for p in base.glob("v*") if p.name[1:].isdigit()] + [0]) + 1
    folder = base / f"v{version}"
    folder.mkdir(parents=True)
    model["version"] = version
    method = evaluation["method"]
    profile = dict(name="Momo", version=version, trained=datetime.now(timezone.utc).isoformat(),
                   style=style, quality=quality, method=method, split=evaluation["split"],
                   decisions=evaluation["decisions"], metrics=evaluation["test"][method],
                   agreement=evaluation["agreement"])
    save(folder / "model.json", model)
    save(folder / "evaluation.json", evaluation)
    save(folder / "profile.json", profile)
    save(folder / "validation.json", read(root / "reports/validation.json"))
    save(root / "reports/evaluation.json", evaluation)
    activate(root, version)
    return version


def main():
    parser = argparse.ArgumentParser(description="Momo offline trainieren")
    parser.add_argument("--player", choices=["momo"], required=True)
    parser.add_argument("--add", type=Path, action="append", default=[])
    parser.add_argument("--restore", type=int)
    parser.add_argument("--stockfish")
    parser.add_argument("--no-stockfish", action="store_true")
    parser.add_argument("--nodes", type=int, default=4000)
    parser.add_argument("--depth", type=int)
    parser.add_argument("--threads", type=int, default=1)
    args = parser.parse_args()
    if args.restore is not None:
        return activate(ROOT, args.restore)
    if args.nodes <= 0 or (args.depth is not None and args.depth <= 0) or not 1 <= args.threads <= 4:
        parser.error("Budget muss positiv sein, Threads zwischen 1 und 4.")
    for path in args.add:
        add_source(path, ROOT)
    games = validate_files(ROOT)
    parts = split(games)
    style, opening = prepare(games, ROOT)
    quality = (dict(available=False, reason="Analyse deaktiviert") if args.no_stockfish else
               analyze(games, ROOT, args.stockfish, args.nodes, args.threads, args.depth))
    if not quality["available"]:
        print(quality["reason"])
    groups = extract(games, ROOT)
    from .learn import train
    model, evaluation = train(groups, parts, opening)
    publish(ROOT, style, quality, model, evaluation)
    from .reports import write_reports
    write_reports(ROOT)


if __name__ == "__main__":
    main()
