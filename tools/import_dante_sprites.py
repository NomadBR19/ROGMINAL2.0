"""Install the original DantePixels atlas from the author's ZIP into a local build."""
import argparse
from pathlib import Path, PurePosixPath
import struct
from zipfile import ZipFile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("archive", type=Path, help="Weapons Asset (.zip) from the author's itch.io page")
args = parser.parse_args()
with ZipFile(args.archive) as source:
    sheets = [entry for entry in source.namelist()
              if PurePosixPath(entry).name == "Full Sheet.png"
              and "Selected Version" not in PurePosixPath(entry).parts]
    if len(sheets) != 1:
        raise SystemExit("Planche Full Sheet.png introuvable ou ambiguë dans le ZIP de DantePixels.")
    contents = source.read(sheets[0])
if (contents[:8] != b"\x89PNG\r\n\x1a\n" or contents[12:16] != b"IHDR"
        or struct.unpack(">2I", contents[16:24]) != (80, 384)):
    raise SystemExit("Dimensions attendues pour la planche : 80 × 384 pixels.")
target = Path(__file__).resolve().parents[1] / "assets" / "atlases" / "dante-weapons.png"
target.write_bytes(contents)
print("Planche originale activée localement. Elle ne sera pas ajoutée au dépôt Git.")
