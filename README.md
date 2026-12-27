# RetroEmu (ra-app-retroemu)

Play retro games in your browser from [Rconsole](https://github.com/Salehin-07/rconsole-ark). ROMs, saves and states
stay on your console; emulation runs on your device with [EmulatorJS](https://github.com/EmulatorJS/EmulatorJS) 4.2.3.

## Install

    app install Salehin-07/retroemu

Open `/retroemu/`. Use Rconsole 1.10.2 or newer: it shares
`/home/apps/retroemu/data/games` with the file manager. Games from 1.1.0 and older move there on first use;
files still in repo storage stay in the old `games/` folder until you download them.

**Backups:** with repo storage on (Rconsole 1.10.2), games and saves are stored there. Without it, console
backups skip files over 20 MB, so keep a persistent disk or copies of your ROMs.

## Add games

Press **Add games**, or copy files with the file manager into `apps/retroemu/data/games/<system>/` and press **Rescan**.
Only use games you have the right to use.

    games/gba/Name.gba
    games/gba/saves/Name.gba.srm        in-game save
    games/gba/states/Name.gba.1.state   slots 1-3 and auto
    games/gba/covers/Name.png           box art (png or jpg)
    games/gba/media/Name.snap.png       screenshot, title screen, video, other box sides
    games/bios/                         BIOS files

| Systems | BIOS file in `games/bios/` |
|---|---|
| Sega CD | `bios_CD_U.bin`, `bios_CD_E.bin` or `bios_CD_J.bin` |
| Saturn | `saturn_bios.bin` |
| PlayStation (recommended) | `scph5501.bin` or `scph1001.bin` |
| 3DO | `panafz10.bin` or `panafz1.bin` |
| Famicom Disk | `disksys.rom` |
| Atari 5200, Lynx, ColecoVision, Amiga | `5200.rom`, `lynxboot.img`, `colecovision.rom`, `kick34005.A500` |

3DS has a folder but does not run yet: EmulatorJS 4.2.3 has no 3DS core. Disc games must be a single file (`chd` is best).

## Artwork

Press **Settings > Get artwork**, or run in the console:

    romart            every game
    romart gba        one system
    romart --force    download again

* Box art, screenshots and title screens come from [libretro thumbnails](https://github.com/libretro-thumbnails), with no
  account. Games are matched by file name, so standard (No-Intro / Redump) names work best.
* Videos, box back, side and 3D box need [ScreenScraper](https://www.screenscraper.fr/): a user account **and**
  developer credentials, requested on their forum. Enter them in Settings, or set `SCREENSCRAPER_DEVID`,
  `SCREENSCRAPER_DEVPASSWORD`, `SCREENSCRAPER_SSID` and `SCREENSCRAPER_SSPASSWORD`.
  The login is stored unencrypted in the app's data folder.
* Pick the source in Settings (libretro then ScreenScraper, or only one), or per run with
  `romart --source libretro|screenscraper|auto`.
* Arcade sets have short file names, which libretro does not match; ScreenScraper does.

## Playing

* Shaders: pick one in the player bar. EmulatorJS's built-in ones work at once; extra LCD, CRT and scaling
  shaders are downloaded from [libretro/glsl-shaders](https://github.com/libretro/glsl-shaders) on first use.

* **Autosave** can be turned off in Settings or the play bar, per device. It controls the auto state only;
  in-game saves still upload, and slots still work.
* **Resume** loads the auto state. If the in-game save is newer, the game starts from boot instead.
* In-game saves upload every 10 s when they change; the auto state every 2 minutes, on **Back** and when the tab hides.
  Closing a tab can lose the last few seconds, so leave with **Back**.
* **Save / Load** use the chosen slot. Keys: F2 save, F4 load, F8 fast forward. Gamepads and touch controls work;
  remap them in the emulator's menu (☰).
* Up to three earlier copies of each save are kept as `.bak1` to `.bak3`.

## Good to know

* One library and one set of saves, shared by everyone who can log in.
* The emulator is downloaded from the npm registry the first time each system is played, checked against pinned
  SHA-512 hashes and cached in the temp folder, so a redeploy downloads it again.
* Tested: NES, in Chromium with a phone profile, through a local Rconsole. **Other systems are not tested yet**,
  and neither is Render or a real phone.

## Develop

    PYTHONPATH=path/to/rconsole-apps python main.py
    PYTHONPATH=path/to/rconsole-apps python -m unittest discover -s tests
