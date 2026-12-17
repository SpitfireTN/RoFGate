#!/usr/bin/env bash
# RoFGate installer for Linux: copies the program to ~/RoFGate and puts two icons on the
# desktop ("RoFGate Dashboard" to set up and edit, "RoFGate Start" to run it).
# Run it again to update; your gateway.cfg is never touched.
set -euo pipefail

SRC=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
APP=${ROFGATE_DIR:-$HOME/RoFGate}

command -v python3 >/dev/null || { echo "Python 3 is needed: sudo apt install python3"; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || { echo "Python 3.9 or newer is needed."; exit 1; }
if [ -d "$APP/.git" ] && [ "$APP" != "$SRC" ]; then
    echo "$APP is a git checkout; not overwriting it. Choose another folder: ROFGATE_DIR=~/somewhere $0"
    exit 1
fi

echo "Installing RoFGate to $APP"
mkdir -p "$APP"
if [ "$APP" != "$SRC" ]; then
    for f in bbs_gateway.py petscii_tables.py rofgate_config.py rofgate_dashboard.py \
             rofgate_start.py setup_rofgate.py rofgate_live.py gateway.cfg.example allowlist.txt.example \
             denylist.txt.example LICENSE README.md rofgate.png; do
        cp "$SRC/$f" "$APP/"
    done
fi

MENU=${XDG_DATA_HOME:-$HOME/.local/share}/applications
DESKTOP=$(command -v xdg-user-dir >/dev/null && xdg-user-dir DESKTOP || true)
[ -n "$DESKTOP" ] && [ "$DESKTOP" != "$HOME" ] || DESKTOP=$HOME/Desktop
mkdir -p "$MENU" "$DESKTOP"

icon() {   # file name, title, script, needs-a-terminal
    cat > "$MENU/$1.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=$2
Comment=Reign of Fire BBS gateway
Exec=python3 "$APP/$3"
Path=$APP
Icon=$APP/rofgate.png
Terminal=$4
Categories=Network;
ENTRY
    cp "$MENU/$1.desktop" "$DESKTOP/$1.desktop"
    chmod +x "$MENU/$1.desktop" "$DESKTOP/$1.desktop"
    gio set "$DESKTOP/$1.desktop" metadata::trusted true 2>/dev/null || true   # GNOME
}
icon rofgate-dashboard "RoFGate Dashboard" rofgate_dashboard.py false
icon rofgate-start "RoFGate Start" rofgate_start.py true
echo "Icons placed on your desktop and in the applications menu."

# The dashboard is a page in your browser.
have_browser=no
for b in google-chrome google-chrome-stable chromium chromium-browser firefox brave-browser microsoft-edge konqueror falkon; do
    command -v "$b" >/dev/null && have_browser=yes
done
if [ "$have_browser" = no ]; then
    echo "No web browser was found; the dashboard needs one."
    if command -v apt-get >/dev/null; then
        read -r -p "Install Firefox now? [y/N] " answer || answer=n
        case "$answer" in y*|Y*) sudo apt-get install -y firefox ;; esac
    else
        echo "Install one with your system's package manager, or set up with: python3 $APP/setup_rofgate.py"
    fi
fi

if [ -t 0 ]; then
    read -r -p "Open the dashboard now? [Y/n] " answer || answer=n
    case "$answer" in
        n*|N*) ;;
        *) if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then exec python3 "$APP/rofgate_dashboard.py"
           else exec python3 "$APP/setup_rofgate.py"; fi ;;
    esac
fi
