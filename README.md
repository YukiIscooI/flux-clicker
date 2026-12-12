# Flux

A fast autoclicker for Windows 10/11 and Linux with a clean, animated interface, global hotkeys, hold to click and a macro recorder.

![Flux](docs/screenshot.png)

## Features

* Accurate timing from 0.1 up to 1000 clicks per second, with optional randomization and adjustable press duration
* Left, right or middle button, single or double clicks, optional click limit
* Toggle hotkey (F6 by default) and hold to click (Mouse Forward by default, just hold your side button and it clicks)
* Emergency stop key (F8) that kills the clicker and every running macro
* Hotkeys can be any key, key combo or extra mouse button (Mouse Back, Mouse Forward, Middle)
* Option to block the trigger button so Mouse Forward doesn't also go forward in your browser
* Macro recorder: record keys and clicks with their timing, then edit, reorder and bind them to a hotkey
* Macros can run once, loop while the trigger is held, or toggle on and off
* Live CPS gauge and graph, session and all time click counters
* Small floating status pill while clicking, always on top option, several accent colours
* Settings are saved automatically

## Download

Grab the latest build from the [Releases](../../releases) page:

* `Flux-windows.exe` for Windows 10 and 11
* `Flux-linux` for Linux (run `chmod +x Flux-linux` first)

## Run from source

Needs Python 3.10 or newer.

```bash
git clone https://github.com/YukiIscooI/flux-clicker.git
cd flux-clicker
pip install -r requirements.txt
python main.py
```

## Linux setup

On Linux Flux reads hotkeys straight from `/dev/input` and clicks through a virtual `uinput` device. That works on both Wayland and X11, but your user needs access to those devices. Run this once and log out and back in:

```bash
./scripts/linux-setup.sh
```

It loads the `uinput` module, adds a udev rule for it and adds you to the `input` group. Keep in mind that anything running as your user can then read keyboard input, which is how every global hotkey tool on Wayland works.

Without that access Flux falls back to X11, which still works on Xorg sessions but on Wayland only reaches XWayland apps.

## Default controls

* Toggle clicking: **F6**
* Hold to click: **Mouse Forward** (side button)
* Emergency stop: **F8**
* Demo macro (double tap): **Mouse Back**

Change any of them on the Hotkeys page. Click a binding and press the key or mouse button you want, right click it to clear, Esc to cancel.

When you start the clicker from the big button in the app there is a 3 second countdown so you can move your cursor where you want it.

## Macros

1. Open the Macros page and hit **New macro**
2. Press **Record**, do your clicks and key presses, then press **Stop recording**
3. Tweak steps if you want (change waits, swap keys, reorder, delete)
4. Pick a trigger and a mode: Once, While held or Toggle loop

![Macros](docs/macros.png)

## Building

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name Flux --collect-submodules pynput main.py
```

The binary ends up in `dist/`. Pushing a tag like `v1.0.1` makes GitHub Actions build Windows and Linux binaries and attach them to a release.

## Config location

* Windows: `%APPDATA%\flux-clicker\config.json`
* Linux: `~/.config/flux-clicker/config.json`

## License

MIT
