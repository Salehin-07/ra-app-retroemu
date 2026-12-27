"""RetroEmu: the server only stores files. Emulation happens in the browser."""
import argparse, os, shutil, threading, time
from pathlib import Path
from urllib.parse import quote

from rconsole_apps import App, File, HTTPError, Response

import art
import shaders
import emulator

app = App("retroemu")
WEB = Path(__file__).resolve().parent / "web"
GAMES = Path(app.data_dir) / "games"
# Where games lived up to 1.1.0.
OLD_GAMES = Path(os.environ["RA_APP_WORKSPACE"]) / "games" if os.environ.get("RA_APP_WORKSPACE") else None
MARK = "Copy each ROM into its system folder"
moving = threading.Lock()
STUB = b"#RCONSOLE-REMOTE-FILE v1\n"
CART = "zip 7z "
# folder: (title, core, extensions, BIOS file names)
SYSTEMS = {
    "gb": ("Game Boy", "gambatte", CART + "gb", ()), "gbc": ("Game Boy Color", "gambatte", CART + "gbc gb", ()),
    "gba": ("Game Boy Advance", "mgba", CART + "gba", ("gba_bios.bin",)), "nes": ("NES", "fceumm", CART + "nes", ()),
    "fds": ("Famicom Disk", "fceumm", CART + "fds", ("disksys.rom",)), "snes": ("SNES", "snes9x", CART + "sfc smc", ()),
    "n64": ("Nintendo 64", "mupen64plus_next", CART + "z64 n64 v64", ()), "nds": ("Nintendo DS", "melonds", CART + "nds", ()),
    "vb": ("Virtual Boy", "beetle_vb", CART + "vb", ()), "3ds": ("Nintendo 3DS", None, "3ds cci cia", ()),
    "sms": ("Master System", "genesis_plus_gx", CART + "sms", ()), "gg": ("Game Gear", "genesis_plus_gx", CART + "gg", ()),
    "genesis": ("Genesis", "genesis_plus_gx", CART + "md gen bin", ()),
    "segacd": ("Sega CD", "genesis_plus_gx", "chd iso", ("bios_CD_U.bin", "bios_CD_E.bin", "bios_CD_J.bin")),
    "32x": ("Sega 32X", "picodrive", CART + "32x", ()), "saturn": ("Saturn", "yabause", "chd iso", ("saturn_bios.bin",)),
    "psx": ("PlayStation", "pcsx_rearmed", "chd pbp iso bin", ("scph5501.bin", "scph1001.bin")),
    "psp": ("PSP", "ppsspp", "iso cso pbp", ()), "3do": ("3DO", "opera", "chd iso", ("panafz10.bin", "panafz1.bin")),
    "arcade": ("Arcade", "fbneo", "zip 7z", ()), "atari2600": ("Atari 2600", "stella2014", CART + "a26 bin", ()),
    "atari5200": ("Atari 5200", "a5200", CART + "a52 bin", ("5200.rom",)),
    "atari7800": ("Atari 7800", "prosystem", CART + "a78 bin", ()), "lynx": ("Lynx", "handy", CART + "lnx", ("lynxboot.img",)),
    "jaguar": ("Jaguar", "virtualjaguar", CART + "j64 jag", ()), "coleco": ("ColecoVision", "gearcoleco", CART + "col", ("colecovision.rom",)),
    "c64": ("Commodore 64", "vice_x64sc", CART + "d64 t64 prg crt", ()), "amiga": ("Amiga", "puae", CART + "adf hdf", ("kick34005.A500",)),
}
SLOTS = ("srm", "auto", "1", "2", "3")


def move_old_games():
    """Move games, saves and art from the old workspace folder. Never overwrites a file."""
    with moving:
        try:
            if not (OLD_GAMES and (OLD_GAMES / "README.txt").read_text().startswith(MARK)):
                return  # no old folder, or a "games" folder that is not ours
        except (OSError, UnicodeError):
            return
        for top in (*SYSTEMS, "bios"):
            for folder, _, names in os.walk(OLD_GAMES / top):
                for name in names:
                    old = Path(folder) / name
                    new = GAMES / old.relative_to(OLD_GAMES)
                    try:
                        if old.is_symlink() or new.exists():
                            continue
                        with open(old, "rb") as f:
                            if f.read(len(STUB)) == STUB:
                                continue  # still in repo storage; moving the placeholder would strand it
                        new.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(old), str(new))
                    except OSError as e:
                        print(f"retroemu: could not move {old}: {e}")


def make_folders():
    move_old_games()
    for system in SYSTEMS:
        for sub in ("saves", "states", "covers", "media"):
            (GAMES / system / sub).mkdir(parents=True, exist_ok=True)
    (GAMES / "bios").mkdir(exist_ok=True)
    readme = GAMES / "README.txt"
    if not readme.exists():
        readme.write_text(MARK + ", then press Rescan. BIOS files go in bios/.\n")


