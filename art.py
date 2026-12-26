"""Artwork: box art, screenshots and title screens from libretro's thumbnail repositories on GitHub (no account);
video clips and the other box sides from ScreenScraper (optional login)."""
import html, json, os, re, secrets, subprocess, tempfile, urllib.error, urllib.request
from urllib.parse import quote, unquote, urlencode

LIBRETRO = "https://raw.githubusercontent.com/libretro-thumbnails/"
REPOS = "https://github.com/libretro-thumbnails/"
SS_API = "https://api.screenscraper.fr/api2/jeuInfos.php"
# folder: (libretro playlist, ScreenScraper system id)
SYSTEMS = {
    "gb": ("Nintendo - Game Boy", 9), "gbc": ("Nintendo - Game Boy Color", 10),
    "gba": ("Nintendo - Game Boy Advance", 12), "nes": ("Nintendo - Nintendo Entertainment System", 3),
    "fds": ("Nintendo - Family Computer Disk System", 106),
    "snes": ("Nintendo - Super Nintendo Entertainment System", 4), "n64": ("Nintendo - Nintendo 64", 14),
    "nds": ("Nintendo - Nintendo DS", 15), "vb": ("Nintendo - Virtual Boy", 11), "3ds": ("Nintendo - Nintendo 3DS", 17),
    "sms": ("Sega - Master System - Mark III", 2), "gg": ("Sega - Game Gear", 21),
    "genesis": ("Sega - Mega Drive - Genesis", 1), "segacd": ("Sega - Mega-CD - Sega CD", 20),
    "32x": ("Sega - 32X", 19), "saturn": ("Sega - Saturn", 22), "psx": ("Sony - PlayStation", 57),
    "psp": ("Sony - PlayStation Portable", 61), "3do": ("The 3DO Company - 3DO", 29),
    "arcade": ("FBNeo - Arcade Games", 75), "atari2600": ("Atari - 2600", 26), "atari5200": ("Atari - 5200", 40),
    "atari7800": ("Atari - 7800", 41), "lynx": ("Atari - Lynx", 28), "jaguar": ("Atari - Jaguar", 27),
    "coleco": ("Coleco - ColecoVision", 48), "c64": ("Commodore - 64", 66), "amiga": ("Commodore - Amiga", 64),
}
# kind: (folder, file name ending, libretro folder, ScreenScraper media types)
KINDS = {
    "cover": ("covers", "", "Named_Boxarts", ("box-2D",)),
    "snap": ("media", ".snap", "Named_Snaps", ("ss",)),
    "title": ("media", ".title", "Named_Titles", ("sstitle",)),
    "back": ("media", ".back", None, ("box-2D-back",)),
    "side": ("media", ".side", None, ("box-2D-side",)),
    "box3d": ("media", ".box3d", None, ("box-3D",)),
    "video": ("media", ".video", None, ("video-normalized", "video")),
}
SOURCES = ("auto", "libretro", "screenscraper")
CREDS = ("devid", "devpassword", "ssid", "sspassword")
REGIONS = ("us", "wor", "eu", "ss", "jp")


class Stop(Exception):
    """ScreenScraper refused us (bad login, quota, closed): stop asking it."""


def existing(folder, stem, kind):
    sub, ending, _, _ = KINDS[kind]
    for ext in (("mp4",) if kind == "video" else ("png", "jpg")):
        if (path := folder / sub / f"{stem}{ending}.{ext}").is_file():
            return path
    return None


def _open(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "retroemu/1.0"}), timeout=30)


def _download(url, folder, stem, kind):
    """Save ``url`` if it really is a picture (or an MP4 for video)."""
    sub, ending, _, _ = KINDS[kind]
    limit = 80 << 20 if kind == "video" else 10 << 20
    (folder / sub).mkdir(parents=True, exist_ok=True)
    tmp = folder / sub / f".{secrets.token_hex(4)}.part"
    try:
        with _open(url) as src, open(tmp, "wb") as out:
            head = chunk = src.read(65536)
            size = 0
            while chunk:
                size += len(chunk)
                if size > limit:
                    return False
                out.write(chunk)
                chunk = src.read(65536)
        ext = ("mp4" if head[4:8] == b"ftyp" else None) if kind == "video" else \
              "png" if head.startswith(b"\x89PNG") else "jpg" if head.startswith(b"\xff\xd8") else None
        if not ext:
            link = head.decode("utf-8", "replace")
            if size < 300 and link.endswith(".png") and "/" not in link and not url.endswith(quote(link)):
                return _download(url.rsplit("/", 1)[0] + "/" + quote(link), folder, stem, kind)
            return False
        for old in ("png", "jpg"):
            (folder / sub / f"{stem}{ending}.{old}").unlink(missing_ok=True)
        os.replace(tmp, folder / sub / f"{stem}{ending}.{ext}")
        return True
    finally:
        tmp.unlink(missing_ok=True)


