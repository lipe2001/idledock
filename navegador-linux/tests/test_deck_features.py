import json
from pathlib import Path
import tempfile
import unittest

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from accounts import POKESIGMA_URL, Workspace, backup_url_key
from deck_features import export_settings, latest_release, read_backup, PALETTES, ProcessUsage
from preferences import defaults, normalize


class FeaturesTests(unittest.TestCase):
    def test_backup_url_identity_preserves_distinct_routes(self):
        self.assertEqual(backup_url_key("HTTPS://Idle.Example:443"), "https://idle.example/")
        self.assertEqual(backup_url_key("https://idle.example?x=1#lobby"), "https://idle.example/?x=1#lobby")
        self.assertEqual(backup_url_key("https://idle.example:8443/Game"), "https://idle.example:8443/Game")
        self.assertNotEqual(backup_url_key("https://idle.example/Game/"), backup_url_key("https://idle.example/Game"))
        self.assertNotEqual(backup_url_key("https://idle.example/%41"), backup_url_key("https://idle.example/A"))

    def test_usage_reads_pss_and_leaves_unmeasured_processes_unknown(self):
        with tempfile.TemporaryDirectory() as scratch:
            stats = Path(scratch) / "smaps_rollup"
            self.assertIsNone(ProcessUsage.read_pss(stats))
            stats.write_text("Rss: 8192 kB\nPss: 2048 kB\nPss_Anon: 1024 kB\n")
            self.assertEqual(ProcessUsage.read_pss(stats), 2048)
            stats.write_text("Rss: 8192 kB\nPss_Anon: 1024 kB\n")
            self.assertIsNone(ProcessUsage.read_pss(stats))

    def test_group_pairs_restore_and_never_open_more_than_two(self):
        prefs = defaults()
        workspace = Workspace(prefs)
        a, b, c, d = [
            workspace.register(name, group=group, activate=False)
            for name, group in [
                ("A", "Primeiro"),
                ("B", "Primeiro"),
                ("C", "Primeiro"),
                ("D", "Segundo"),
            ]
        ]
        workspace.activate_group("Primeiro")
        workspace.select(b["id"])
        workspace.select(c["id"])
        pair = prefs["visible_ids"].copy()
        workspace.activate_group("Segundo")
        self.assertEqual(prefs["visible_ids"], [d["id"]])
        workspace.activate_group("Primeiro")
        self.assertEqual(prefs["visible_ids"], pair)
        workspace.detached_id = c["id"]
        workspace.select(a["id"])
        self.assertEqual(set(prefs["visible_ids"]), {a["id"], c["id"]})
        self.assertEqual(normalize(prefs)["active_group"], "Primeiro")
        self.assertEqual(normalize(prefs)["visible_ids"], prefs["visible_ids"])

    def test_backup_excludes_profile_and_roundtrips_portable_fields(self):
        prefs = defaults()
        prefs["palette"] = "coffee"
        account = Workspace(prefs).register(
            "Principal", POKESIGMA_URL, "mudkip", "Grupo A"
        )
        account.update(zoom=1.2, muted=True)
        backup = export_settings(prefs)
        self.assertNotIn("profile", backup["accounts"][0])
        self.assertNotIn("id", backup["accounts"][0])
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "settings.json"
            path.write_text(json.dumps(backup))
            self.assertEqual(read_backup(path), (backup["accounts"], "coffee"))
            backup["format"] = "idledock-settings"
            path.write_text(json.dumps(backup))
            self.assertEqual(read_backup(path), (backup["accounts"], "coffee"))
            backup["accounts"][0]["url"] = "file:///tmp/secret"
            path.write_text(json.dumps(backup))
            with self.assertRaises(ValueError):
                read_backup(path)

    def test_updates_use_os_tags_and_ignore_drafts(self):
        def release(tag, **extra):
            return {"tag_name": tag, "prerelease": False, "draft": False, **extra}

        versions = [
            release("windows-v9.0.0"),
            release("linux-v0.6.3"),
            release("linux-v0.8.0", prerelease=True),
            release("linux-v0.9.0", draft=True),
            release("linux-v0.7.1"),
            release("linux-v1.1.0"),
        ]
        result = latest_release(versions)
        self.assertEqual(
            result,
            (
                "1.1.0",
                "https://github.com/lipe2001/idle-web/releases/tag/linux-v1.1.0",
                True,
            ),
        )
        beta = latest_release([release("linux-v1.0.0-beta.1", prerelease=True)])
        self.assertEqual(beta[0], "1.0.0")
        self.assertTrue(beta[1].endswith("/linux-v1.0.0-beta.1"))
        self.assertEqual(set(PALETTES), {"black", "ocean", "light", "coffee"})
