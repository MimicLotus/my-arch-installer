#!/usr/bin/env bash
# Arch System Replicator Launcher Script

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Ensure not running as root
if [ "$EUID" -eq 0 ]; then
    echo "[!] Please do NOT run this script as root directly."
    echo "[!] Run as a normal user with sudo privileges."
    exit 1
fi

# Ensure Python 3 is installed
if ! command -v python3 &>/dev/null; then
    echo "[*] Installing python3..."
    sudo pacman -S --needed --noconfirm python
fi

# Check for CLI flag or missing display server
if [[ "$1" == "--cli" || "$1" == "--tui" || ( -z "$DISPLAY" && -z "$WAYLAND_DISPLAY" ) ]]; then
    echo "[*] Launching CLI/TUI installer mode..."
    python3 installer_cli.py
else
    # Check if Qt bindings exist for Python GUI
    if ! python3 -c "import PyQt5" &>/dev/null && ! python3 -c "import PyQt6" &>/dev/null && ! python3 -c "import PySide6" &>/dev/null; then
        echo "[*] Installing Python Qt GUI dependencies (python-pyqt5)..."
        sudo pacman -S --needed --noconfirm python-pyqt5
    fi

    echo "[*] Launching Calamares-style Graphical Installer..."
    python3 installer_gui.py
fi
