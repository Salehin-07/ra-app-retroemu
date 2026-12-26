"""RetroEmu: the server only stores files. Emulation happens in the browser."""
import os, shutil, time
from pathlib import Path
from urllib.parse import quote

from rconsole_apps import App, File, HTTPError, Response

import emulator

app = App("retroemu")
WEB = Path(__file__).resolve().parent / "web"
GAMES = Path(os.environ.get("RA_APP_WORKSPACE") or app.data_dir) / "games"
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


def make_folders():
    for system in SYSTEMS:
        for sub in ("saves", "states", "covers"):
            (GAMES / system / sub).mkdir(parents=True, exist_ok=True)
    (GAMES / "bios").mkdir(exist_ok=True)
    readme = GAMES / "README.txt"
    if not readme.exists():
        readme.write_text("Copy each ROM into its system folder, then press Rescan. BIOS files go in bios/.\n")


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
                            "text/plain; charset=utf-8", {"X-Rconsole-Hydrate": quote(rel)})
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
            cover = next((c.name for e in ("png", "jpg") if (c := rom.parent / "covers" / f"{rom.stem}.{e}").is_file()), "")
            games.append({"system": system, "name": rom.name, "title": rom.stem, "size": rom.stat().st_size,
                          "cover": cover, "saves": states})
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
    system_of(system)
    path = app._inside(GAMES / system / "covers", name)
    if not path.is_file():
        raise HTTPError(404)
    return File(path)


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
