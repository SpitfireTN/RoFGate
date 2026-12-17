#!/usr/bin/env python3
"""RoFGate dashboard: set up and edit gateway.cfg in your web browser.

Served only to this computer (127.0.0.1), and only to the browser holding the one-time key in
the address it opens. With no browser it falls back to the text setup (setup_rofgate.py).
Needs nothing but Python 3.
"""
import html
import os
import secrets
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rofgate_config as rc  # noqa: E402
import rofgate_live as live  # noqa: E402

KEY = secrets.token_urlsafe(24)
IDLE_LIMIT = 3600                                  # close by itself after an hour unused
last_used = time.time()

COLORS = {"FIRE": ("#2a0d00", "#ff5a1f", "#ffd23f"), "ICE": ("#04132b", "#2f8cff", "#7ff3ff"),
          "MYSTIC": ("#1b0730", "#b455ff", "#7dff9b")}

PAGE = """<!doctype html><meta charset="utf-8"><title>RoFGate Dashboard</title>
<style>
body{{margin:0;font:16px system-ui,Segoe UI,sans-serif;background:{bg};color:#f4f4f4}}
main{{max-width:820px;margin:0 auto;padding:20px}}
h1{{color:{a};margin:0 0 4px}} h2{{color:{b};border-bottom:2px solid {a};padding-bottom:4px}}
label{{display:block;margin:10px 0 3px}} input,select{{font:inherit;padding:6px;border-radius:5px;
border:1px solid {a};background:#111;color:#fff;box-sizing:border-box;width:100%}}
input[type=checkbox]{{width:auto}} .board{{display:grid;grid-template-columns:2fr 2fr 80px;gap:8px;
border:1px solid {a};border-radius:8px;padding:10px;margin:10px 0}} .wide{{grid-column:1/-1}}
button{{font:inherit;font-weight:bold;padding:10px 20px;border:0;border-radius:6px;cursor:pointer;
background:{a};color:#000;margin:14px 8px 0 0}} .quiet{{background:#444;color:#fff}}
.msg{{border:2px solid {b};border-radius:8px;padding:10px 14px;margin:14px 0}}
dialog{{background:{bg};color:#f4f4f4;border:3px solid {a};border-radius:12px;max-width:460px;padding:8px 22px 22px}}
dialog::backdrop{{background:rgba(0,0,0,.7)}}
</style><main><h1>RoFGate Dashboard</h1><div>{where}</div>{message}
<form id="settings" method="post" action="/save?key={key}">
<h2>Your BBS</h2>{fields}
<label>Color theme</label><select name="THEME">{themes}</select>
<label><input type="checkbox" name="BOTCHECK" {captcha}> Callers must pass the CAPTCHA</label>
<h2>Boards</h2><div>Tick Remove and press Save to take a board off the menu. Fill the last
block to add one.</div>{boards}
<button>Save</button>
<h2>Go Live</h2><div>When your settings and boards are right, put the gateway on the air.</div>
<button type="button" onclick="ask()">Go Live</button></form>
<dialog id="golive">
<div id="question"><h2>Ready to go live?</h2><p><b>Are all your board ports forwarded to port {port}?</b></p>
<button type="button" onclick="yes()">Yes</button>
<button type="button" class="quiet" onclick="no()">No</button></div>
<div id="howto" hidden><h2>Forward your ports first</h2>
<p>In your router's port forwarding, send each of these outside ports to <b>{ip}</b>, port <b>{port}</b>:</p>
<p><b>{forward}</b></p><p>That way every caller passes through RoFGate. When that is done, click
<b>Go Live</b> again.</p><button type="button" class="quiet" onclick="shut()">Close</button></div>
<div id="wait" hidden><h2>Going live...</h2><p>Your computer may ask for your password.</p></div>
</dialog>
<script>
const box=document.getElementById("golive"), form=document.getElementById("settings");
const part=id=>["question","howto","wait"].forEach(p=>document.getElementById(p).hidden=(p!==id));
function ask(){{part("question"); box.showModal();}}
function no(){{part("howto");}}
function shut(){{box.close();}}
function yes(){{part("wait"); form.action="/golive?key={key}"; form.submit();}}
</script>
<form method="post" action="/quit?key={key}"><button class="quiet">Close dashboard</button></form>
<p>Menu, boards and theme apply to the next caller. A new port or a CAPTCHA change needs the
gateway restarted.</p>
<p>Powered by RoFGate :: www.rofbbs.com</p></main>"""


