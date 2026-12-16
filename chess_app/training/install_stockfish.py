"""Explicit local install of pinned official Stockfish 18 binaries."""
import hashlib
import platform
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

BASE = "https://github.com/official-stockfish/Stockfish/releases/download/sf_18/"
ASSETS = {
    ("Windows", "x86_64"): ("windows-x86-64.zip", "40cc975817e7eee270b03f354810d20956df565420d320f6dd37d454dc81a139"),
    ("Linux", "x86_64"): ("ubuntu-x86-64.tar", "5c6f38b02a4da5f3ffe763f27da6c3e743eebefd92b50cb3661623b96696adff"),
    ("Darwin", "x86_64"): ("macos-x86-64.tar", "e7d7a2bca13915419d41ac6cb8cedb123dd2ba1c39a22c574df7a2aa3f526592"),
    ("Darwin", "arm64"): ("macos-m1-apple-silicon.tar", "4d77c4aa3ad9bd1ea8111f2ac5a4620fe7ebf998d6893bf828d49ccd579c8cb0"),
}


def asset():
    arch = platform.machine().lower().replace("amd64", "x86_64")
    return ASSETS.get((platform.system(), arch))


def local_path():
    info = asset()
    if not info:
        return None
    name = "stockfish-" + Path(info[0]).stem + (".exe" if platform.system() == "Windows" else "")
    return Path(__file__).resolve().parents[2] / ".tools/sf18/stockfish" / name


def install():
    target = local_path()
    if not target:
        raise SystemExit("Bitte Stockfish manuell installieren und STOCKFISH_PATH setzen.")
    if target.exists():
        print(f"Schon vorhanden – {target}")
        return
    archive, digest = asset()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        path = Path(temp) / archive
        with urllib.request.urlopen(BASE+"stockfish-"+archive, timeout=90) as src, path.open("wb") as file:
            shutil.copyfileobj(src, file)
        with path.open("rb") as file:
            if hashlib.file_digest(file,"sha256").hexdigest() != digest:
                raise ValueError("SHA-256 stimmt nicht überein")
        member = "stockfish/" + target.name
        if archive.endswith(".zip"):
            with zipfile.ZipFile(path) as z:
                binary = z.read(member)
        else:
            with tarfile.open(path) as tar:
                info = next(m for m in tar if m.isfile() and Path(m.name).name == target.name)
                binary = tar.extractfile(info).read()
        with target.open("xb") as file:
            file.write(binary)
        target.chmod(0o755)
    print(target)


if __name__ == "__main__":
    install()
