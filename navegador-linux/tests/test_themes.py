from pathlib import Path
import hashlib, json, struct, sys, unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from themes import THEMES, get_theme, asset_path, DEFAULT_THEMES, ASSET_ROOT


class ThemeTests(unittest.TestCase):
    def test_exact_catalog_and_regions(self):
        self.assertEqual(len(THEMES), 13)
        self.assertEqual(len({t["id"] for t in THEMES}), 13)
        self.assertEqual(
            {t["id"] for t in THEMES},
            {
                "bulbasaur",
                "charmander",
                "squirtle",
                "chikorita",
                "cyndaquil",
                "totodile",
                "treecko",
                "torchic",
                "mudkip",
                "turtwig",
                "chimchar",
                "piplup",
                "pikachu",
            },
        )
        for region in ["Kanto", "Johto", "Hoenn", "Sinnoh"]:
            self.assertEqual(sum(t["region"] == region for t in THEMES), 3)
        self.assertEqual(get_theme("bad", 0)["id"], DEFAULT_THEMES[0])
        self.assertEqual(get_theme("bad", 1)["id"], DEFAULT_THEMES[1])

    def test_assets_are_small_and_complete(self):
        total = 0
        for theme in THEMES:
            for animated in (False, True):
                data = asset_path(theme["id"], animated).read_bytes()
                total += len(data)
                self.assertLess(len(data), 400_000)
                if animated:
                    self.assertTrue(data.startswith(b"GIF8"))
                    w, h = struct.unpack("<HH", data[6:10])
                else:
                    self.assertTrue(data.startswith(b"\x89PNG"))
                    w, h = struct.unpack(">II", data[16:24])
                self.assertLessEqual(max(w, h), 128 if animated else 475)
                if not animated:
                    self.assertEqual((w, h), (475, 475))
                self.assertGreater(min(w, h), 0)
        self.assertLess(total, 3_000_000)
        sources = json.loads((ASSET_ROOT / "sources.json").read_text())
        self.assertEqual(len(sources), 26)
        for source in sources:
            data = (ASSET_ROOT / source["file"]).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), source["sha256"])
        metadata = json.loads((ASSET_ROOT / "animations.json").read_text())
        self.assertEqual(set(metadata), {t["id"] for t in THEMES})
        self.assertTrue(
            all(
                0 < d["duration_ms"] < 10_000 and d["source_frames"] >= 24
                for d in metadata.values()
            )
        )
