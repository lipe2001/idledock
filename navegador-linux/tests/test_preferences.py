import json
from pathlib import Path
import sys, tempfile, unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preferences
from accounts import Workspace, POKESIGMA_URL
from instalar_atalho import install


class PreferencesTests(unittest.TestCase):
    def test_fresh_empty_and_corrupt(self):
        self.assertEqual(preferences.defaults()["accounts"], [])
        for value in (None, [], {}, "bad"):
            self.assertEqual(preferences.normalize(value), preferences.defaults())
        with tempfile.TemporaryDirectory() as scratch:
            p = Path(scratch) / "preferences.json"
            p.write_text("bad json")
            self.assertEqual(preferences.load(p), preferences.defaults())

    def test_migration_preserves_profiles_and_preferences(self):
        data = preferences.normalize(
            dict(
                accounts=[
                    dict(name="A", zoom=1.4, muted=True, theme="pikachu"),
                    dict(name="B", theme="piplup"),
                ],
                animations=False,
            )
        )
        self.assertEqual(
            [a["profile"] for a in data["accounts"]], ["conta-1", "conta-2"]
        )
        self.assertEqual([a["id"] for a in data["accounts"]], ["legacy-1", "legacy-2"])
        self.assertEqual(data["visible_ids"], ["legacy-1", "legacy-2"])
        self.assertEqual(data["accounts"][0]["zoom"], 1.4)
        self.assertTrue(data["accounts"][0]["muted"])
        self.assertFalse(data["animations"])
        self.assertEqual(data["accounts"][1]["url"], POKESIGMA_URL)

    def test_invalid_values_are_normalized(self):
        data = preferences.normalize(
            dict(
                accounts=[
                    None,
                    dict(zoom=float("nan"), muted="false", theme=[]),
                    dict(url="file:///tmp/a"),
                ],
                window=dict(width=True, height=-1),
            )
        )
        self.assertEqual(len(data["accounts"]), 1)
        self.assertEqual(data["accounts"][0]["zoom"], 1)
        self.assertFalse(data["accounts"][0]["muted"])
        self.assertEqual(data["window"]["width"], 1200)
        self.assertEqual(data["window"]["height"], 480)

    def test_atomic_roundtrip_and_unlimited_accounts(self):
        data = preferences.defaults()
        workspace = Workspace(data)
        for i in range(30):
            workspace.register(
                "Conta " + str(i), "https://idle.example/" + str(i), "pikachu"
            )
        self.assertEqual(len(data["accounts"]), 30)
        self.assertEqual(len({a["profile"] for a in data["accounts"]}), 30)
        data.update(sidebar_visible=False, header_visible=False)
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "preferences.json"
            preferences.save(path, data)
            self.assertEqual(preferences.load(path), data)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(list(Path(scratch).glob(".preferences-*")), [])

    def test_unsafe_duplicate_ids_and_profiles(self):
        raw = dict(
            accounts=[
                dict(id="same", profile="../escape"),
                dict(id="same", profile="conta-same"),
                dict(id="third", profile="conta-same"),
            ],
            visible_ids=["same", "same", "third", "missing"],
        )
        data = preferences.normalize(raw)
        self.assertEqual(len({a["id"] for a in data["accounts"]}), 3)
        self.assertEqual(len({a["profile"] for a in data["accounts"]}), 3)
        self.assertTrue(
            all(
                preferences.SAFE_PROFILE.fullmatch(a["profile"])
                for a in data["accounts"]
            )
        )
        self.assertEqual(data["visible_ids"], ["same", "third"])

    def test_shortcut_special_path(self):
        import gi

        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib

        with tempfile.TemporaryDirectory() as scratch:
            project = Path(scratch) / 'pasta com % $ " e ` símbolos'
            (project / "assets").mkdir(parents=True)
            (project / "iniciar.sh").write_text("#!/bin/sh\nexit 0\n")
            (project / "assets/idledock.png").touch()
            desktop = install(Path(scratch) / "home", project)
            app = Gio.DesktopAppInfo.new_from_filename(str(desktop))
            self.assertIsNotNone(app)
            ok, argv = GLib.shell_parse_argv(app.get_commandline())
            self.assertTrue(ok)
            self.assertEqual(argv[1], str(project / "sigma_deck.py").replace("%", "%%"))


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.data = preferences.defaults()
        self.w = Workspace(self.data)

    def test_lru_focus_grid_and_remove(self):
        a, b, c = [self.w.register(n)["id"] for n in ("A", "B", "C")]
        self.assertEqual(self.data["visible_ids"], [c, b])
        self.w.select(b)
        self.w.select(a)
        self.assertEqual(self.data["visible_ids"], [a, b])
        self.w.set_grid(False)
        self.w.select(c)
        self.assertEqual(self.data["visible_ids"], [c])
        self.w.set_grid(True)
        self.assertEqual(len(self.data["visible_ids"]), 2)
        self.w.remove(c)
        self.assertNotIn(c, self.data["visible_ids"])
        self.assertIn(self.data["selected_id"], self.data["visible_ids"])
        self.w.remove(a)
        self.w.remove(b)
        self.assertEqual(self.data["visible_ids"], [])
        self.assertIsNone(self.data["selected_id"])

    def test_focus_button_restores_exact_pair_and_order(self):
        a, b, c = [self.w.register(n)["id"] for n in ("A", "B", "C")]
        self.w.select(a)
        pair = list(self.data["visible_ids"])
        self.w.toggle_focus(a)
        self.assertEqual(self.data["visible_ids"], [a])
        self.assertFalse(self.data["grid"])
        restored = preferences.normalize(self.data)
        self.w = Workspace(restored)
        self.data = restored
        self.w.toggle_focus(a)
        self.assertEqual(self.data["visible_ids"], pair)
        self.assertTrue(self.data["grid"])
        self.w.toggle_focus(a)
        self.w.remove(next(k for k in pair if k != a))
        self.w.toggle_focus(a)
        self.assertEqual(len(self.data["visible_ids"]), 2)
        self.assertIn(a, self.data["visible_ids"])

    def test_custom_idle_validation_and_default(self):
        self.assertEqual(self.w.register("A")["url"], POKESIGMA_URL)
        for url in (
            "file:///a",
            "http://idle.example",
            "javascript:alert(1)",
            "https://u:p@idle.example",
            "https://idle.example:bad",
        ):
            with self.assertRaises(ValueError):
                self.w.register("A", url)
        self.assertEqual(len(self.data["accounts"]), 1)
        self.assertEqual(
            self.w.register("B", "https://another.example/play")["url"],
            "https://another.example/play",
        )


if __name__ == "__main__":
    unittest.main()
