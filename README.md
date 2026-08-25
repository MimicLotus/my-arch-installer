# Arch System Replicator & Modular Setup Wizard

A modern, Calamares-style Graphical Installer and System Replicator for Arch Linux. It allows users to pick their preferred Window Manager / Wayland Compositor, select optional package modules, and cleanly deploy dotfiles using **GNU Stow**.

---

## Key Features

- 🎨 **Calamares-Style Graphical Wizard**: Built with Python + Qt (PyQt5/PyQt6/PySide6) featuring a dark theme, visual system checks, package selectors, progress bars, and real-time installation logs.
- 🪟 **Window Manager Selector**:
  - **Umbriel Wayland Compositor (Recommended)**: Scrolling Wayland compositor integrated with the Noctalia desktop shell.
  - **Hyprland**: Dynamic tiling compositor with fluid animations, hyprlock, hypridle, and waybar.
  - **Niri**: Scrollable tiling compositor focused on horizontal workspace strips.
- 📦 **Granular Optional Packages**: Categorized package groups (Browsers, Media, Dev Tools, System Utilities, Fonts, DoD CAC Reader) with quick presets (*Minimal Base*, *Recommended*, *Select All*).
- 🗂️ **GNU Stow Dotfile Management**: Non-destructive dotfile symlinking split by component (`stow/common`, `stow/wm-umbriel`, `stow/wm-hyprland`, `stow/wm-niri`, `stow/shell`, `stow/noctalia`, `stow/bin`, `stow/wallpapers`). Automatic conflict resolution with timestamped backups.
- 💳 **DoD CAC / Smart Card Support**: Optional automated download of DoD certificate bundles, OpenSC PKCS#11 registration for Chrome/Zen Browser, and NSS DB initialization.
- 🖥️ **Dual GUI / CLI Modes**: Runs graphical wizard when display server is available, or fallback `--cli` mode for headless/TTY installation.

---

## How to Install

On a fresh Arch Linux system or existing installation:

1. **Clone this repository:**
   ```bash
   git clone https://github.com/Void-Lotus/my-arch-installer.git
   cd my-arch-installer
   ```

2. **Run the Installer:**
   - **Graphical Mode (GUI Wizard)**:
     ```bash
     ./install.sh
     ```
   - **Terminal Mode (CLI/TTY)**:
     ```bash
     ./install.sh --cli
     ```

---

## Directory Structure

```
my-arch-installer/
├── install.sh                  # Main launcher script (detects GUI vs CLI)
├── installer_gui.py            # Calamares-style PyQt/PySide installer wizard
├── installer_cli.py            # Terminal interactive installer
├── lib/
│   ├── system_check.py         # System health & OS environment checks
│   ├── package_manager.py      # Pacman and AUR helper (yay/paru) wrapper
│   ├── stow_manager.py         # GNU Stow dotfile symlink deployment manager
│   └── cac_setup.py            # DoD CAC certificates & browser NSS DB setup
├── packages/                   # Categorized package lists
│   ├── core.txt                # System essentials & build tools
│   ├── wm-umbriel.txt          # Umbriel Compositor dependencies
│   ├── wm-hyprland.txt         # Hyprland ecosystem packages
│   ├── wm-niri.txt             # Niri compositor packages
│   ├── optional-browsers.txt   # Web browsers
│   ├── optional-media.txt      # Media & audio players
│   ├── optional-dev.txt        # Development tools
│   ├── optional-system.txt     # System maintenance & file system tools
│   ├── optional-fonts.txt      # Fonts & mouse cursor themes
│   └── optional-cac.txt        # CAC reader dependencies
└── stow/                       # GNU Stow package directories
    ├── common/                 # Common app configs (~/.config/alacritty, rofi, waybar...)
    ├── shell/                  # Shell dotfiles (.bashrc, .zshrc, aliases)
    ├── wm-umbriel/             # Umbriel config (~/.config/umbriel)
    ├── wm-hyprland/            # Hyprland config (~/.config/hypr)
    ├── wm-niri/                # Niri config (~/.config/niri)
    ├── noctalia/               # Noctalia shell config (~/.config/noctalia)
    ├── bin/                    # User scripts (~/.local/bin)
    └── wallpapers/             # Wallpapers (~/Pictures/wallpapers)
```