def _repo(system):
    return SYSTEMS[system][0].replace(" ", "_")


def _list(repo):
    """File names in a repository, without downloading its pictures (no API rate limit)."""
    with tempfile.TemporaryDirectory() as tmp:
        for cmd in (["clone", "-q", "--depth=1", "--filter=blob:none", "--no-checkout", f"{REPOS}{repo}.git", tmp],
                    ["-C", tmp, "-c", "core.quotePath=false", "ls-tree", "-r", "--name-only", "HEAD"]):
            out = subprocess.run(["git", *cmd], capture_output=True, check=True, timeout=120,
                                 env=dict(os.environ, GIT_TERMINAL_PROMPT="0")).stdout
    return out.decode("utf-8", "replace").splitlines()


def _art_url(system, sub, name):
    return f"{LIBRETRO}{_repo(system)}/master/{sub}/{quote(name)}.png"


def simplify(name):
    """'Legend of Zelda, The (USA) [!]' and 'the legend of zelda' compare equal."""
    name = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", name).strip().lower()
    name = re.sub(r"^(.*?), (the|a|an)\b", r"\2 \1", name)
    return re.sub(r"[^a-z0-9]", "", name)


def best_match(stem, names):
    if stem in names:
        return stem
    safe = re.sub(r'[&*/:`<>?\\|"]', "_", stem)
    if safe in names:
        return safe
    want = simplify(stem)
    found = [n for n in names if want and simplify(n) == want]

    def rank(n):
        order = ("(USA", "(World", "(Europe", "(Japan")
        return next((i for i, r in enumerate(order) if r in n), len(order)), len(n), n
    return min(found, key=rank) if found else None


class Scraper:
    def __init__(self, creds=None, source="auto"):
        creds = creds or {}
        self.creds = creds if all(creds.get(k) for k in CREDS) else None
        self.index, self.problem = {}, ""
        self.source = source if source in SOURCES else "auto"
        if self.source == "libretro":
            self.creds = None
        elif self.source == "screenscraper" and not self.creds:
            self.problem = "ScreenScraper: save all four login fields in Settings first"

    def names(self, system, sub):
        """Picture names in one libretro folder, listed once per run."""
        if system not in self.index:
            try:
                files = _list(_repo(system))
            except (OSError, subprocess.SubprocessError) as e:
                files = []
                self.problem = f"libretro: could not list {SYSTEMS[system][0]} ({type(e).__name__})"
            self.index[system] = files
        return {f[len(sub) + 1:-4] for f in self.index[system] if f.startswith(sub + "/") and f.endswith(".png")}

    def screenscraper(self, system, rom):
        """``{media type: url}`` for one ROM. Errors never include the URL, which holds the passwords."""
        query = dict(self.creds, softname="retroemu", output="json", systemeid=SYSTEMS[system][1],
                     romtype="rom", romnom=rom.name, romtaille=rom.stat().st_size)
        try:
            with _open(f"{SS_API}?{urlencode(query)}") as res:
                medias = json.load(res)["response"]["jeu"]["medias"]
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            raise Stop(f"ScreenScraper refused the request (HTTP {e.code}): check the login and daily quota") from None
        except (OSError, ValueError, KeyError, TypeError):
            self.problem = "ScreenScraper: an answer could not be read"
            return {}
        rank = lambda m: REGIONS.index(m["region"]) if m.get("region") in REGIONS else len(REGIONS)
        found = {}
        for media in sorted(medias, key=rank):
            found.setdefault(media.get("type"), media.get("url"))
        return found

    def game(self, system, rom, force=False):
        """Fetch what is missing for one ROM. Returns the number of files saved."""
        folder, stem, saved = rom.parent, rom.stem, 0
        missing = [k for k in KINDS if force or not existing(folder, stem, k)]
        for kind in list(missing):
            sub = KINDS[kind][2]
            if not sub or self.source == "screenscraper":
                continue
            # The exact name needs no listing; only a miss is matched loosely.
            safe = re.sub(r'[&*/:`<>?\\|"]', "_", stem)
            ok = self._try(_art_url(system, sub, safe), folder, stem, kind, quiet=True)
            if not ok and (match := best_match(stem, self.names(system, sub))):
                ok = self._try(_art_url(system, sub, match), folder, stem, kind)
            if ok:
                missing.remove(kind)
                saved += 1
        if self.creds and missing:
            try:
                found = self.screenscraper(system, rom)
            except Stop as e:
                self.creds, self.problem = None, str(e)
                return saved
            for kind in missing:
                url = next((found[t] for t in KINDS[kind][3] if found.get(t)), None)
                if url and self._try(url, folder, stem, kind):
                    saved += 1
        return saved

    def _try(self, url, folder, stem, kind, quiet=False):
        try:
            return _download(url, folder, stem, kind)
        except (OSError, ValueError):
            if not quiet:
                self.problem = f"{stem}: a download failed"
            return False
