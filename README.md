# RoFGate

**RoFGate** is a telnet front door for a group of C-Net BBSes. One listener
(e.g. `call.rofbbs.com:23`) menus callers into several boards and renders the
menu correctly for whatever terminal calls in — PC/ANSI or Commodore/PETSCII.

It began as a fork of [serverhand/BBS-Gateway](https://github.com/serverhand/BBS-Gateway)
(Python/asyncio) and adds Commodore-terminal auto-detection, a live PETSCII↔ANSI
transcoder, and a port-23 anti-scanner layer.

## Features

- **Terminal auto-detect** (telnet `TTYPE`): ANSI terminals get an **80-column
  CP437 color lightbar** with arrow-key navigation; silent/Commodore terminals
  get a **40-column PETSCII (CBM-color) menu**.
- **Native PETSCII for ANSI callers via the SyncTERM ScreenMode APC:** for a
  PETSCII-only board, an ANSI caller whose terminal supports SyncTERM's screen-mode
  negotiation (SyncTERM 2.0+) is switched into **native PETSCII C64 mode on the fly**
  (`ESC _ SyncTERM:ScreenMode;30 ESC \`) and gets the board's raw bytes — a
  **pixel-perfect** C64 screen with no manual terminal change. (SyncTERM's PETSCII mode
  can't be switched back to ANSI mid-session, so on leaving such a board the gateway logs
  the caller off with a two-line, 40-column goodbye held for a few seconds; a reconnect starts
  fresh in ANSI.)
- **Live PETSCII→ANSI transcode fallback** for terminals that don't answer the APC:
  the gateway answers the board's terminal-detect as a Commodore terminal and converts
  its PETSCII color/graphics stream to ANSI/CP437. The glyph mapping uses SyncTERM's
  authoritative PETSCII→Unicode tables reduced to the nearest CP437. Native Commodore
  terminals (e.g. RGTerm in C64 mode) get the raw PETSCII passthrough. Typed letters follow the
  board's charset, so capitals arrive as capitals, and PETSCII line pieces and corners are drawn
  as CP437 lines.
- **CHOICE boards** (e.g. C-Net 128) show their own `[INST/DEL]=Commodore / [ESC]=ANSI`
  prompt; the gateway forwards the board's full opening screen and the caller picks.
  **DEL** → native PETSCII via the ScreenMode APC (the same pixel-perfect path as the C64
  board, transcode fallback otherwise); **ESC** → native ANSI passthrough, except that the
  board's bare form-feed clear (`$0C`, ignored by many terminals) is sent as `ESC[2J ESC[H`.
- **Three display modes** for the ANSI menu: `LIGHTBAR` (self-contained color
  frame), `BOTH` (your own `gateway.ans` art + a live navigable overlay), or
  `ANSI_HOTKEY` (your art + a hotkey prompt).
- **Anti-scanner defense on port 23**: a terminal gate that drops non-terminal
  probes (HTTP/TLS/SSH/binary), per-IP rate limiting, a login-bounce detector, and
  allow/deny lists. Designed to pair with fail2ban (tail `rofgate.log`).
- **Optional human CAPTCHA before the menu** (`BOTCHECK`): the caller must type a
  short random code to proceed, which stops low-and-slow menu-scraper bots that pass
  the terminal gate but never interact. Centered to 40 columns (ANSI + PETSCII), with
  allowlisted IPs exempt and failures ban-logged for fail2ban.

## Quick start

Python 3.9 or newer, nothing else to install. Get the files with
`git clone https://github.com/SpitfireTN/RoFGate.git` (or download the ZIP and unpack it).

| | Install |
|---|---|
| **Linux** | open a terminal in the folder and run `bash install.sh` |
| **Windows** (new, not yet tried on a real PC) | double-click `install.bat` |

The installer puts two icons on your desktop:

- **RoFGate Dashboard** opens a page in your web browser (only your own computer can reach it)
  to set up your BBS name, CAPTCHA name, boards and color theme (Fire, Ice or Mystic), and to
  change them or remove boards later. **Go Live** at the bottom puts the gateway on the air and
  keeps it starting at boot.
- **RoFGate Start** runs the gateway.

On a server with no desktop, run `python3 setup_rofgate.py` for the same questions in the
terminal, then `python3 bbs_gateway.py` (port 23 needs `sudo`). The setup can also write a
systemd service file. Every setting is documented in `gateway.cfg.example`.

On Windows, SSH boards need the optional `asyncssh` add-on (`py -m pip install asyncssh`).

## Where the PETSCII translation lives — help wanted

The Commodore rendering is the most interesting part and the area most open to
improvement. If you want to help, start here:

- **`petscii_tables.py`** — the PETSCII→Unicode/CP437 glyph tables (uppercase/graphics
  and lowercase/text sets) plus the C64 color palette used by the transcoder.
- **`PetsciiToAnsi`** (class in `bbs_gateway.py`) — the live byte-stream transcoder:
  handles charset switches (`$0E`/`$8E`), color control codes, reverse video,
  cursor moves, and glyph fallbacks to CP437. This is the **80-column** ANSI side.
- **`render_petscii_menu()`** (in `bbs_gateway.py`) — the **40-column** CBM-color
  menu drawn for native Commodore callers (ASCII→PETSCII case translation, CR line
  ends, CBM color bytes).

Known rough edges / good first contributions:
- PETSCII→ANSI glyph fidelity for graphics-charset characters that have no exact
  CP437 equivalent (current behavior falls back to the nearest glyph).
- 40-column PETSCII layout polish and color accuracy across terminals
  (SyncTERM's C64 mode, RGTerm, CGTerm, etc.).
- Round-tripping color/reverse-video state cleanly between the two column widths.

Issues and pull requests welcome.

## Credits & license

- Upstream: [serverhand/BBS-Gateway](https://github.com/serverhand/BBS-Gateway).
- RoFGate additions by SpitfireTN (Reign of Fire BBS).
- MIT license — see [LICENSE](LICENSE).
