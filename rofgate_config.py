"""Reads and writes gateway.cfg for the setup script and the dashboard.

Saving EDITS the file: only the lines that changed are touched, so comments, hand-set keys and
board order survive. The previous version is kept as gateway.cfg.old.
"""
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "gateway.cfg")
EXAMPLE = os.path.join(HERE, "gateway.cfg.example")

THEMES = ("FIRE", "ICE", "MYSTIC")
HOTKEYS = "123456789ABCDEFGH"                      # L, P and Q are the menu's own keys
BOARD_TYPES = (                                    # (gateway charset, what the sysop reads)
    ("", "ANSI / ASCII board (most BBS software)"),
    ("PETSCII", "Commodore 64 board, PETSCII only (C-Net 64)"),
    ("CHOICE", "Board that asks ANSI or Commodore (C-Net 128)"),
    ("AMIGA", "C-Net Amiga (ANSI and PETSCII)"),
)
# (key, label, longest value, default shown when the file has no such line)
FIELDS = (
    ("GATEWAY_TITLE", "BBS name (top of the menus)", 33, "My BBS"),
    ("BBS_NAME", "Name on the CAPTCHA (\"<name>'s CAPTCHA\")", 26, ""),
    ("SYSOP_NAME", "Your handle", 30, "SysOp"),
    ("PUBLIC_HOST", "Public address callers use", 60, ""),
    ("WEBSITE", "Web site", 45, ""),
    ("DIALUP", "Dial-up number", 28, ""),
    ("SSH_ADDRESS", "SSH login printed on the 40-column menu", 32, ""),
    ("LISTEN_PORT", "Port the gateway listens on", 5, "23"),
)


def read(path=TARGET):
    """(settings, boards) from the file. Boards are dicts that remember their original line."""
    settings, boards = {}, []
    if not os.path.exists(path):
        return settings, boards
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        for raw in f:
            line = raw.strip()
            if not line or line[0] in "#;" or "=" not in line:
                continue
            key, val = (p.strip() for p in line.split("=", 1))
            key = key.upper()
            if key != "BBS":
                settings[key] = val
                continue
            p = [x.strip() for x in val.split("|")]
            if len(p) >= 4:
                p += [""] * (7 - len(p))
                boards.append({"hotkey": p[0].upper(), "name": p[1], "host": p[2], "port": p[3],
                               "mode": p[4].upper() or "EXTERNAL", "desc": p[5],
                               "charset": p[6].upper(), "line": line})
    return settings, boards


def check(settings, boards):
    """Problems a sysop has to fix before saving, as readable sentences."""
    problems = []
    limits = {k: (label, n) for k, label, n, _d in FIELDS}
    for key, value in settings.items():
        if key in limits:
            label, longest = limits[key]
            if "|" in value or "\n" in value or "\r" in value:
                problems.append(f"{label}: the | character and line breaks are not allowed.")
            if len(value) > longest:
                problems.append(f"{label}: keep it to {longest} characters.")
    if "GATEWAY_TITLE" in settings and not settings["GATEWAY_TITLE"]:
        problems.append("Your BBS needs a name.")
    port = settings.get("LISTEN_PORT")
    if port is not None and not (port.isdigit() and 0 < int(port) < 65536):
        problems.append("The listening port is a number from 1 to 65535.")
    seen = set()
    for n, b in enumerate(boards, 1):
        if not b["name"] or not b["host"]:
            problems.append(f"Board {n} needs a name and an address.")
        if any(c in b[k] for k in ("name", "host", "desc") for c in "|\r\n"):
            problems.append(f"Board {n}: the | character and line breaks are not allowed.")
        if not (str(b["port"]).isdigit() and 0 < int(b["port"]) < 65536):
            problems.append(f"Board {n}: the port is a number from 1 to 65535.")
        if b["hotkey"] in seen or b["hotkey"] in ("L", "P", "Q"):
            problems.append(f"Board {n}: menu key {b['hotkey']} is taken.")
        seen.add(b["hotkey"])
    return problems


def next_hotkey(boards):
    used = {b["hotkey"] for b in boards}
    return next((k for k in HOTKEYS if k not in used), "")


def board_line(b):
    line = (f"BBS = {b['hotkey']} | {b['name']} | {b['host']} | {b['port']} | {b['mode']}"
            f" | {b.get('desc') or b['name']}")
    return line + (f" | {b['charset']}" if b.get("charset") else "")


def save(settings, boards, path=TARGET):
    """Write the changes. Starts from gateway.cfg.example when there is no gateway.cfg yet."""
    first = not os.path.exists(path)
    with open(EXAMPLE if first else path, encoding="utf-8", errors="surrogateescape",
              newline="") as f:
        text = f.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    old_settings, old_boards = ({}, []) if first else read(path)

    for key, value in settings.items():
        if not first and old_settings.get(key, None) == value:
            continue
        pattern = re.compile(rf"(?mi)^[ \t]*{key}[ \t]*=[^\r\n]*")
        line = f"{key} = {value}".rstrip()
        if pattern.search(text):
            text = pattern.sub(lambda _m: line, text)
        elif value:
            text = text.rstrip("\r\n") + nl + line + nl

    if first or [b.get("line") or board_line(b) for b in boards] != [b["line"] for b in old_boards] \
            or any(board_line(b) != board_line(o) for b, o in zip(boards, old_boards)):
        keep = {b["line"]: b for b in old_boards}
        lines = []
        for b in boards:
            original = keep.get(b.get("line"))
            unchanged = original is not None and board_line(original) == board_line(b)
            lines.append(b["line"] if unchanged else board_line(b))
        existing = re.compile(r"(?mi)^[ \t]*BBS[ \t]*=[^\r\n]*(?:\r?\n|$)")
        found = list(existing.finditer(text))
        block = "".join(line + nl for line in lines)
        if found:
            start = found[0].start()
            text = text[:start] + block + existing.sub("", text[start:])
        else:
            text = text.rstrip("\r\n") + nl + block

    if os.path.exists(path):
        shutil.copy2(path, path + ".old")
    tmp = path + ".new"
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(text)
    if os.path.exists(path):
        shutil.copymode(path, tmp)
    os.replace(tmp, path)                          # the running gateway never sees half a file
    for base in ("allowlist.txt", "denylist.txt"):
        dest = os.path.join(os.path.dirname(path), base)
        if not os.path.exists(dest):
            open(dest, "w").close()
