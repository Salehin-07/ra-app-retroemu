# RetroEmu (ra-app-retroemu)

Play retro games in your browser from [Rconsole](https://github.com/Salehin-07/rconsole-ark). ROMs, saves and states
stay on your console; emulation runs on your device with [EmulatorJS](https://github.com/EmulatorJS/EmulatorJS) 4.2.3.

## Install

    app install Salehin-07/retroemu

Open `/retroemu/`. Use Rconsole built from `main` after 1.10.0-alpha: on older builds `games/` is hidden inside the
app's data folder, and large ROMs are held in server memory.

## Add games

Press **Add games**, or copy files with the file manager into `games/<system>/` and press **Rescan**.
Only use games you have the right to use.

    games/gba/Name.gba
    games/gba/saves/Name.gba.srm        in-game save
    games/gba/states/Name.gba.1.state   slots 1-3 and auto
    games/gba/covers/Name.png           optional (png or jpg)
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

## Playing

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
