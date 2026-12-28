"""Entry point of the .pyz patch. Build the translated movies from the player's ISO."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha1").hexdigest()


def apply(src, dst, exe, tmp):
    with zipfile.ZipFile(sys.argv[0]) as bundle:
        ids = json.loads(bundle.read("hashes.json"))
        if digest(src) != ids["base"]:
            sys.exit(f"Wrong disc image. Expected SHA-1 {ids['base']}.")
        bundle.extractall(tmp)
    sys.path.insert(0, str(tmp / "tools"))
    try:
        import iso9660
        import movies
    except ModuleNotFoundError as e:
        sys.exit(f"{e}. Run python -m pip install numpy pillow opencv-python-headless")
    movies.ROM = src
    image = tmp / "patched.iso"
    print("Patching the game...", flush=True)
    subprocess.run([exe, "-d", "-B", str(src.stat().st_size), "-s", src, tmp / "game.xdelta", image], check=True)
    if digest(image) != ids["game"]:
        sys.exit("The xdelta result failed verification.")
    variations = []
    with image.open("r+b") as disc:
        files = {p: (lba, size) for p, lba, size, _ in iso9660.listing(disc)}
        for name in movies.NAMES:
            print(f"Drawing English captions for movie {name}...", flush=True)
            lba, size = files[movies.ON_DISC.format(name)]
            data = movies.build(name)
            if len(data) != size:
                sys.exit(f"Movie {name} changed size.")
            if hashlib.sha1(data).hexdigest() != ids[name]:
                # Different encoder versions can produce different bytes. Check the
                # decoded English frames, timestamps and audio before accepting them.
                if errors := movies.problems(name, data):
                    sys.exit(f"Movie {name} failed verification: {errors}")
                variations.append(name)
            disc.seek(lba * 2048)
            disc.write(data)
    result = digest(image)
    if result != ids["patched"]:
        if not variations:
            sys.exit("Patched ISO failed verification.")
        print("Movie encoding differs from the reference build for", ", ".join(variations),
              "but the movie checks passed. The ISO hashes will differ.")
    with dst.open("xb") as out, image.open("rb") as inp:
        shutil.copyfileobj(inp, out)
    print(f"{dst}  SHA-1 {result}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--xdelta", default="xdelta3", help="path to the xdelta3 executable")
    args = parser.parse_args()
    if args.output.exists():
        sys.exit(f"{args.output} already exists. Choose another output name.")
    for program in (args.xdelta, "ffmpeg"):
        if not shutil.which(program):
            sys.exit(f"Cannot find {program}. See the README for installation instructions.")
    with tempfile.TemporaryDirectory() as folder:
        apply(args.original.resolve(), args.output, args.xdelta, Path(folder))
