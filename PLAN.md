# ra-app-retroemu: plan and layout

Built as described here, with differences listed in the README (3DS not runnable yet; emulator files come from npm).

## Emulator choice
EmulatorJS only (RetroArch cores in WebAssembly). It has JavaScript hooks for saves and states,
touch controls, gamepad and key remapping. RetroArch Web brings its own menu and browser file
system, so wiring it to server saves is far more work. Pin a stable version (4.2.3 or newer).

The server only stores files. All emulation runs in the player's browser.

## Folders (in /home/apps/retroemu/data, shared with the file manager)
    games/
      gb/  Tetris.gb
           saves/Tetris.srm
           states/Tetris.1.state  Tetris.auto.state
           covers/Tetris.png          (optional)
      gbc/ gba/ nes/ fds/ snes/ n64/ nds/ vb/ 3ds/
      sms/ gg/ genesis/ segacd/ 32x/ saturn/
      psx/ psp/ 3do/ arcade/
      atari2600/ atari5200/ atari7800/ lynx/ jaguar/
      coleco/ c64/ amiga/
      bios/
      README.txt
Created on first start; never overwritten.

Support levels: 8 and 16-bit, GBA and PS1 are light. N64, NDS, PSP, Saturn, 3DO need a good device;
some need BIOS. 3DS is experimental (nightly core, needs browser threads). Exact system list is
checked against the pinned release while building. No PS2, GameCube, Wii or Switch.

## Screens

### Library (phone)
    +----------------------------+
    | Retro            [search]  |
    | [All][GBA][SNES][PS1] >>   |
    | Continue playing           |
    | [cover] [cover] [cover] >  |
    | All games                  |
    | +------+  +------+         |
    | |cover |  |cover |         |
    | +------+  +------+         |
    | Name      Name             |
    | GBA       SNES             |
    |            [ + Add games ] |
    +----------------------------+
Desktop: systems in a left sidebar with game counts, 4 to 6 covers per row, arrows + Enter to pick.

### Game sheet (tap a game)
    | Name, system, size         |
    | [ Resume ]                 |
    | [ Start from boot ]        |
    | States: auto, 1, 2, 3      |
    | Download save / Delete     |

### Add games
    | System: [ GBA v ]          |
    | [ Choose files ] (progress)|
    | Or copy in the file manager|
    | to games/gba, then Rescan  |
Empty library shows this screen. A wrong extension is explained, not silently hidden.

### Play, portrait                ### Play, landscape
    | < Back   Name    ... |      |  L                       R  |
    |     game screen      |      | d-pad  [ game screen ]  ABXY|
    |  L                R  |      |        select  start        |
    |  d-pad        X      |      Top bar hides; tap the screen
    |             Y   A    |      corner to bring it back.
    |               B      |
    |    select  start     |
    | Save  Load  Fast  Full|

## Controls
Touch: EmulatorJS virtual pad per system, with opacity, size and vibration settings.
Keyboard: remappable; F2 save state, F4 load, Space fast-forward, Esc menu.
Gamepad: detected automatically. NDS and 3DS: touch screen, layout switch.

## Saving
- On start: download ROM, then in-game save, then the auto state (if Resume).
- In-game save: checked every 10 s, uploaded when changed.
- Auto state: every 2 minutes, on Back, and when the tab is hidden (best effort).
- Manual slots 1-3, from the bar or the EmulatorJS menu.
- The last 3 versions of each save are kept. A newer save from another device asks first.
- A small "Saved" / "Not saved, retrying" indicator.

## App structure
    metadata.json   web: {"rewrite": false}
    main.py         routes
    library.py      folders, scan, safe paths
    saves.py        saves, states, versions
    emulator.py     fetch pinned EmulatorJS files, verify hashes, cache, serve
    web/            library.html, play.html, app.js, play.js, style.css
    tests/
Emulator files are served by the app, not loaded live from a CDN: the app shares the console's
origin, so a tampered third-party script could reach your terminal.

## Needed in rconsole-ark first (v1.11.0)
1. Proxy must stream. It now holds bodies in memory with a 30 s timeout: large ROMs would fail on 512 MB.
2. Give apps the workspace path, so games/ shows in the file manager.
3. With repo storage on, big ROMs may be placeholders: the app needs a way to fetch them.

## Limits
One shared library and save set for everyone who can log in (the app isn't told who is visiting).
Games are your own dumps; nothing is bundled.

## Build order
1. Console changes  2. Folders + library  3. Player + saves  4. Uploads, controls, polish
5. Test GB, GBA, SNES, PS1 and N64 with homebrew ROMs, then tag.
