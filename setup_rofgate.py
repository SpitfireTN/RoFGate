#!/usr/bin/env python3
"""RoFGate setup: asks about your BBS and your boards, then writes gateway.cfg.

    python3 setup_rofgate.py                 (Windows: py setup_rofgate.py)

It fills in gateway.cfg.example, so every other setting keeps its documented default and
you can edit any of it by hand afterwards. Needs nothing but Python 3.
"""
import getpass
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLE = os.path.join(HERE, "gateway.cfg.example")
TARGET = os.path.join(HERE, "gateway.cfg")

# menu number -> (what the sysop sees, gateway charset)
BOARD_TYPES = {
    "1": ("ANSI / ASCII board (most BBS software)", ""),
    "2": ("Commodore 64 board, PETSCII only (C-Net 64)", "PETSCII"),
    "3": ("Board that asks ANSI or Commodore itself (C-Net 128)", "CHOICE"),
    "4": ("C-Net Amiga (ANSI and PETSCII)", "AMIGA"),
}


THEMES = {"1": "FIRE", "2": "ICE", "3": "MYSTIC"}


def clean(text):
    """Characters the config file or the screens would treat as commands."""
    return re.sub(r"\s+", " ", text.replace("|", " ").replace("=", "-")).strip()


def ask(prompt, default="", max_len=0, required=False):
    while True:
        hint = f" [{default}]" if default else ""
        answer = clean(input(f"{prompt}{hint}: ")) or default
        if required and not answer:
            print("  This one is needed.")
        elif max_len and len(answer) > max_len:
            print(f"  Please keep it to {max_len} characters ({len(answer)} typed).")
        else:
            return answer