def system_of(system):
    if system not in SYSTEMS:
        raise HTTPError(404, "unknown system")
    return SYSTEMS[system]


def rom_path(system, name, must_exist=True):
    ext = name.rsplit(".", 1)[-1].lower()
    if name.startswith(".") or "/" in name or "\\" in name or "\0" in name or ext not in system_of(system)[2].split():
        raise HTTPError(400, f"{system} takes: {SYSTEMS[system][2]}")
    path = app._inside(GAMES, system, name)
    if must_exist and not path.is_file():
        raise HTTPError(404, "no such game")
    return path


def send(path):
    """A file, or a request to the console to fetch it first if repo storage left a placeholder."""
    with open(path, "rb") as f:
        if f.read(len(STUB)) == STUB:
            rel = path.relative_to(GAMES.parent).as_posix()
            return Response("This file is still in repo storage. Reload to try again.", 409,
                            "text/plain; charset=utf-8", {"X-Rconsole-Hydrate": "app-data:" + quote(rel)})
    return File(path, "application/octet-stream")


def slot_path(system, name, slot):
    if slot not in SLOTS:
        raise HTTPError(404)
    rom = rom_path(system, name)
    if slot == "srm":
        return rom.parent / "saves" / f"{rom.name}.srm"
    return rom.parent / "states" / f"{rom.name}.{slot}.state"


def version(path):
    return str(path.stat().st_mtime_ns) if path.is_file() else "0"


@app.get("/")
def home(req):
    return File(WEB / "index.html")


@app.get("/play")
def play(req):
    # Isolation headers give threaded cores (PSP) SharedArrayBuffer; everything is served from here.
    return Response((WEB / "play.html").read_bytes(), headers={
        "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp"})


@app.get("/api/library")
def library(req):
    make_folders()
    games = []
    for system, (_, core, exts, _bios) in SYSTEMS.items():
        for rom in sorted((GAMES / system).iterdir(), key=lambda p: p.name.lower()):
            if not rom.is_file() or rom.name.startswith(".") or rom.suffix[1:].lower() not in exts.split():
                continue
            states = {s: int(p.stat().st_mtime) for s in SLOTS if (p := slot_path(system, rom.name, s)).is_file()}
            found = {k: p.name for k in art.KINDS if (p := art.existing(rom.parent, rom.stem, k))}
            games.append({"system": system, "name": rom.name, "title": rom.stem, "size": rom.stat().st_size,
                          "cover": found.pop("cover", ""), "media": found, "saves": states})
    return {"games": games, "systems": {k: {"title": v[0], "core": v[1], "exts": v[2], "bios": bool(v[3])}
                                        for k, v in SYSTEMS.items()}}


@app.post("/api/upload/<system>")
def upload(req, system):
    path = rom_path(system, req.query.get("name", ""), must_exist=False)
    if path.exists():
        raise HTTPError(409, "a game with this name is already there")
    req.save_to(path, max_bytes=1024 ** 3)
    return {"ok": True}


@app.post("/api/delete/<system>/<name>")
def delete(req, system, name):
    """Removes the ROM only; saves stay for when it comes back."""
    rom_path(system, name).unlink()
    return {"ok": True}


@app.get("/rom/<system>/<name>")
def rom(req, system, name):
    return send(rom_path(system, name))


@app.get("/cover/<system>/<name>")
def cover(req, system, name):
    return picture(system, "covers", name)


@app.get("/media/<system>/<name>")
def media(req, system, name):
    return picture(system, "media", name)


def picture(system, sub, name):
    system_of(system)
    path = app._inside(GAMES / system / sub, name)
    if not path.is_file():
        raise HTTPError(404)
    res = send(path)
    return res if isinstance(res, Response) else File(path)


def games_to_scrape(only=None):
    for system, (_, _, exts, _) in SYSTEMS.items():
        if only and system != only:
            continue
        for rom in sorted((GAMES / system).iterdir()):
            if rom.is_file() and not rom.name.startswith(".") and rom.suffix[1:].lower() in exts.split():
                yield system, rom


def credentials():
    saved = app.load("screenscraper", {})
    return {k: saved.get(k) or os.environ.get(f"SCREENSCRAPER_{k.upper()}", "") for k in art.CREDS}


def source():
    return app.load("source", {}).get("source", "auto")


job = {"running": False, "done": 0, "total": 0, "saved": 0, "current": "", "message": ""}
job_stop = threading.Event()


def scrape(only=None, force=False, report=lambda: None, src=None):
    """Fetch artwork for every game (or one system), keeping what is already there."""
    make_folders()
    games = list(games_to_scrape(only))
    scraper = art.Scraper(credentials(), src or source())
    job.update(running=True, done=0, total=len(games), saved=0, current="", message="")
    try:
        for system, rom in games:
            if job_stop.is_set():
                break
            job["current"] = rom.stem
            report()
            try:
                job["saved"] += scraper.game(system, rom, force)
            except OSError as e:
                scraper.problem = f"{rom.stem}: {e.strerror}"
            job["done"] += 1
    finally:
        job.update(running=False, current="", message=scraper.problem)


