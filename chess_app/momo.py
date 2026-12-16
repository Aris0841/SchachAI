from functools import lru_cache
from pathlib import Path

from . import Problem
from .engines import PlayerImitationEngine
from .training.corpus import ROOT, read
from .training.features import NAMES


class Momo:
    def __init__(self, root=None):
        self.root = Path(root or ROOT)
        self.info()  # Warm up the active model. Training runs only via the CLI.

    @lru_cache(maxsize=4)
    def engine(self, version):
        try:
            model = read(self.root / "models" / f"v{int(version)}" / "model.json")
            if model["version"] != version or model["names"] != NAMES or not model["trees"]:
                raise ValueError
            return PlayerImitationEngine(model)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise Problem("Momos Modell ist nicht verfügbar. Bitte Modellversion prüfen.", 503) from exc

    def info(self):
        try:
            profile = read(self.root / "profile.json")
            self.engine(profile["version"])
            info = dict(available=True, **profile)
        except (Problem, OSError, KeyError, ValueError):
            info = dict(available=False)
        try:
            info["dialogues"] = read(self.root / "dialogues.json")
        except (OSError, ValueError):
            info["dialogues"] = {}
        return info

    def active(self):
        data = self.info()
        if not data["available"]:
            raise Problem("Kein einsatzbereites Momo-Modell.", 503)
        return data["version"]