def esc(value):
    return html.escape(str(value), quote=True)


def board_block(i, b, is_new=False):
    types = "".join(f'<option value="{esc(c)}"{" selected" if c == b["charset"] else ""}>{esc(t)}'
                    "</option>" for c, t in rc.BOARD_TYPES)
    modes = "".join(f'<option value="{v}"{" selected" if v == b["mode"] else ""}>{t}</option>'
                    for v, t in (("EXTERNAL", "A telnet server"),
                                 ("LOCAL", "tcpser or another emulated modem")))
    title = "Add a board" if is_new else f"Menu key {esc(b['hotkey'])}"
    remove = "" if is_new else f'<label><input type="checkbox" name="remove{i}"> Remove</label>'
    return (f'<div class="board"><b class="wide">{title}</b>'
            f'<div><label>Name</label><input name="name{i}" maxlength="30" value="{esc(b["name"])}"></div>'
            f'<div><label>Address</label><input name="host{i}" value="{esc(b["host"])}"></div>'
            f'<div><label>Port</label><input name="port{i}" value="{esc(b["port"])}"></div>'
            f'<div class="wide"><label>Board type</label><select name="charset{i}">{types}</select></div>'
            f'<div class="wide"><label>Reached through</label><select name="mode{i}">{modes}</select></div>'
            f"{remove}</div>")


def page(message="", settings=None, boards=None):
    file_settings, file_boards = rc.read()
    settings = file_settings if settings is None else settings
    boards = file_boards if boards is None else boards
    exists = os.path.exists(rc.TARGET)
    theme = settings.get("THEME", "FIRE").upper()
    theme = theme if theme in rc.THEMES else "FIRE"
    bg, a, b = COLORS[theme]
    fields = "".join(
        f'<label>{esc(label)}</label><input name="{key}" maxlength="{longest}" '
        f'value="{esc(settings.get(key, "" if exists else default))}">'
        for key, label, longest, default in rc.FIELDS)
    blocks = "".join(board_block(i, board) for i, board in enumerate(boards))
    blank = {"hotkey": "", "name": "", "host": "", "port": "", "mode": "EXTERNAL", "charset": ""}
    blocks += board_block("new", blank, is_new=True)
    on = settings.get("BOTCHECK", "TRUE").upper() in ("TRUE", "YES", "1", "ON")
    note = f'<div class="msg">{message}</div>' if message else ""
    port = settings.get("LISTEN_PORT") or "23"
    ports = sorted({str(x["port"]) for x in boards if str(x["port"]).isdigit()} | {port}, key=int)
    return PAGE.format(
        port=esc(port), ip=esc(live.lan_ip()), forward=esc(", ".join(ports)),
        bg=bg, a=a, b=b, key=KEY, message=note, fields=fields, boards=blocks,
        where=esc(rc.TARGET) + ("" if exists else " (not created yet: fill this in and Save)"),
        themes="".join(f'<option{" selected" if t == theme else ""}>{t}</option>' for t in rc.THEMES),
        captcha="checked" if on else "")


