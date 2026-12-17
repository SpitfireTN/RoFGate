#!/usr/bin/env python3
"""Start the gateway from the "RoFGate Start" icon and keep the window open afterwards."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rofgate_config as rc  # noqa: E402


def main():
    if not os.path.exists(rc.TARGET):
        print("No settings yet. Open the RoFGate Dashboard first, fill it in and Save.")
        return
    settings, _boards = rc.read()
    port = int(settings.get("LISTEN_PORT") or 23)
    command = [sys.executable.replace("pythonw.exe", "python.exe"),
               os.path.join(HERE, "bbs_gateway.py"), "--config", rc.TARGET]
    if os.name != "nt":
        if subprocess.run(["systemctl", "is-active", "--quiet", "rofgate"], check=False).returncode == 0:
            print("RoFGate is already running as a service.\nRestart it with: sudo systemctl restart rofgate")
            return
        if port < 1024 and os.geteuid() != 0:
            print(f"Port {port} needs your password.")
            command = ["sudo"] + command
    print(f"Starting RoFGate on port {port}. Close this window (or Ctrl+C) to stop it.\n")
    subprocess.run(command, check=False)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    input("\nRoFGate has stopped. Press Enter to close.")
