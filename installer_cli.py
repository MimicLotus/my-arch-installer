#!/usr/bin/env python3
import os
import sys
import subprocess
from lib.system_check import get_system_summary
from lib.package_manager import PackageManager
from lib.stow_manager import StowManager
from lib.cac_setup import setup_cac

def run_cli_installer():
    print("==========================================================")
    print("      Arch System Replicator & Setup (CLI Mode)           ")
    print("==========================================================")

    # 1. System checks
    summary = get_system_summary()
    for key, (status, msg) in summary.items():
        symbol = "✓" if status else "⚠️"
        print(f"[{symbol}] {key.upper()}: {msg}")

    print("\n--- 1. Select Window Manager ---")
    print("1) Umbriel Wayland Compositor (Recommended)")
    print("2) Hyprland")
    print("3) Niri")

    wm_choice = input("Select Window Manager [1-3] (Default: 1): ").strip()
    wm_map = {"1": "wm-umbriel", "2": "wm-hyprland", "3": "wm-niri"}
    selected_wm = wm_map.get(wm_choice, "wm-umbriel")

    pm = PackageManager()
    sm = StowManager()

    # Base packages
    selected_packages = set(pm.read_package_file("core.txt"))
    selected_packages.update(pm.read_package_file(f"{selected_wm}.txt"))

    # Optional Categories
    categories = [
        ("Browsers", "optional-browsers.txt", True),
        ("Media & Audio", "optional-media.txt", True),
        ("Command-Line Utilities", "optional-cli.txt", True),
        ("Office & Productivity", "optional-office.txt", True),
        ("Development Tools", "optional-dev.txt", True),
        ("System Maintenance", "optional-system.txt", False),
        ("Appearance & Fonts", "optional-fonts.txt", True),
        ("DoD CAC Reader Support", "optional-cac.txt", False),
    ]

    print("\n--- 2. Select Optional Package Groups ---")
    for name, fname, default_on in categories:
        default_str = "Y/n" if default_on else "y/N"
        ans = input(f"Install {name}? [{default_str}]: ").strip().lower()
        if (default_on and ans != "n") or (not default_on and ans == "y"):
            selected_packages.update(pm.read_package_file(fname))

    # AUR Helper
    print("\n--- 3. Select AUR Helper ---")
    print("1) yay (Recommended)")
    print("2) paru")
    aur_choice = input("Select AUR Helper [1-2] (Default: 1): ").strip()
    helper_choice = "paru" if aur_choice == "2" else "yay"

    print("\n==========================================================")
    print(f"Summary:")
    print(f" - Target WM: {selected_wm}")
    print(f" - Packages to install: {len(selected_packages)}")
    print(f" - AUR Helper: {helper_choice}")
    print("==========================================================")

    proceed = input("Proceed with installation? [Y/n]: ").strip().lower()
    if proceed == "n":
        print("Installation cancelled.")
        return

    # Execution
    print("\n[*] Optimizing pacman config...")
    pm.enable_parallel_downloads(print)

    pacman_pkgs = [p for p in selected_packages if not any(a in p for a in ["-git", "-bin", "noctalia", "spicetify", "wallust", "bibata", "chrome"])]
    aur_pkgs = [p for p in selected_packages if p not in pacman_pkgs]

    print(f"\n[*] Installing {len(pacman_pkgs)} pacman packages...")
    pm.install_pacman_packages(pacman_pkgs, print)

    if aur_pkgs:
        print(f"\n[*] Setting up AUR helper '{helper_choice}'...")
        helper = pm.install_aur_helper(helper_choice, print)
        if helper:
            print(f"\n[*] Installing {len(aur_pkgs)} AUR packages...")
            pm.install_aur_packages(aur_pkgs, helper, print)

    # Stow Dotfiles
    print("\n[*] Deploying dotfiles with GNU Stow...")
    stow_modules = ["common", "shell", selected_wm, "noctalia", "bin", "wallpapers"]
    for mod in stow_modules:
        sm.stow_package(mod, print)

    sm.replace_home_placeholders(print)

    # CAC setup if selected
    if any("ccid" in p for p in selected_packages):
        setup_cac(print)

    print("\n🎉 Installation completed successfully!")
    reboot = input("Would you like to reboot now? [y/N]: ").strip().lower()
    if reboot == "y":
        subprocess.run(["sudo", "systemctl", "reboot"])

if __name__ == "__main__":
    run_cli_installer()