def apply(form, go=False):
    """Turn the submitted form into a save (and Go Live). Returns the page to show."""
    one = lambda name: form.get(name, [""])[0].strip()
    old_settings, old_boards = rc.read()
    exists = os.path.exists(rc.TARGET)
    settings = {}
    for key, _label, _longest, default in rc.FIELDS:
        value = one(key)
        if exists and key not in old_settings and not value:
            continue                               # leave a key the file never had
        settings[key] = value
    theme = one("THEME") if one("THEME") in rc.THEMES else "FIRE"
    if not exists or theme != old_settings.get("THEME", "FIRE").upper():
        settings["THEME"] = theme                  # FIRE is the default: no line needed
    if not exists and not settings.get("BBS_NAME"):
        settings["BBS_NAME"] = settings.get("GATEWAY_TITLE", "")[:26]
    on = "BOTCHECK" in form
    was = old_settings.get("BOTCHECK", "").upper() in ("TRUE", "YES", "1", "ON")
    if not exists or on != was:
        settings["BOTCHECK"] = "TRUE" if on else "FALSE"

    boards = []
    for i, old in enumerate(old_boards):
        if f"remove{i}" in form:
            continue
        b = dict(old, name=one(f"name{i}"), host=one(f"host{i}"), port=one(f"port{i}"),
                 mode=one(f"mode{i}") or old["mode"], charset=one(f"charset{i}"))
        if old["desc"] == old["name"]:
            b["desc"] = b["name"]
        boards.append(b)
    if one("namenew") or one("hostnew"):
        boards.append({"hotkey": rc.next_hotkey(boards), "name": one("namenew"),
                       "host": one("hostnew"), "port": one("portnew"), "mode": one("modenew"),
                       "charset": one("charsetnew"), "desc": ""})

    problems = rc.check(settings, boards)
    if not boards:
        problems.append("Add at least one board.")
    if problems:
        return page("<br>".join(esc(p) for p in problems), dict(old_settings, **settings), boards)
    menu_rows = str(max(4, min(10, len(boards))))
    if not exists or len(boards) != len(old_boards):
        settings["MENU_ROWS"] = menu_rows
    rc.save(settings, boards)
    if go:
        worked, lines, port = live.go_live()
        head = "&#10004; READY FOR CALLS" if worked else "Not live yet"
        if worked:
            lines.append(f"Callers reach you on port {port}. Test it from outside your network.")
        return page(f"<h2>{head}</h2>" + "<br>".join(esc(x) for x in lines))
    return page("Saved." + (" The previous version is in gateway.cfg.old." if exists else
                            " Now start the gateway with the RoFGate Start icon."))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _allowed(self):
        global last_used
        url = urlsplit(self.path)
        port = self.server.server_address[1]
        host_ok = self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")
        key = parse_qs(url.query).get("key", [""])[0]
        if not (host_ok and secrets.compare_digest(key.encode(), KEY.encode())):
            self.send_error(403)
            return None
        last_used = time.time()
        return url.path

    def _send(self, body):
        data = body.encode("utf-8", errors="replace")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self._allowed() == "/":
            self._send(page())

    def do_POST(self):
        path = self._allowed()
        if path is None:
            return
        length = min(int(self.headers.get("Content-Length") or 0), 100_000)
        form = parse_qs(self.rfile.read(length).decode("utf-8", errors="replace"),
                        keep_blank_values=True)
        if path in ("/save", "/golive"):
            try:
                self._send(apply(form, go=path == "/golive"))
            except OSError as exc:
                self._send(page(esc(f"Could not save: {exc}")))
        elif path == "/quit":
            self._send("<!doctype html><p>Dashboard closed. You can close this tab.</p>")
            threading.Thread(target=self.server.shutdown, daemon=True).start()
        else:
            self.send_error(404)


def has_browser():
    try:
        webbrowser.get()
        return True
    except webbrowser.Error:
        return False


def text_setup():
    import setup_rofgate
    setup_rofgate.main()
    input("\nPress Enter to close.")


def main():
    headless = "--serve-only" in sys.argv          # for use over an SSH tunnel
    if "--text" in sys.argv or (not headless and not has_browser()):
        return text_setup()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{server.server_address[1]}/?key={KEY}"
    print(f"RoFGate dashboard: {url}\nClose it from the page, or press Ctrl+C.", flush=True)

    def idle_watch():
        while time.time() - last_used < IDLE_LIMIT:
            time.sleep(30)
        server.shutdown()

    threading.Thread(target=idle_watch, daemon=True).start()
    if not headless:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
