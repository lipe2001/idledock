from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, hashlib, struct, sys, urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from themes import THEMES

DEST = ROOT / "assets" / "mascots"
BASE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/"


def fetch(job):
    theme, animated = job
    extension = "gif" if animated else "png"
    url = (
        BASE
        + ("showdown/" if animated else "official-artwork/")
        + str(theme["number"])
        + "."
        + extension
    )
    path = DEST / (theme["id"] + "." + extension)
    if not path.exists():
        with urllib.request.urlopen(url, timeout=45) as response:
            data = response.read()
        if not data.startswith(b"GIF8" if animated else b"\x89PNG"):
            raise ValueError(url)
        path.write_bytes(data)
    return dict(
        theme=theme["id"],
        animated=animated,
        file=path.name,
        bytes=path.stat().st_size,
        url=url,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    )


def gif_metadata(data):

    width, height = struct.unpack_from("<HH", data, 6)
    index = 13 + (3 * (2 ** ((data[10] & 7) + 1)) if data[10] & 128 else 0)
    count = duration = 0
    delay = 100

    def skip_blocks(offset):
        while data[offset]:
            offset += 1 + data[offset]
        return offset + 1

    while index < len(data):
        marker = data[index]
        index += 1
        if marker == 0x3B:
            break
        if marker == 0x21:
            label = data[index]
            index += 1
            if label == 0xF9:
                delay = max(10, struct.unpack_from("<H", data, index + 2)[0] * 10)
            index = skip_blocks(index)
        elif marker == 0x2C:
            packed = data[index + 8]
            index += 9
            if packed & 128:
                index += 3 * 2 ** ((packed & 7) + 1)
            index = skip_blocks(index + 1)
            count += 1
            duration += delay
            delay = 100
        else:
            raise ValueError("GIF inválido")
    return dict(duration_ms=duration, source_frames=count, source_size=[width, height])


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(fetch, [(t, a) for t in THEMES for a in (False, True)]))
    (DEST / "sources.json").write_text(json.dumps(results, indent=2) + "\n")
    metadata = {}
    for theme in THEMES:
        info = gif_metadata((DEST / (theme["id"] + ".gif")).read_bytes())
        info["artwork_size"] = list(
            struct.unpack_from(">II", (DEST / (theme["id"] + ".png")).read_bytes(), 16)
        )
        metadata[theme["id"]] = info
    (DEST / "animations.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(
        "13 artes oficiais + 13 animações:", sum(r["bytes"] for r in results), "bytes"
    )


if __name__ == "__main__":
    main()
