import json, os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["RA_APP_WORKSPACE"] = tempfile.mkdtemp()
os.environ["RA_APP_DATA"] = tempfile.mkdtemp()
import emulator, main
from rconsole_apps import HTTPError, manifest


class Tests(unittest.TestCase):
    def test_manifest(self):
        data = json.loads((main.WEB.parent / "metadata.json").read_text())
        self.assertEqual(manifest.validate(data, "ra-app-retroemu")["name"], "retroemu")

    def test_folders_and_safe_names(self):
        main.make_folders()
        self.assertTrue((main.GAMES / "gba" / "saves").is_dir())
        for bad in ("../x.gba", ".x.gba", "a/b.gba", "x.exe"):
            with self.assertRaises(HTTPError):
                main.rom_path("gba", bad, must_exist=False)

    def test_placeholder_asks_the_console(self):
        main.make_folders()
        rom = main.GAMES / "gba" / "a b.gba"
        rom.write_bytes(main.STUB + b"{}")
        res = main.send(rom)
        self.assertEqual((res.status, res.headers["X-Rconsole-Hydrate"]), (409, "app-data:games/gba/a%20b.gba"))

    def test_old_games_move_without_overwriting(self):
        old = main.OLD_GAMES / "gba"
        (old / "saves").mkdir(parents=True, exist_ok=True)
        (main.OLD_GAMES / "README.txt").write_text(main.MARK)
        (old / "m.gba").write_bytes(b"rom")
        (old / "saves" / "m.gba.srm").write_bytes(b"old")
        (old / "stub.gba").write_bytes(main.STUB)
        kept = main.GAMES / "gba" / "saves" / "m.gba.srm"
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(b"new")
        main.make_folders()
        self.assertEqual((main.GAMES / "gba" / "m.gba").read_bytes(), b"rom")
        self.assertEqual(kept.read_bytes(), b"new")
        self.assertTrue((old / "stub.gba").exists())

    def test_every_core_is_pinned(self):
        for _, core, _, _ in main.SYSTEMS.values():
            self.assertTrue(core is None or f"core-{core}" in emulator.HASHES, core)


if __name__ == "__main__":
    unittest.main()