@app.get("/api/scrape")
def scrape_status(req):
    creds = credentials()
    return dict(job, screenscraper=all(creds.values()), source=source())


@app.post("/api/scrape")
def scrape_start(req):
    with app.lock:
        if job["running"]:
            raise HTTPError(409, "already getting artwork")
        job_stop.clear()
        job.update(running=True, done=0, total=0, message="")
        threading.Thread(target=scrape, kwargs={"force": req.query.get("force") == "1"}, daemon=True).start()
    return {"ok": True}


@app.post("/api/scrape/stop")
def scrape_cancel(req):
    job_stop.set()
    return {"ok": True}


@app.post("/api/source")
def set_source(req):
    data = req.json()
    if not isinstance(data, dict) or data.get("source") not in art.SOURCES:
        raise HTTPError(400, "unknown source")
    app.save("source", {"source": data["source"]})
    return {"ok": True}


@app.get("/api/shaders")
def shader_list(req):
    have = app.load("shaders", {})
    return {"installed": have, "catalog": {k: v[0] for k, v in shaders.CATALOG.items()}}


@app.post("/api/shaders")
def shader_add(req):
    data = req.json()
    key = data.get("id") if isinstance(data, dict) else None
    if key not in shaders.CATALOG:
        raise HTTPError(400, "unknown shader")
    try:
        config = shaders.download(key)
    except OSError:
        raise HTTPError(502, "shader download failed")
    with app.lock:
        app.save("shaders", dict(app.load("shaders", {}), **{key: config}))
    return config


@app.post("/api/screenscraper")
def set_screenscraper(req):
    data = req.json()
    if not isinstance(data, dict):
        raise HTTPError(400, "bad login")
    # All blank removes the saved login.
    app.save("screenscraper", {k: str(data.get(k, "")).strip()[:100] for k in art.CREDS})
    os.chmod(app.path("screenscraper.json"), 0o600)
    return {"ok": True}


@app.command("romart", help="download box art, screenshots and videos for your games")
def romart(args):
    p = argparse.ArgumentParser(prog="romart")
    p.add_argument("system", nargs="?", choices=list(SYSTEMS), help="only this system")
    p.add_argument("--force", action="store_true", help="download again, replacing artwork")
    p.add_argument("--source", choices=art.SOURCES, help="where to get artwork (default: the one in Settings)")
    a = p.parse_args(args)
    scrape(a.system, a.force, lambda: print(f"[{job['done'] + 1}/{job['total']}] {job['current']}", flush=True), a.source)
    print(f"Saved {job['saved']} files for {job['done']} games.")
    if job["message"]:
        print(job["message"])


@app.get("/bios/<system>")
def bios(req, system):
    for name in system_of(system)[3]:
        if (GAMES / "bios" / name).is_file():
            return send(GAMES / "bios" / name)
    raise HTTPError(404, "no BIOS")


@app.get("/save/<system>/<name>/<slot>")
def load_save(req, system, name, slot):
    path = slot_path(system, name, slot)
    if not path.is_file():
        return Response(b"", 204, headers={"X-Version": "0"})
    res = send(path)
    if isinstance(res, Response):
        return res
    return Response(path.read_bytes(), content_type="application/octet-stream", headers={"X-Version": version(path)})


@app.post("/save/<system>/<name>/<slot>")
def store_save(req, system, name, slot):
    path = slot_path(system, name, slot)
    with app.lock:
        base = req.query.get("base")
        if base is not None and base != version(path):
            raise HTTPError(409, "a newer save exists")
        if not req.length:
            raise HTTPError(400, "empty save")
        # Keep three earlier copies, at most one per ten minutes so autosaves do not push them all out.
        old = [path.with_name(f"{path.name}.bak{i}") for i in (1, 2, 3)]
        if path.is_file() and (not old[0].is_file() or time.time() - old[0].stat().st_mtime > 600):
            for src, dst in ((old[1], old[2]), (old[0], old[1])):
                if src.is_file():
                    os.replace(src, dst)
            shutil.copyfile(path, old[0])
        req.save_to(path, max_bytes=256 * 1024 * 1024)
        return {"version": version(path)}


@app.get("/ejs/<path:file>")
def ejs(req, file):
    try:
        folder, inside = emulator.resolve(file)
    except KeyError:
        raise HTTPError(404) from None
    except (OSError, RuntimeError) as e:
        print(f"emulator download failed: {e}", flush=True)
        raise HTTPError(502, "could not download the emulator") from None
    path = app._inside(folder, inside)
    if not path.is_file():
        raise HTTPError(404)
    return File(path)


if __name__ == "__main__":
    make_folders()
    app.run()