def ask_yes(prompt, default=True):
    answer = input(f"{prompt} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
    return default if not answer else answer.startswith("y")


def ask_port(prompt, default):
    while True:
        answer = ask(prompt, str(default))
        if answer.isdigit() and 0 < int(answer) < 65536:
            return int(answer)
        print("  A port is a number from 1 to 65535.")


def ask_boards():
    boards = []
    hotkeys = "123456789ABCDEFGH"            # L, P and Q are the menu's own keys
    print("\nNow your boards, one at a time. Leave the name empty when you are done.")
    while len(boards) < len(hotkeys):
        print(f"\nBoard {len(boards) + 1}")
        name = ask("  Name on the menu", max_len=30, required=not boards)
        if not name:
            break
        host = ask("  Address (IP or host name; 127.0.0.1 = this computer)", "127.0.0.1").replace(" ", "")
        port = ask_port("  Port", 6400)
        for number, (label, _charset) in BOARD_TYPES.items():
            print(f"    {number}. {label}")
        kind = ""
        while kind not in BOARD_TYPES:
            kind = ask("  Board type", "1")
        raw = ask_yes("  Is it behind tcpser or another emulated modem?", kind in ("2", "3"))
        boards.append((hotkeys[len(boards)], name, host, port, "LOCAL" if raw else "EXTERNAL",
                       BOARD_TYPES[kind][1]))
    return boards


def set_key(text, key, value):
    """Replace the KEY = line of the example, keeping everything around it."""
    new, count = re.subn(rf"(?m)^{key} *=.*$", lambda _m: f"{key} = {value}".rstrip(), text)
    if count != 1:
        raise SystemExit(f"gateway.cfg.example should have exactly one '{key} =' line, found {count}.")
    return new


def write_service():
    """Write rofgate.service beside the program; installing it is left to the sysop (sudo)."""
    path = os.path.join(HERE, "rofgate.service")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("[Unit]\nDescription=RoFGate BBS gateway\nAfter=network-online.target\n"
                "Wants=network-online.target\n\n[Service]\n"
                f"User={getpass.getuser()}\nWorkingDirectory={HERE}\n"
                f'ExecStart={sys.executable} "{os.path.join(HERE, "bbs_gateway.py")}" '
                f'--config "{TARGET}"\n'
                # lets an ordinary user listen on port 23
                "AmbientCapabilities=CAP_NET_BIND_SERVICE\nRestart=on-failure\n\n"
                "[Install]\nWantedBy=multi-user.target\n")
    print("Wrote rofgate.service. To install and start it:")
    print(f'  sudo cp "{path}" /etc/systemd/system/')
    print("  sudo systemctl daemon-reload && sudo systemctl enable --now rofgate")


def main():
    if not os.path.exists(EXAMPLE):
        raise SystemExit("gateway.cfg.example is missing; run this from the RoFGate folder.")
    print("RoFGate setup\n=============")
    if os.path.exists(TARGET) and not ask_yes("gateway.cfg already exists. Replace it?", False):
        raise SystemExit("Nothing changed.")

    name = ask("\nYour BBS name (top of the menus)", required=True, max_len=33)
    captcha = ask("Name for the CAPTCHA (\"<name>'s CAPTCHA\")", name if len(name) <= 26 else "",
                  max_len=26, required=True)
    sysop = ask("Your handle", "SysOp")
    public = ask("Public address callers use (blank if none)").replace(" ", "")
    website = ask("Web site (blank if none)", max_len=37).replace(" ", "")
    dialup = ask("Dial-up number (blank if none)", max_len=28)
    ssh = ask("SSH login to print on the 40-column menu (blank if none)", max_len=32)
    port = ask_port("Port the gateway listens on", 23)
    print("\nColors:  1. Fire (red, orange, yellow)\n         2. Ice (blue, cyan)\n"
          "         3. Mystic (purple, green)")
    theme = ""
    while theme not in THEMES:
        theme = ask("Color theme", "1")
    boards = ask_boards()
    captcha_on = ask_yes("\nMake callers pass the CAPTCHA before the menu?", True)

    with open(EXAMPLE, encoding="utf-8") as f:
        text = f.read()
    for key, value in (
        ("GATEWAY_TITLE", name), ("BBS_NAME", captcha), ("SYSOP_NAME", sysop),
        ("THEME", THEMES[theme]),
        ("PUBLIC_HOST", public), ("WEBSITE", website), ("DIALUP", dialup), ("SSH_ADDRESS", ssh),
        ("LISTEN_PORT", port), ("MENU_ROWS", max(4, min(10, len(boards)))),
        ("BOTCHECK", "TRUE" if captcha_on else "FALSE"),
    ):
        text = set_key(text, key, value)

    lines = []
    for hotkey, board, host, bport, mode, charset in boards:
        line = f"BBS = {hotkey} | {board} | {host} | {bport} | {mode} | {board}"
        lines.append(line + (f" | {charset}" if charset else ""))
    text, count = re.subn(r"(?ms)^# >>> boards\n.*?^# <<< boards$",
                          lambda _m: "# >>> boards\n" + "\n".join(lines) + "\n# <<< boards", text)
    if count != 1:
        raise SystemExit("gateway.cfg.example has lost its '# >>> boards' markers.")

    if os.path.exists(TARGET):
        shutil.copy2(TARGET, TARGET + ".old")
        print("\nYour previous settings are saved as gateway.cfg.old")
    with open(TARGET, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    for base in ("allowlist.txt", "denylist.txt"):
        dest = os.path.join(HERE, base)
        if not os.path.exists(dest):
            open(dest, "w").close()

    if sys.platform.startswith("linux") and ask_yes("\nMake a start-at-boot service file (systemd)?", True):
        write_service()
    python = "py" if os.name == "nt" else "python3"
    print(f"\nWrote gateway.cfg with {len(boards)} board(s).")
    print(f"Check it:  {python} bbs_gateway.py --check-config")
    print(f"Start it:  {python} bbs_gateway.py")
    if port < 1024 and os.name != "nt":
        print(f"(Port {port} needs sudo on Linux.)")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nSetup cancelled; nothing was written.")
