"""The dashboard's Go Live button: start the gateway, keep it starting at boot, and confirm it
answers. Linux installs a systemd service (the desktop asks for your password once); Windows
starts it in the background and adds it to your Startup folder."""
import getpass
import os
import shutil
import socket
import subprocess
import sys
import time

import rofgate_config as rc

UNIT = "/etc/systemd/system/rofgate.service"
SCRIPT = os.path.join(rc.HERE, "bbs_gateway.py")


def lan_ip():
    """This computer's address on the home network (nothing is actually sent)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "this computer's address"


def answering(port, seconds=8):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            socket.create_connection(("127.0.0.1", port), 1).close()
            return True
        except OSError:
            time.sleep(0.5)
    return False


def unit_text():
    python = sys.executable or shutil.which("python3")
    return ("[Unit]\nDescription=RoFGate BBS gateway\nAfter=network-online.target\n"
            "Wants=network-online.target\n\n[Service]\n"
            f"User={getpass.getuser()}\nWorkingDirectory={rc.HERE}\n"
            f'ExecStart={python} "{SCRIPT}" --config "{rc.TARGET}"\n'
            # lets an ordinary user listen on port 23
            "AmbientCapabilities=CAP_NET_BIND_SERVICE\nRestart=on-failure\n\n"
            "[Install]\nWantedBy=multi-user.target\n")


def go_live_linux(port):
    """(worked, lines to show)."""
    if os.path.exists(UNIT):
        with open(UNIT, encoding="utf-8", errors="replace") as f:
            if f.read() != unit_text():             # never overwrite one somebody set up
                return False, ["RoFGate is already set up as a service on this computer, with "
                               f"different settings, so nothing was changed ({UNIT}).",
                               "Your saved settings are used after: sudo systemctl restart rofgate"]
    manual = ["To do it by hand, open a terminal and run:",
              f"sudo python3 \"{os.path.join(rc.HERE, 'rofgate_live.py')}\" --install"]
    if not shutil.which("systemctl") or not shutil.which("pkexec"):
        return False, ["This system cannot ask for your password from here."] + manual
    command = ('printf %s "$1" > "$2" && systemctl daemon-reload && systemctl enable rofgate '
               "&& systemctl restart rofgate")
    done = subprocess.run(["pkexec", "sh", "-c", command, "sh", unit_text(), UNIT], check=False)
    if done.returncode != 0:
        return False, ["The password box was closed or the install failed. Nothing is live yet. "
                       "Click Go Live to try again."] + manual
    time.sleep(2)                                   # a port already in use shows up by now
    active = subprocess.run(["systemctl", "is-active", "--quiet", "rofgate"], check=False)
    if active.returncode == 0 and answering(port):
        return True, ["RoFGate is running and will start again by itself after a reboot."]
    return False, [f"The service was installed but is not answering on port {port}. Is something "
                   "else using that port? See: journalctl -u rofgate -n 20"]


def go_live_windows(port):
    python = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    pidfile = os.path.join(rc.HERE, "rofgate.pid")
    if os.path.exists(pidfile):                     # restart the one we started before
        with open(pidfile) as f:
            old = f.read().strip()
        if old.isdigit():
            subprocess.run(["taskkill", "/F", "/PID", old, "/FI", "IMAGENAME eq pythonw.exe"],
                           capture_output=True, check=False)
            time.sleep(1)
    if answering(port, seconds=1):
        return False, [f"Something is already using port {port}. Close it, then click Go Live."]
    args = [python, SCRIPT, "--config", rc.TARGET]
    proc = subprocess.Popen(args, cwd=rc.HERE, close_fds=True,
                            creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
    with open(pidfile, "w") as f:
        f.write(str(proc.pid))
    if not answering(port):
        return False, [f"It started but is not answering on port {port}. See rofgate.log in "
                       f"{rc.HERE}."]
    startup = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu",
                           "Programs", "Startup")
    if os.path.isdir(startup):
        with open(os.path.join(startup, "RoFGate.cmd"), "w") as f:
            f.write(f'@start "" /d "{rc.HERE}" "{python}" "{SCRIPT}" --config "{rc.TARGET}"\n')
    return True, ["RoFGate is running and will start again when you sign in.",
                  "If Windows asks about the firewall, choose Allow."]


def go_live():
    settings, _boards = rc.read()
    port = int(settings.get("LISTEN_PORT") or 23)
    worked, lines = (go_live_windows if os.name == "nt" else go_live_linux)(port)
    return worked, lines, port


if __name__ == "__main__" and "--install" in sys.argv:   # the by-hand route, under sudo
    user = os.environ.get("SUDO_USER")
    if os.name == "nt" or not user:
        sys.exit("Run it with sudo, as the user who owns RoFGate.")
    getpass.getuser = lambda: user
    if os.path.exists(UNIT):
        with open(UNIT, encoding="utf-8", errors="replace") as f:
            if f.read() != unit_text():
                sys.exit(f"{UNIT} already exists and is different. Nothing was changed.")
    with open(UNIT, "w", encoding="utf-8") as f:
        f.write(unit_text())
    for step in (["daemon-reload"], ["enable", "rofgate"], ["restart", "rofgate"]):
        subprocess.run(["systemctl"] + step, check=True)
    print("RoFGate is live: ready for calls.")
