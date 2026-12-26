import io, json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import art

PNG, MP4 = b"\x89PNG....", b"....ftypisom"


class ArtTests(unittest.TestCase):
    def test_matching(self):
        names = {"Legend of Zelda, The (Japan)", "Legend of Zelda, The (USA)", "Zelda II (USA)"}
        self.assertEqual(art.best_match("the legend of zelda", names), "Legend of Zelda, The (USA)")
        self.assertIsNone(art.best_match("Metroid", names))

    def test_scrape_both_sources_and_skip_existing(self):
        rom = Path(tempfile.mkdtemp()) / "Game.gba"
        rom.write_bytes(b"x")
        medias = [{"type": "video", "url": "https://ss/v"}, {"type": "box-3D", "url": "https://ss/b", "region": "us"}]
        asked = []

        def fake(url):
            asked.append(url)
            if url.startswith(art.LIBRETRO) and "%28USA%29" not in url:
                raise OSError("404")
            if url.startswith(art.SS_API):
                return io.BytesIO(json.dumps({"response": {"jeu": {"medias": medias}}}).encode())
            return io.BytesIO(MP4 if url.endswith("/v") else PNG)

        creds = dict.fromkeys(art.CREDS, "x")
        files = [f"{d}/Game (USA).png" for d in ("Named_Boxarts", "Named_Snaps", "Named_Titles")]
        with mock.patch.object(art, "_open", fake), mock.patch.object(art, "_list", lambda repo: files):
            self.assertEqual(art.Scraper(creds).game("gba", rom), 5)
            self.assertTrue(art.existing(rom.parent, "Game", "video"))
            asked.clear()
            art.Scraper(creds, "screenscraper").game("gba", rom, force=True)
            self.assertFalse([u for u in asked if u.startswith(art.LIBRETRO)])
            asked.clear()
            self.assertEqual(art.Scraper().game("gba", rom), 0)

    def test_web_page_is_not_saved_as_art(self):
        folder = Path(tempfile.mkdtemp())
        with mock.patch.object(art, "_open", lambda url: io.BytesIO(b"<html>")):
            self.assertFalse(art._download("u", folder, "Game", "cover"))
        self.assertEqual(list((folder / "covers").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
